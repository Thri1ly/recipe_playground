"""Compare real HermiT named class relations using the production OWLAPI projection."""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import owlready2
from rdflib import Graph
from v13.catalog import Catalog, ROOT, digest
from v13.build import Builder
from v13.contract import offline


def main():
    catalog = Catalog()
    delta = Graph()
    for text in ("家常土豆丝\n食材：土豆 200克、姜 3片、盐 1克\n步骤：\n1. 切丝。\n2. 翻炒至熟。",
                 "鱼汤\n食材：鲫鱼 1条、酱油 1勺、盐 2克\n步骤：煮熟。"):
        builder = Builder(catalog, "U" + digest(text)[:20], delta)
        builder.build(offline(text))
        delta += builder.graph
    staged = catalog.base + catalog.staging_overlay(delta) + Graph().parse(ROOT / "v13/personal.ttl") + delta
    hermit = Path(owlready2.__file__).parent / "hermit"
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "staged.nt"
        staged.serialize(path, format="nt", encoding="utf-8")
        cp = os.pathsep.join(map(str, (tmp, hermit, hermit / "HermiT.jar")))
        subprocess.run(["javac", "-proc:none", "-sourcepath", tmp, "-cp", cp, "-d", tmp, "v13/Classify.java",
                        "scripts/CompareClasses.java"], check=True, timeout=60)
        subprocess.run(["java", "-Xmx2g", "-cp", cp, "CompareClasses", path.as_uri()],
                       check=True, timeout=600)


if __name__ == "__main__":
    main()
