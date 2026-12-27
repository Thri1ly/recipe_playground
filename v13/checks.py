"""Fail-closed validation on the staged import closure. Never follow remote imports."""
import gc
import hashlib
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager, ExitStack
from contextvars import ContextVar
import json
import os
import shutil
from importlib.metadata import distribution, version
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from pyshacl import validate
from rdflib import BNode, Graph, RDF, OWL, SH
from rdflib.compare import isomorphic
from rdflib.plugins.sparql import prepareQuery

from corpus import C
from . import incremental
from .catalog import ROOT, R, T, P, digest, extension, fast_enabled

ROBOT_SHA = "53cd275c8e4c0dad1fc2c1c34174876795cd7d6b6926e1444adcbb0cb3c7ab26"

RULES = tuple(ROOT / path for path in (
    "corpus/family/recipes.txt", "corpus/family/recipes.ttl", "corpus/family/records.json",
    "corpus/family/sources.json", "corpus/family/lock.json", "corpus/family/SOURCES.md",
    "corpus/__init__.py", "corpus/shapes.ttl", "corpus/recipes.ttl", "corpus/records.json",
    "corpus/recipes.txt", "corpus/sources.json", "corpus/lock.json", "v13/Classify.java", "v13/Realize.java",
    "v12/out/full.ttl", "v12/out/extended.json", "v12/lock/sample.json", "ontology/recipe_taxonomy_psv.ttl",
    "ontology/recipe_flavor_psv.ttl", "pantry/ingredients.ttl", "pantry/ingredients.csv",
    "pantry/review.tsv", "v12/shapes.ttl", "ontology/recipe_shapes.shacl.ttl",
    "v13/personal.ttl", "v13/personal.shacl.ttl", "pantry/__init__.py", "v13/build.py",
    "v13/catalog.py", "v13/contract.py", "v13/ingest.py", "v13/checks.py", "v13/risk.py",
    "v13/extension_guard.py", "v13/incremental.py", "v13/food.py", "v13/library.py", "v13/store.py", "v13/receipts.py", "v14/lab.py", "v13/web.py"))


_pins = ContextVar("locked_files", default=None)


@contextmanager
def pinned_hashes(enabled):
    """Reuse bytes only while Windows denies writes/deletes through commit."""
    if not enabled or os.name != "nt":
        yield
        return
    with ExitStack() as stack:
        token = _pins.set((stack, {}))
        try:
            yield
        finally:
            _pins.reset(token)


