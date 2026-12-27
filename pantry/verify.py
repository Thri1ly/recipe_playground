"""Full offline audit. Never open a household database."""
import time

from pyshacl import validate
from rdflib import Graph, RDF, URIRef, OWL

from v13 import checks
from v13.catalog import Catalog, R, ROOT
from . import HERE, TTL, NS, lexicon, graph, ambiguous
from .build import build


def main():
    for path, data in build().items():
        if path.read_bytes() != data:
            raise ValueError("目录需重建 " + path.name)
    start = time.perf_counter()
    catalog = Catalog(extended=False)  # Validate the original directory + 54-recipe release.
    print("load", round(time.perf_counter()-start, 2), flush=True)
    g = graph()
    full = catalog.base + catalog.overlay + Graph().parse(ROOT / "v13/personal.ttl")
    rows = {URIRef(r["IRI"]):r for r in lexicon().values()}
    assert len(catalog.records) == 54 and set(full.subjects(RDF.type,R.Recipe)) == {R[k] for k in catalog.records}
    assert set(rows) == set(g.subjects(RDF.type,NS.Entry))
    assert not set(lexicon()).intersection(ambiguous())
    assert not any(g.triples((None, OWL.sameAs, None)))
    assert not any(g.triples((None, R.hasComponent, None)))
    for node, row in rows.items():
        assert (node,RDF.type,R.Ingredient) in full
        assert str(g.value(node,NS.identifier)) == row["目录编号"]
        assert str(g.value(node,NS.source)) == row["来源网址"]
        assert str(g.value(node,NS.record)) == row["记录定位"]
        if row["复用旧IRI"] == "否":
            assert (node,RDF.type,R.Ingredient) not in catalog.base
            assert {str(full.value(a,R.status)) for a in full.objects(node,R.hasAssessment)} == {"unknown"}
        if row["按制品核配方"] == "是":
            assert (node,RDF.type,R.CompoundIngredient) in full
            assert full.value(node,R.componentListComplete).toPython() is False
    ok, _, report = validate(g, shacl_graph=Graph().parse(HERE / "shapes.ttl"))
    if not ok:
        raise ValueError(report[:1000])
    print("directory SHACL", ok, "standalone", checks.reason(Graph().parse(TTL)), flush=True)
    print("combined graph", len(full), flush=True)
    print(checks.check(full, catalog.base), round(time.perf_counter()-start,2), flush=True)


if __name__ == "__main__":
    main()
