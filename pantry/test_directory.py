"""Run all writes in isolated tmp_path databases, including actual preview/commit."""
import time

from fastapi.testclient import TestClient
import pytest
from rdflib import Graph, RDF, URIRef, OWL

from . import NS, lookup, ambiguous
from v13.catalog import Catalog, R, T, P
from v13.build import Builder
from v13.contract import offline
from v13.ingest import Pipeline, fingerprint
from v13.library import Library, Request, local_parser
from v13.store import UserKB, Kitchen
from v13.web import create_app


@pytest.fixture(scope="module")
def catalog():
    return Catalog()


def test_collisions(catalog):
    for a, b in [
        ("生抽","酱油"), ("黄油","牛脂"), ("胡椒","花椒"), ("香菜","香菜籽"),
        ("鱼露","三文鱼"), ("八角","小茴香"), ("oregano","marjoram"),
        ("番茄膏","番茄酱"), ("青酱","阿根廷青酱"), ("沙茶酱","沙嗲酱")
    ]:
        assert lookup(a)["IRI"] != lookup(b)["IRI"]
    for a, b in [("牛至","OREGANO"), ("番茄","西紅柿"), ("郫县豆瓣","郫縣豆瓣醬"),
                 ("喼汁","Worcestershire sauce"), ("八角","star anise"), ("蒜","大蒜")]:
        assert lookup(a)["IRI"] == lookup(b)["IRI"]
    for word in ambiguous():
        assert lookup(word) is None
    assert local_parser("牛油", {"牛肉","油"}).unknown
    assert offline("辨认\n食材：coriander 3g\n步骤：称量。").ingredients[0].text == "coriander"
    b = Builder(catalog, "U"+"f"*20, Graph())
    b.build(offline("对照\n食材：牛油、茴香、生粉、鱼露\n步骤：混合。"))
    assert sum("review" in m for m in b.matches) == 3
    assert all(m["status"] == "待确认" for m in b.matches if m["kind"] == "食材")
    assert not list(b.graph.subjects(RDF.type,T.Fish))
    assert not list(catalog.overlay.subjects(OWL.sameAs,None))


def test_lookup_http(tmp_path, edition):
    with TestClient(create_app(tmp_path), base_url="http://127.0.0.1:8731") as client:
        assert client.get("/api/ingredients?q=marjoram").json()["items"][0]["简中名"] == "马郁兰"
        assert client.get("/api/ingredients?q=麻油").json()["review"]["候选"] == "芝麻油|花椒油"
        assert {r["简中名"] for r in client.get("/api/ingredients?q=牛油").json()["items"]} == {"黄油","牛脂"}
        assert client.get("/api/ingredients?q=混合香料").json()["count"] >= 30
        assert client.get("/api/ingredients?q="+"x"*65).status_code == 422
        assert client.get("/api/kitchen").json()["ingredients"] == []
        rows = client.get("/api/recipes").json()["rows"]
        assert len(rows) == len({r["key"] for r in rows}) == edition.total
        assert not any(r["private"] for r in rows)
        assert not UserKB(tmp_path).file.exists()


def test_real_directory_pipeline(tmp_path, edition):
    catalog = Catalog()
    db = UserKB(tmp_path)
    pipeline = Pipeline(db,catalog)
    raw = ("调料核对汤\n食材：郫縣豆瓣醬 3克、OREGANO 1g、魚露 2ml、"
           "Worcestershire sauce 3ml、羊肚菌 20克、肋眼牛排 100克、八角、香菜籽\n步骤：煮熟。")
    draft = offline(raw)
    assert fingerprint(draft) == fingerprint(offline(raw.replace("OREGANO", "牛至")))
    start = time.perf_counter()
    preview = pipeline.preview(draft, realize=True)
    print("preview", round(time.perf_counter()-start,2), preview["checks"], flush=True)
    assert len(preview["checks"]["FishSoupRecipe"]) == len(edition.fish_soups)
    assert set(preview["checks"]["FishSoupRecipe"]) == {
        str(R[k]) for k, row in catalog.records.items() if row["title"] in edition.fish_soups}
    assert not any(k.startswith(str(P)) for k in preview["checks"]["FishSoupRecipe"])
    assert not db.file.exists()
    start = time.perf_counter()
    saved = pipeline.confirm(draft, preview["token"], confirmed=True, accept_new=True)
    print("confirm", round(time.perf_counter()-start,2), saved["checks"], flush=True)
    lib = Library(catalog,db.snapshot())
    assert len(lib.rows) == edition.total + 1 and not db.kitchen().ingredients
    assert lib.rows.keys() - catalog.records.keys() == {saved["saved"]}
    g = lib.graph
    key = saved["saved"]
    nodes = {g.value(u,R.refersToIngredient) for u in g.objects(P[key],R.hasIngredientUsage)}
    for name in ["牛至","羊肚菌","八角","香菜籽","肋眼牛排"]:
        assert URIRef(lookup(name)["IRI"]) in nodes
    for name in ["郫县豆瓣酱","鱼露","伍斯特酱"]:
        scoped, = nodes.intersection(g.subjects(NS.alignedIngredient,URIRef(lookup(name)["IRI"])))
        assert (scoped,RDF.type,R.CompoundIngredient) in g
        assert g.value(scoped,R.componentListComplete).toPython() is False
        assert not list(g.objects(scoped,R.hasComponent))
        assert (scoped,RDF.type,T.Fish) not in g
    assert lib.detail(key,Kitchen(allergens=["花生"], absent={"鱼露":["花生"]}))[
        "personal_override"]["status"] == "未知"
    assert lib.detail(key,Kitchen(avoid=["oregano"]))["public_conservative"]["status"] == "冲突"
    assert not lib.recommend(Request(text="鱼露"),Kitchen(allergens=["鸡蛋"]))["results"]
    for q in ("oregano","郫县豆瓣","喼汁","牛肉","羊肚菌","想吃牛至且喝汤"):
        hit, = [i for i in lib.recommend(Request(text=q),Kitchen(ingredients=["oregano"]))["results"]
                if i["key"] == key]
        assert "牛至" not in hit["missing"] and "羊肚菌" in hit["missing"]
