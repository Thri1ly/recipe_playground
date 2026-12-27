"""Sources and failure boundaries. Full end-to-end validators are in test_roundtrip."""
import json
import sqlite3

import pytest
from rdflib import Graph, RDF, OWL, Literal

from . import checks
from .build import Builder, quantity
from .catalog import Catalog, P, R, T, ROOT
from .contract import Draft, offline, Source
from .ingest import Pipeline, duplicate, fingerprint
from .store import UserKB, Entry, Kitchen

EXAMPLES = ROOT / "skills/recipe-ingest/examples"


@pytest.fixture(scope="module")
def catalog():
    return Catalog()


def sample():
    return json.loads((EXAMPLES / "fish.json").read_bytes())


def test_offline_and_alias(catalog):
    draft = offline((EXAMPLES / "paste.txt").read_text("utf8"))
    assert draft.extractor == "local-rule"
    b = Builder(catalog, "U" + "1"*20, Graph())
    assert b.build(draft) == "汤羹"
    assert (None, R.refersToIngredient, R.I03) in b.graph
    assert (None, RDF.type, T.Fish) in b.graph
    assert (None, R.quantityKind, Literal("Unknown")) in b.graph
    assert (None, R.totalTimeMinutes, None) not in b.graph
    assert (None, R.servingSize, None) not in b.graph
    with pytest.raises(ValueError):
        offline("豆腐汤\n这是一段介绍")


@pytest.mark.parametrize("title,items,fish,form", [
    ("鱼香肉丝", "猪肉 100克、姜", False, None),
    ("鱼香肉丝汤", "猪肉丝 100克", False, "汤羹"),
    ("海鲜汤", "虾仁、鲍鱼", False, "汤羹"),
    ("鲫鱼汤面", "鲫鱼、面", True, "汤面"),
    ("鱼片粥", "鱼片、大米", True, "粥"),
    ("清蒸鲈鱼", "鲈鱼", True, None),
    ("鲫鱼豆腐汤", "鱼露、豆腐", False, "汤羹"),
])
def test_no_title_fish(catalog, title, items, fish, form):
    draft = offline(f"{title}\n食材：{items}\n步骤：\n1. 处理食材。")
    b = Builder(catalog, "U" + "2"*20, Graph())
    assert b.build(draft) == form
    assert ((None, RDF.type, T.Fish) in b.graph) == fish


@pytest.mark.parametrize("url", [
    "file:///tmp/raw", "https://localhost/recipe", "http://example.org",
    "https://127.0.0.1/", "https://user:pw@example.org/", "https://[::1]/",
    "https://kitchen.internal/", "https://example.org/?q=x", "javascript:alert(1)",
])
def test_untrusted_metadata(url):
    with pytest.raises(ValueError):
        Source(text="样例", url=url, fetched_at="2020-01-01T00:00:00Z")


def test_contract():
    for field, value in [("choice", "鲫鱼"), ("line", 1), ("amount", "100 g"),
                         ("text", "鱼"), ("choice", None), ("url", "https://example.com")]:
        raw = sample()
        raw["ingredients"][0][field] = value
        with pytest.raises(ValueError):
            Draft.model_validate(raw)
    for raw in ["0g", "5-3克"]:
        with pytest.raises(ValueError):
            quantity(raw)
    raw = sample()
    raw["steps"][0]["text"] = "煎鱼"
    with pytest.raises(ValueError):
        Draft.model_validate(raw)
    raw = sample()
    raw["source"].pop("fetched_at")
    with pytest.raises(ValueError):
        Draft.model_validate(raw)
    with pytest.raises(ValueError):
        Draft.model_validate(dict(extractor="manual", source=dict(text="肉丝汤\n食材：鱼香肉丝\n做好"),
                                  title=dict(line=1, text="肉丝汤"), ingredients=[dict(line=2, text="鱼")],
                                  steps=[dict(line=3, text="做好")]))


