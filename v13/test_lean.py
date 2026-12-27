"""Snapshot-local index pressure and failure of each independent check."""
from concurrent.futures import ThreadPoolExecutor

import pytest
from rdflib import Graph, Literal

from . import checks
from .catalog import P, R, Union


def test_index_bounds_and_snapshot_isolation():
    shared = Graph().add((P.shared, R.stepText, Literal("公共")))
    old = Graph().add((P.one, R.stepText, Literal("甲")))
    new = Graph().add((P.one, R.stepText, Literal("乙")))
    views = [Union(shared, old), Union(shared, new)]

    def read(i):
        view = views[i % 2]
        view.value(P[f"node{i}"], R.stepText)
        return str(view.value(P.one, R.stepText))

    with ThreadPoolExecutor(4) as pool:
        assert list(pool.map(read, range(200))) == ["甲", "乙"] * 100
    for i in range(8300):
        read(2*i)
    assert views[0]._lookup.cache_info().currsize == 8192
    assert read(1) == "乙"


@pytest.mark.parametrize("failure", ["SHACL", "DL", "HermiT"])
def test_no_partial_success(monkeypatch, failure):
    graph = checks.StagingGraph(Graph())
    graph.separate_classes = True

    def run(*args):
        if args[0] == "-jar":
            from pathlib import Path
            Path(args[-1]).write_text("bad" if failure == "DL" else "Ontology and imports closure in profile")
        return "bad" if failure == "HermiT" else "CONSISTENT CLASSIFIED"

    monkeypatch.setattr(checks, "run", run)
    monkeypatch.setattr(checks, "validate", lambda *a, **kw: (failure != "SHACL", None, "fixture"))
    with pytest.raises(ValueError, match=failure):
        checks.check(graph, Graph())
