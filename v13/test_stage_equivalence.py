"""Graph identity and real SHACL checks for the request-local staging implementation."""
import pytest
from rdflib import Graph, Literal, RDF, SH
from rdflib.compare import isomorphic

from . import checks
from .build import Builder
from .catalog import Catalog, P, R
from .contract import offline
from .ingest import Pipeline
from .store import UserKB


def test_identical_staged_input_and_isolated_queries(tmp_path, monkeypatch):
    catalog = Catalog()
    pipeline = Pipeline(UserKB(tmp_path), catalog)
    first = offline("家常试制汤\n食材：酱油 1勺、牛油、家制山岚粉 1克\n步骤：煮熟。")
    second = offline("鲜香番茄汤\n食材：番茄 150克、鸡蛋 2个、盐 2克\n步骤：加水煮熟。")
    graphs = []

    def capture(g, base, **kw):
        graphs.append(g)
        return dict(SHACL=True, DL=True, consistent=True, unsatisfiable=[], triples=len(g))

    monkeypatch.setattr(checks, "check", capture)
    monkeypatch.setattr(checks, "runtime_version", lambda: "test-tools")
    for fast in ("0", "1"):
        monkeypatch.setenv("RECIPE_INFERENCE_FAST", fast)
        preview = pipeline.preview(first)
    legacy, optimized = graphs
    assert isomorphic(legacy, optimized)
    assert isomorphic(checks.shapes(catalog.base), optimized.shape_graph)
    assert not optimized._queries
    optimized.add((P.contaminant, RDF.type, P.PersonalRecipe))
    optimized.shape_graph.add((P.contaminant, RDF.type, P.PersonalRecipe))
    review = next(m for m in preview["matches"] if m.get("review"))
    review["review"]["候选"] = "篡改"
    pipeline.preview(second)
    assert not list(graphs[-1].triples((P.contaminant, None, None)))
    assert not list(graphs[-1].shape_graph.triples((P.contaminant, None, None)))
    assert not list(graphs[-1].triples((P[preview["key"]], None, None)))
    again = pipeline.preview(first)
    assert next(m for m in again["matches"] if m.get("review"))["review"]["候选"] != "篡改"
    assert isomorphic(graphs[-1], legacy)
    with pytest.raises(TypeError):
        catalog.entity_index[R.Dish, "x"] = ()
    assert Builder(catalog, "U1", Graph()).index is Builder(catalog, "U2", Graph()).index


def test_compiled_queries_evaluate_distinct_bindings():
    rules = checks.shapes(Graph())
    # Exercise the actual cycle constraint with four separate focus bindings.
    node = rules.value(None, SH.message, Literal("cycle"))
    shape = Graph()
    shape.add((R.CookingStepShape, RDF.type, SH.NodeShape))
    shape.add((R.CookingStepShape, SH.targetClass, R.CookingStep))
    shape.add((R.CookingStepShape, SH.sparql, node))
    shape += rules.triples((node, None, None))
    g = checks.StagingGraph(shape)
    for n in range(4):
        step = P[f"step{n}"]
        g.add((step, RDF.type, R.CookingStep))
    checks.shacl(g, Graph())
    assert g._queries
    for start, end in [(1, 2), (2, 3), (3, 1)]:
        g.add((P[f"step{start}"], R.directlyPrecedes, P[f"step{end}"]))
    with pytest.raises(ValueError, match="cycle"):
        checks.shacl(g, Graph())