def test_source_is_inert_and_cannot_supply_rdf(catalog):
    data = sample()
    payload = '<script>alert(1)</script> " . <urn:x> <urn:y> <urn:z> .'
    data["source"]["text"] += "\n" + payload
    b = Builder(catalog, "U" + "3"*20, Graph())
    b.build(Draft.model_validate(data))
    nt = b.graph.serialize(format="nt")
    parsed = Graph().parse(data=nt, format="nt")
    assert set(parsed) == set(b.graph)
    assert payload in str(parsed.value(P["U" + "3"*20], P.sourceText))
    assert not list(parsed.objects(None, OWL.imports))


def test_duplicate_baseline(tmp_path, catalog):
    url = "https://example.org/" + catalog.records["R19"]["source_path"]
    data = sample()
    data["source"]["url"] = url
    draft = Draft.model_validate(data)
    assert duplicate(catalog, UserKB(tmp_path).snapshot(), draft, fingerprint(draft)) == "R19"


def test_transaction_boundaries(tmp_path):
    kb = UserKB(tmp_path)
    with pytest.raises(RuntimeError):
        with kb._transaction():
            raise RuntimeError("首次初始化中断")
    assert not kb.snapshot().entries and kb.kitchen() == Kitchen()
    kb.save_kitchen(Kitchen(avoid=["虾"]))
    before = kb.snapshot()
    with pytest.raises(RuntimeError):
        with kb._transaction() as db:
            db.execute("INSERT INTO recipes VALUES('U', 'hash', 'fp', '{}', '')")
            raise RuntimeError("模拟写入后故障")
    assert kb.snapshot() == before
    row = Entry("U", "hash", "fp", "{}", "")
    kb._append(row, before.revision)
    saved = kb.snapshot()
    with pytest.raises(ValueError, match="重新预览"):
        kb._append(row, before.revision)
    with pytest.raises(sqlite3.IntegrityError):
        kb._append(row, saved.revision)
    assert kb.snapshot() == saved and kb.kitchen().avoid == ["虾"]


def test_failed_recheck(monkeypatch, tmp_path, catalog):
    # Simulate a validator outage specifically between successful preview and confirm.
    monkeypatch.setenv("RECIPE_INFERENCE_FAST", "0")
    db = UserKB(tmp_path)
    p = Pipeline(db, catalog)
    available = True

    def validate(graph, *a, **kw):
        if not available:
            raise ValueError("validator unavailable")
        return dict(SHACL=True, DL=True, consistent=True, unsatisfiable=[], triples=len(graph))

    monkeypatch.setattr(checks, "runtime_version", lambda: "tools")
    monkeypatch.setattr(checks, "check", validate)
    draft = offline("故障测试汤\n食材：鸡蛋 1个\n步骤：煮熟。")
    preview = p.preview(draft)
    available = False
    with pytest.raises(ValueError, match="validator unavailable"):
        p.confirm(draft, preview["token"], confirmed=True, accept_new=True)
    with pytest.raises(ValueError, match="显式"):
        p.confirm(draft, preview["token"], confirmed=False)
    assert not db.file.exists()


def test_real_invalid_graphs():
    with pytest.raises(ValueError, match="SHACL"):
        checks.shacl(Graph().add((P.bad, RDF.type, P.PersonalRecipe)), Graph())
    graph = Graph().parse(ROOT / "ontology/recipe_core.ttl")
    graph.add((P.bad, RDF.type, OWL.NamedIndividual))
    graph.add((P.bad, RDF.type, R.PlantIngredient))
    graph.add((P.bad, RDF.type, R.AnimalFleshIngredient))
    with pytest.raises(ValueError, match="Inconsistent|不一致"):
        checks.reason(graph)
    dl_bad = Graph().parse(ROOT / "ontology/recipe_core.ttl")
    dl_bad.add((R.usesIngredient, RDF.type, OWL.DatatypeProperty))
    with pytest.raises(ValueError, match="Java 校验失败|DL 校验失败"):
        checks.reason(dl_bad)
