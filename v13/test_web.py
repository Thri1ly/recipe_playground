from fastapi.testclient import TestClient
import pytest

from .web import create_app
from .catalog import Catalog, ROOT, R, P, digest, FULL_SHA, FULL
from .store import UserKB, Kitchen, Entry
from .library import Request, Library, local_parser
from .contract import offline
from .build import Builder
from rdflib import Graph


@pytest.fixture(scope="module")
def app(tmp_path_factory):
    path = tmp_path_factory.mktemp("web")
    with TestClient(create_app(path),base_url="http://127.0.0.1:8731") as client:
        yield client, UserKB(path)


def hdr(client):
    return {"X-Notebook":client.get("/api/session").json()["token"]}


def test_loopback(app):
    c,db = app
    assert c.get("/",headers={"host":"attacker.invalid"}).status_code == 403
    assert c.get("/api/session",headers={"Sec-Fetch-Site":"cross-site"}).status_code == 403
    assert c.get("/static/app.js").headers["content-type"].startswith("text/javascript")
    assert c.get("/api/session").headers["cache-control"] == "no-store"
    assert c.get("/static/../v13/store.py").status_code == 404
    assert c.post("/api/kitchen",json={}).status_code == 403
    assert c.post("/api/kitchen",headers={**hdr(c),"origin":"https://attacker.invalid"},json={}).status_code == 403
    assert c.post("/api/kitchen",headers=hdr(c),json={"enabled":True,"extra":1}).status_code == 422
    assert c.post("/api/delete/R19",headers=hdr(c),json={"revision":"","confirmed":True}).status_code == 403
    assert c.post("/api/parse",headers=hdr(c),json={"text":"无法解析"}).status_code == 422
    assert c.post("/api/parse",headers=hdr(c),json={"text":"x"*1000000}).status_code == 413
    assert not db.snapshot().entries


def test_library(edition, edition_api):
    c = edition_api
    data = c.get("/api/recipes").json()
    assert len(data["rows"]) == len({r["key"] for r in data["rows"]}) == edition.total
    assert all("None" not in i["amount"] for r in data["rows"] for i in r["ingredients"])
    assert c.get("/api/recipes/R19").json()["lines"][26].startswith("- 三文鱼")
    h = hdr(c)
    names = {r["key"]:r["title"] for r in data["rows"]}
    expected = edition.fish_soups
    def titles(**query):
        return {names[r["key"]] for r in c.post("/api/recommend", headers=h, json=query).json()["results"]}
    for q in ["想吃鱼且要喝汤","想吃鱼、想喝汤","鱼汤"]:
        assert titles(text=q) == expected
    for q in ["鱼香肉丝","吃鱼或喝汤"]:
        assert not c.post("/api/recommend",headers=h,json={"text":q}).json()["results"]
    d = c.post("/api/recommend",headers=h,json={"text":"鱼"}).json()
    assert [r["key"] for r in d["results"] if r["key"].startswith("R")] == ["R19"]
    assert titles(text="吃鱼",form="汤羹") == expected
    timed_fish = {"奶白鱼汤", "宋嫂鱼羹"}
    if not edition.legacy:
        timed_fish.update({
            "芝麻金枪鱼柿盅", "香油番茄拌金枪鱼", "香葱金枪鱼土豆泥", "豆瓣照烧鰤鱼",
            "葱醋金枪鱼裙带菜冷豆腐", "煎三文鱼藕片浸醋汁", "双酱彩椒炒鳗鱼", "芝麻金枪鱼拌胡萝卜",
            "葱姜热油蒸竹荚鱼", "金针菇三叶芹浇豆腐", "芝麻辣炒厚炸豆腐猪外脊丝", "包菜豆芽蒸银鲑", "豆豉蒸比目鱼片",
            "三菇鳕鱼鸡虾粉丝锅", "茼蒿鲜贝鸡肉海鲜锅", "生菜鱼肉肠炒蛋",
        })
    assert titles(text="鱼",minutes=60) == timed_fish
    assert all(0 < r["minutes"] <= 60 for r in data["rows"] if r["title"] in timed_fish)
    assert c.post("/api/recommend",headers=h,json={"text":"想喝汤","tools_ready":True}).json()["results"] == []
    assert c.post("/api/recommend",headers=h,json={"text":"想喝汤","in_stock":True}).json()["results"] == []
    d = c.post("/api/recommend",headers=h,json={"text":"想喝汤"}).json()
    assert {r["key"] for r in d["results"] if r["key"].startswith("R")} == {"R14","R16","R17"}


def test_kitchen_switch(app):
    c,db = app
    h = hdr(c)
    for enabled in (True, False):
        k = Kitchen(enabled=enabled,ingredients=["鸡翅"],equipment=["烤箱"],avoid=["花生"],
                    absent={"酱油":["花生"],"料酒":["花生"]})
        assert c.post("/api/kitchen",headers=h,json=k.model_dump()).status_code == 200
        assert db.kitchen() == k
        checks = c.get("/api/recipes/R09").json()
        assert checks["public_conservative"]["status"] == "未知"
        assert checks["personal_override"]["status"] == "通过"
        hits = c.post("/api/recommend",headers=h,json={"text":"想吃鸡翅"}).json()["results"]
        assert bool(hits) == enabled
        if enabled:
            assert hits[0]["tools"] == ["烤盘","碗"] and "料酒" in hits[0]["missing"]
    db.save_kitchen(Kitchen())
    assert digest(FULL.read_bytes()) == FULL_SHA


def test_food_form_conjunction(tmp_path):
    db = UserKB(tmp_path)
    c = Catalog()
    for idx,(title,items) in enumerate([("鱼香肉丝","猪肉"),("煎鲫鱼","鲫鱼"),("鱼片汤面","鱼片"),
                                        ("鱼片粥","鱼片"),("鲫鱼豆腐汤","鲫鱼、豆腐")]):
        key = f"U{idx:020x}"
        draft = offline(f"{title}\n食材：{items}\n步骤：\n1. 处理食材。")
        b = Builder(c,key,Graph())
        b.build(draft)
        snap = db.snapshot()
        db._append(Entry(key,key,key,draft.model_dump_json(),b.graph.serialize(format="nt")),snap.revision)
    lib = Library(c, db.snapshot())
    for q in ("想吃鱼且要喝汤","想吃鱼、想喝汤"):
        hits = lib.recommend(Request(text=q),Kitchen())["results"]
        assert [r["key"] for r in hits if r["key"].startswith("U")] == ["U00000000000000000004"]
        assert "鲫鱼 L2" in hits[0]["reasons"]
        assert not lib.recommend(Request(text=q),Kitchen(allergens=["花生"]))["results"]
