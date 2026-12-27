"""Build a new Windows x64 tree and zip using local, installed dependencies only."""
from importlib.metadata import distribution
import json
from pathlib import Path
import shutil
import subprocess
import sys

from packaging.requirements import Requirement
from v13.checks import RULES, ROOT, robot_jar


def application():
    sample = json.loads((ROOT / "v12/lock/sample.json").read_bytes())
    files = {f.relative_to(ROOT).as_posix() for f in RULES}
    files.update("""
        notebook.ps1 PORTABLE.md lean/LICENSE.ROBOT data/LICENSE.HowToCook review/blank_v1.2/LICENSE.HowToCook corpus/previews/index.csv
        v12/out/contributions.json pantry/sources.json v14/SOURCES.md ontology/recipe_core.ttl
        v14/foods.csv v14/prep/sources.tsv v14/prep/cards.tsv v14/prep/handling.ttl
    """.split())
    for r in sample["records"]:
        files.add("data/selected_recipes/"+r["source_path"] if r["group"]=="old"
                  else "review/blank_v1.2/source/"+r["id"]+".md")
    for name in subprocess.check_output(["git","ls-files","-z"], cwd=ROOT).decode().split("\0"):
        if name.startswith(("skills/recipe-ingest/", "v13/static/")):
            files.add(name)
    for folder, modules in {
        "v13": "__init__ __main__",
        "v14": "__init__ balance estimate planner shopping",
        "v14/prep": "__init__ api ear extract knowledge optional safety schedule",
    }.items():
        files.update(f"{folder}/{module}.py" for module in modules.split())
    return sorted(files)


def dependencies():
    todo = {"fastapi", "uvicorn", "owlready2", "pyshacl", "html5rdf", "colorama"}
    seen = set()
    while todo:
        package = distribution(todo.pop())
        if package.name in seen:
            continue
        seen.add(package.name)
        yield package
        for req in map(Requirement, package.requires or []):
            if not req.marker or req.marker.evaluate():
                assert distribution(req.name).version in req.specifier
                todo.add(req.name)


def build(out):
    if Path(str(out)+".zip").exists() or sys.version_info[:2] != (3, 12):
        raise ValueError("使用 Python 3.12 和新的输出路径")
    out.mkdir(parents=True, exist_ok=False)
    def copy(src, dest):
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dest)
    for name in application():
        copy(ROOT/name, out/name)
    copy(robot_jar(), out/".tools/robot.jar")
    subprocess.run(["jlink", "--add-modules", "java.se,jdk.compiler,jdk.unsupported,jdk.zipfs,jdk.crypto.ec,"
                    "jdk.localedata,jdk.charsets,jdk.management", "--strip-debug", "--no-man-pages",
                    "--no-header-files", "--output", out/".tools/java"], check=True)
    base = Path(sys.base_prefix)
    py = out/".venv/Scripts"
    for source in [base/"python.exe",base/"LICENSE.txt",*base.glob("*.dll")]:
        copy(source, py/source.name)
    for name in ("DLLs", "Lib"):
        shutil.copytree(base/name, py/name, ignore=shutil.ignore_patterns(
            "__pycache__", "*.pyc", "site-packages", "test", "tests", "_test*", "ensurepip", "idlelib",
            "tkinter", "_tkinter.pyd", "tcl86t.dll", "tk86t.dll", "turtledemo", "venv"))
    (py/"python312._pth").write_text(".\nDLLs\nLib\nLib/site-packages\n..\\..\\\n", encoding="ascii")
    for pkg in dependencies():
        for file in pkg.files:
            if file.parts[0]=="owlready2" and "hermit" not in file.parts:
                continue
            if (".." in file.parts or file.is_absolute() or file.suffix in {".pyc",".exe"}
                    or file.name in {"RECORD","INSTALLER","REQUESTED","uv_build.json","direct_url.json"}
                    or set(file.parts) & {"__pycache__","pellet","pymedtermino2","tests"}):
                continue
            copy(pkg.locate_file(file), py/"Lib/site-packages"/file)
    print(shutil.make_archive(str(out), "zip", out))


if __name__ == "__main__":
    build(Path(sys.argv[1]).resolve())
