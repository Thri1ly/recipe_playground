"""Count tracked bytes and source at one git revision. Print CSV for diffing."""
import ast
import csv
import io
from pathlib import PurePosixPath
import re
import subprocess
import sys
import tarfile
import tokenize as t

RULES = set("""corpus/shapes.ttl pantry/shapes.ttl v12/extension.ttl v12/shapes.ttl
v13/personal.ttl v13/personal.shacl.ttl ontology/recipe_flavor_psv.ttl
ontology/recipe_taxonomy_psv.ttl""".split())
ONLINE = set("""notebook.ps1 pantry/__init__.py corpus/__init__.py v14/planner.py
v14/lab.py v14/balance.py v14/estimate.py v14/shopping.py v14/prep/api.py
v14/prep/ear.py v14/prep/knowledge.py v14/prep/extract.py v14/prep/safety.py
v14/prep/schedule.py v14/prep/optional.py""".split())


def group(p):
    name = str(p)
    if name in RULES or p.suffix == ".rq":
        return "rules"
    if p.suffix in (".py", ".java", ".ps1", ".js", ".css") or name == "v13/static/index.html":
        if p.name.startswith("test_") or p.parts[0] == "tests":
            return "tests"
        if name in ONLINE or p.parts[0] == "v13" and p.name != "browser_drill.py":
            return "online"
        return "tools"
    return "other"


def measure(p, source):
    if p.suffix == ".py":
        tokens = [tok for tok in t.generate_tokens(io.StringIO(source).readline)
                  if tok.type not in (t.COMMENT, t.NL, t.INDENT, t.DEDENT, t.NEWLINE, t.ENDMARKER)]
        lines = {i for tok in tokens for i in range(tok.start[0], tok.end[0] + 1)}
        statements = sum(isinstance(n, ast.stmt) for n in ast.walk(ast.parse(source)))
        return sum(i in lines and bool(s.strip()) for i,s in enumerate(source.split("\n"), 1)), len(tokens), statements
    if p.suffix in (".ttl", ".rq", ".ps1"):
        pattern = r"(?m)^\s*#.*"
    else:
        pattern = r"(?s)/\*.*?\*/|<!--.*?-->|(?m:^\s*//.*?$)"
    clean = re.sub(pattern, "", source)
    return sum(bool(s.strip()) for s in clean.splitlines()), len(re.findall(r"\w+|[^\w\s]", clean)), ""


out = csv.writer(sys.stdout, lineterminator="\n")
out.writerow(["file","group","bytes","sloc","tokens","python_statements"])
with subprocess.Popen(["git","archive",sys.argv[1]], stdout=subprocess.PIPE) as proc:
    with tarfile.open(fileobj=proc.stdout, mode="r|") as files:
        for f in files:
            if f.isfile():
                path = PurePosixPath(f.name)
                kind = group(path)
                counts = ("","","") if kind == "other" else measure(path, files.extractfile(f).read().decode("utf-8-sig"))
                out.writerow([path,kind,f.size,*counts])
    # Drain tar padding before waiting. A Windows pipe can fill after the last member.
    proc.communicate()
    assert proc.returncode == 0