def _read_locked(path):
    import ctypes
    import msvcrt
    from ctypes import wintypes as w
    open_file = ctypes.WinDLL("kernel32", use_last_error=True).CreateFileW
    open_file.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD, w.LPVOID, w.DWORD, w.DWORD, w.HANDLE]
    open_file.restype = w.HANDLE
    handle = open_file(str(path), 0x80000000, 1, None, 3, 0, None)  # GENERIC_READ, FILE_SHARE_READ
    if handle == w.HANDLE(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        fd = msvcrt.open_osfhandle(handle, os.O_RDONLY | os.O_BINARY)
    except OSError:
        ctypes.windll.kernel32.CloseHandle(w.HANDLE(handle))
        raise
    return os.fdopen(fd, "rb")


def file_hash(path):
    pins = _pins.get()
    if pins is None:
        with path.open("rb") as f:
            return hashlib.file_digest(f, "sha256").hexdigest()
    stack, hashes = pins
    if path not in hashes:
        f = stack.enter_context(_read_locked(path))
        hashes[path] = os.fstat(f.fileno()), hashlib.file_digest(f, "sha256").hexdigest()
    stat, value = hashes[path]
    if not os.path.samestat(stat, path.stat()):
        raise ValueError("校验文件已替换，请重新预览")
    return value


def rules_version():
    return digest("".join(file_hash(path) for path in RULES))


LOADED_RULES = rules_version()


PORTABLE_JAVA = ROOT / ".tools/java/bin/java.exe"
HERMIT = distribution("owlready2").locate_file("owlready2/hermit")
CLASSPATH = os.pathsep.join(map(str, (HERMIT, HERMIT / "HermiT.jar")))


def robot_jar():
    path = ROOT / ".tools/robot.jar"
    if not PORTABLE_JAVA.is_file():
        path = Path(os.environ.get("ROBOT_JAR", path)).resolve()
    if not path.is_file() or file_hash(path) != ROBOT_SHA:
        raise ValueError("需要 v1.2 锁定的 ROBOT 1.9.11，请检查 ROBOT_JAR")
    return path


def runtime_version():
    exe = PORTABLE_JAVA if PORTABLE_JAVA.is_file() else shutil.which("java")
    if not exe:
        raise ValueError("找不到 Java，请检查校验工具")
    java = Path(exe).resolve()
    robot = robot_jar()
    tools = [java, HERMIT / "HermiT.jar", *sorted(HERMIT.rglob("*.class"))]
    home = java.parent.parent
    tools.extend(p for p in (home / "release", home / "lib/modules", home / "bin/server/jvm.dll",
                             home / "lib/server/libjvm.so") if p.is_file())
    return digest(json.dumps([
        str(robot), ROBOT_SHA, [(str(p), file_hash(p)) for p in tools],
        [(name, version(name)) for name in ("rdflib", "pyshacl", "owlready2", "pydantic", "pyparsing")],
        [os.environ.get(name) for name in ("JAVA_HOME", "_JAVA_OPTIONS", "JAVA_TOOL_OPTIONS",
                                          "JDK_JAVA_OPTIONS", "CLASSPATH")],
    ]))


class StagingGraph(Graph):
    """Keep compiled SHACL queries local to this graph. Limit targets only on a guarded replay."""
    def __init__(self, shape_graph):
        super().__init__()
        self.shape_graph = shape_graph
        self.separate_classes = False
        self._queries = {}
        self.version = ()
        self.previous = self.audit = None
        self.focus_count = 0
        self.reused_shapes = False
        self.static = None
        self.guarded = False

    def query(self, query_object, processor="sparql", result="sparql", initNs=None,
              initBindings=None, use_store_provided=True, **kwargs):
        if isinstance(query_object, str) and processor == "sparql" and not kwargs:
            key = (query_object, tuple(initNs.items() if initNs else self.namespaces()))
            if key not in self._queries:
                self._queries[key] = prepareQuery(query_object, initNs=dict(key[1]))
            query_object = self._queries[key]
        return super().query(query_object, processor, result, initNs, initBindings,
                             use_store_provided, **kwargs)


def shapes(base):
    # v1.2 Origin and Line impose Rxx IDs, experimental splits and USDA contribution
    # rows on every record. Keep both constraints scoped to the locked population.
    legacy = Graph().parse(ROOT / "v12/shapes.ttl")
    for cls in (R.Recipe, R.IngredientUsage):
        for shape in list(legacy.subjects(SH.targetClass, cls)):
            legacy.remove((shape, SH.targetClass, cls))
            for entity in base.subjects(RDF.type, cls):
                legacy.add((shape, SH.targetNode, entity))
    return (legacy + Graph().parse(ROOT / "corpus/shapes.ttl") + Graph().parse(ROOT / "ontology/recipe_shapes.shacl.ttl")
            + Graph().parse(ROOT / "v13/personal.shacl.ttl"))


def selected_rules(graph, base):
    if not isinstance(graph, StagingGraph):
        return shapes(base)
    if graph.separate_classes:
        return incremental.restrict(graph, graph.shape_graph, graph.previous, graph.version)
    return graph.shape_graph


def shacl(graph, base, rules=None):
    if rules is None:
        rules = selected_rules(graph, base)
    ok, _, report = validate(graph, shacl_graph=rules, inference="none")
    if ok is not True:
        raise ValueError("SHACL 校验失败 " + str(report)[:1000])


def run(*args):
    # Small, short-lived tasks rarely amortize level-4 JIT compilation.
    options = ["-XX:TieredStopAtLevel=1"] if fast_enabled() and (
        args[0] == "-jar" or "--guarded-extension" in args) else []
    exe = PORTABLE_JAVA if PORTABLE_JAVA.is_file() else "java"
    result = subprocess.run([exe, "-Xmx2g", *options, *args], timeout=2400, capture_output=True)
    if result.returncode:
        raise ValueError("Java 校验失败 " + (result.stderr or result.stdout).decode("utf8", "replace")[:500])
    if b"org.semanticweb.owlapi/error#" in result.stderr + result.stdout:
        raise ValueError("OWLAPI 解析错误")
    return result.stdout.decode("utf8", "replace")


def exact_roundtrip(path, graph):
    # NTSerializer writes the original blank node IDs. Check that specific
    # bijection, which is stronger than existence of an arbitrary isomorphism.
    expected = set(graph)
    ids = {str(n): str(n) for s, _, o in expected for n in (s, o) if isinstance(n, BNode)}
    return expected == set(Graph().parse(path, format="nt", bnode_context=ids))


def reason(graph, *, realize=False, constraints=None):
    split = isinstance(graph, StagingGraph) and graph.separate_classes and not realize
    if constraints is not None and not split:
        constraints()
    if any(graph.triples((None, OWL.imports, None))):
        raise ValueError("只接受本地展开后的图")
    jar = robot_jar()
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "staging.nt"
        if split and graph.version:
            incremental.encode(graph,path,exact_roundtrip)
        else:
            graph.serialize(path, format="nt", encoding="utf-8")
            strict = split or (realize and fast_enabled())
            if not (exact_roundtrip(path, graph) if strict else isomorphic(Graph().parse(path, format="nt"), graph)):
                raise ValueError("暂存图序列化不一致")
        report = path.with_suffix(".txt")
        def profile():
            run("-jar", str(jar), "validate-profile", "--profile", "DL", "--input", str(path),
                "--output", str(report))
            if "Ontology and imports closure in profile" not in report.read_text("utf8"):
                raise ValueError("ROBOT OWL 2 DL 校验失败")

        if split:
            # Partition and verify the complete NT before any concurrent work.
            # Only SHACL touches the live graph. Both JVMs read the same sealed snapshot.
            args = ["--guarded-extension"] if graph.guarded else []
            with ThreadPoolExecutor(max_workers=2) as pool:
                dl = pool.submit(profile)
                classified = pool.submit(run, "-cp", CLASSPATH, str(ROOT / "v13/Classify.java"), path.as_uri(), *args)
                if constraints is not None:
                    constraints()
                # Retire cycles from temporary RDF graphs while the JVMs validate the sealed copy.
                gc.collect()
                dl.result()
                status = classified.result().strip()
        else:
            profile()
        results = {"DL": True, "consistent": True, "unsatisfiable": [], "triples": len(graph)}
        kinds = (T.FishRecipe, T.SoupRecipe, T.FishSoupRecipe)
        if realize and all((kind, RDF.type, OWL.Class) in graph for kind in kinds):
            lines = ["FALLBACK"]
            if fast_enabled():
                lines = run("-cp", CLASSPATH, str(ROOT / "v13/Classify.java"), path.as_uri(),
                            *map(str, kinds)).splitlines()
            if lines == ["FALLBACK"]:
                lines = run("-cp", CLASSPATH, str(ROOT / "v13/Realize.java"), path.as_uri(),
                            *map(str, kinds)).splitlines()
            if len(lines) != 4 or lines[-1] != "CONSISTENT CLASSIFIED REALIZED":
                raise ValueError("HermiT 实例查询结果不完整")
            for kind, line in zip(kinds, lines):
                # Java always emits a separator. An empty payload is the empty
                # set, whereas an empty member inside a nonempty list is invalid.
                target, sep, payload = line.partition("\t")
                if not sep:
                    raise ValueError("HermiT 实例查询缺少分隔符")
                ids = payload.split("\t") if payload else []
                if target != str(kind) or ids != sorted(set(ids)) or "" in ids:
                    raise ValueError("HermiT 实例查询输出异常")
                results[kind.split("#")[-1]] = ids
            return results
        if split:
            if status == ("CONSISTENT CLASSIFIED EXTENSION" if graph.guarded else "CONSISTENT CLASSIFIED"):
                return results
            if status != "FALLBACK":
                raise ValueError("HermiT 校验结果异常")
        # Guard misses and the opt-out path still classify the full ABox.
        # Use the same search order for this edition even without realization.
        if not realize and any(graph.triples((None, C.code, None))):
            status = run("-cp", CLASSPATH, str(ROOT / "v13/Realize.java"), path.as_uri()).strip()
            if status != "CONSISTENT CLASSIFIED REALIZED":
                raise ValueError("HermiT 全图校验结果异常")
            return results
        out = run("-cp", CLASSPATH, "org.semanticweb.HermiT.cli.CommandLine", "-k", "-U", "-c",
                  *(["-I"] if realize else []), path.as_uri())
        lines = out.splitlines()
        if (len(lines) < 4 or not lines[0].endswith("#Thing is satisfiable.")
                or lines[1] != "Classes equivalent to 'owl:Nothing':"
                or lines[2].strip() != "owl:Nothing" or lines[3].startswith(("\t", " "))):
            raise ValueError("HermiT 不一致、存在不可满足类或输出异常")
        if "http://org.semanticweb.owlapi/error#" in out:
            raise ValueError("OWLAPI 解析错误")
        if realize:
            for kind in (T.FishRecipe, T.SoupRecipe, T.FishSoupRecipe):
                # HermiT -I emits most specific types.
                results[kind.split("#")[-1]] = sorted(line.split(">")[0].split("<")[1]
                    for line in lines if line.startswith("Type( <") and line.endswith(f"<{kind}> )"))
        return results


def check_extension():
    return reason(Graph().parse(ROOT / "ontology/recipe_core.ttl") + extension())


def check(graph, base, *, realize=False):
    rules = selected_rules(graph, base)
    passed = False

    def constraints():
        nonlocal passed
        shacl(graph, base, rules)
        passed = True

    result = reason(graph, realize=realize, constraints=constraints)
    return {**result, "SHACL": passed}


def require_complete(result, size, realize):
    if (not isinstance(result, dict) or any(result.get(k) is not True for k in ("SHACL", "DL", "consistent"))
            or result.get("unsatisfiable") != [] or result.get("triples") != size
            or (realize and any(not isinstance(result.get(k), list)
                                for k in ("FishRecipe", "SoupRecipe", "FishSoupRecipe")))):
        raise ValueError("校验结果不完整，请重新预览")
