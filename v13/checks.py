"""Fail-closed validation on the staged import closure. Never follow remote imports."""
import os
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

import owlready2
from pyshacl import validate
from rdflib import Graph, RDF, OWL, SH
from rdflib.compare import isomorphic

from .catalog import ROOT, R, T, P, digest, extension

ROBOT_SHA = "53cd275c8e4c0dad1fc2c1c34174876795cd7d6b6926e1444adcbb0cb3c7ab26"


def shapes(base):
    # v1.2 Origin and Line impose Rxx IDs, experimental splits and USDA contribution
    # rows on every record. Keep both constraints scoped to the locked population.
    legacy = Graph().parse(ROOT / "v12/shapes.ttl")
    for cls in (R.Recipe, R.IngredientUsage):
        for shape in list(legacy.subjects(SH.targetClass, cls)):
            legacy.remove((shape, SH.targetClass, cls))
            for entity in base.subjects(RDF.type, cls):
                legacy.add((shape, SH.targetNode, entity))
    return (legacy + Graph().parse(ROOT / "ontology/recipe_shapes.shacl.ttl")
            + Graph().parse(ROOT / "v13/personal.shacl.ttl"))


def shacl(graph, base):
    ok, _, report = validate(graph, shacl_graph=shapes(base), inference="none")
    if not ok:
        raise ValueError("SHACL 校验失败 " + str(report)[:1000])


def run(*args):
    result = subprocess.run(["java", "-Xmx2g", *args], timeout=600, capture_output=True)
    if result.returncode:
        raise ValueError("Java 校验失败 " + (result.stderr or result.stdout).decode("utf8", "replace")[:500])
    return result.stdout.decode("utf8", "replace")


def reason(graph, *, realize=False):
    if any(graph.triples((None, OWL.imports, None))):
        raise ValueError("只接受本地展开后的图")
    jar = Path(os.environ.get("ROBOT_JAR", ROOT / ".tools/robot.jar")).resolve()
    if not jar.is_file() or digest(jar.read_bytes()) != ROBOT_SHA:
        raise ValueError("需要 v1.2 锁定的 ROBOT 1.9.11，请检查 ROBOT_JAR")
    hermit = Path(owlready2.__file__).parent / "hermit"
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "staging.nt"
        graph.serialize(path, format="nt", encoding="utf-8")
        if not isomorphic(Graph().parse(path, format="nt"), graph):
            raise ValueError("暂存图序列化不一致")
        report = path.with_suffix(".txt")
        run("-jar", str(jar), "validate-profile", "--profile", "DL", "--input", str(path),
            "--output", str(report))
        if "Ontology and imports closure in profile" not in report.read_text("utf8"):
            raise ValueError("ROBOT OWL 2 DL 校验失败")
        cp = os.pathsep.join(map(str, (hermit, hermit / "HermiT.jar")))
        out = run("-cp", cp, "org.semanticweb.HermiT.cli.CommandLine", "-k", "-U", "-c",
                  *(["-I"] if realize else []), path.as_uri())
        lines = out.splitlines()
        if (len(lines) < 4 or not lines[0].endswith("#Thing is satisfiable.")
                or lines[1] != "Classes equivalent to 'owl:Nothing':"
                or lines[2].strip() != "owl:Nothing" or lines[3].startswith(("\t", " "))):
            raise ValueError("HermiT 不一致、存在不可满足类或输出异常")
        results = {"DL": True, "consistent": True, "unsatisfiable": [], "triples": len(graph)}
        if realize:
            for kind in (T.FishRecipe, T.SoupRecipe, T.FishSoupRecipe):
                # HermiT -I emits most specific types.
                results[kind.split("#")[-1]] = sorted(line.split(">")[0].split("<")[1]
                    for line in lines if line.startswith("Type( <") and line.endswith(f"<{kind}> )"))
        return results


def check_extension():
    return reason(Graph().parse(ROOT / "ontology/recipe_core.ttl") + extension())


def check(graph, base, *, realize=False):
    shacl(graph, base)
    return {"SHACL": True, **reason(graph, realize=realize)}
