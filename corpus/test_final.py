"""End-to-end API boundaries on fresh SQLite databases, independent of the UI."""
import csv
from hashlib import sha256

from fastapi.testclient import TestClient
import pytest
from v13.web import create_app
from v13.catalog import ROOT
from v13.library import local_parser
from v13.contract import offline

WEEK="/api/weeks/2027-01-04"


@pytest.fixture(scope="module")
def api(tmp_path_factory):
    with TestClient(create_app(tmp_path_factory.mktemp("final")),base_url="http://127.0.0.1:8731") as c:
        c.headers["X-Notebook"]=c.get("/api/session").json()["token"]
        yield c


def test_types_and_source(edition, edition_api):
    api = edition_api
    src=offline((ROOT/"v14/beef.txt").read_text(encoding="utf8"))
    assert [s.line for s in src.steps]==[5,6,7] and "来源说明" in src.source.text
    assert api.get("/favicon.ico").headers["content-type"].startswith("image/svg+xml")
    rows=api.get("/api/recipes").json()["rows"]
    assert len(rows) == len({r["key"] for r in rows}) == edition.total
    sea={r["title"] for r in rows if r["seafood"]}
    veg={r["title"] for r in rows if r["vegetable"]}
    assert len(sea) == (15 if edition.legacy else 42)
    assert len(veg) == (33 if edition.legacy else 81)
    assert {"豆豉鲮鱼油麦菜","白灼虾","奶白鱼汤"}<=sea
    if not edition.legacy:
        assert {"干烧虾仁炒滑蛋", "芝麻金枪鱼拌胡萝卜", "白菜豆腐鱼头汤"} <= sea
        assert "椒麻西葫芦片" in veg and "白菜豆腐鱼头汤" not in veg
    assert not sea.intersection({"排骨苦瓜汤","韭菜盒子","炒茄子","鱼香肉丝"})
    assert not veg.intersection({"手抓饼","鱼香肉丝","豆豉鲮鱼油麦菜","昂刺鱼豆腐汤"})
    assert any("." in i["amount"] for r in rows for i in r["ingredients"])
    assert not any(i["amount"].endswith(".0 g") for r in rows for i in r["ingredients"])


def test_public_previews(edition, edition_api):
    api = edition_api
    rows = {r["key"]: r for r in api.get("/api/recipes").json()["rows"]}
    with (ROOT / "corpus/previews/index.csv").open(encoding="utf-8-sig", newline="") as stream:
        manifest = list(csv.DictReader(stream))
    assert len(rows) == edition.total
    photographed = {k for k,r in rows.items() if r["photo"]}
    assert len(manifest) == len(photographed) == 168
    assert {item["编号"] for item in manifest} == photographed
    assert len({item["SHA256"] for item in manifest}) == len(photographed)
    assert sum(bool(rows[k]["ai_photo"]) for k in photographed) == 147
    with (ROOT / "corpus/family/index.csv").open(encoding="utf-8-sig", newline="") as stream:
        family = {r["编号"] for r in csv.DictReader(stream)}
    assert len(family) == 232 and family.isdisjoint(photographed)
    assert rows.keys() - photographed == (set() if edition.legacy else family)
    for k in rows.keys() - photographed:
        assert not rows[k]["ai_photo"]
        for subdir in ("", "ai/"):
            assert api.get(f"/static/photos/{subdir}{k}.webp").status_code == 404
    for item in manifest:
        key = item["编号"]
        row = rows[key]
        assert row["photo"] and row["title"] == item["菜名"]
        assert item["状态"] == ("已生成" if row["ai_photo"] else "原图保留")
        assert bool(item["提示词"]) == row["ai_photo"]
        if row["ai_photo"]:
            assert row["title"] + "。" in item["提示词"]
        path = "static/photos/" + ("ai/" if row["ai_photo"] else "") + key + ".webp"
        assert item["文件"] == "v13/" + path
        response = api.get("/" + path)
        assert response.status_code == 200 and response.content[8:12] == b"WEBP"
        assert sha256(response.content).hexdigest() == item["SHA256"]


def test_style_and_allergy(edition, edition_api):
    api = edition_api
    for phrase in ("花生过敏 想吃鱼","对花生过敏  我想吃鱼","想吃鱼但花生过敏"):
        i=local_parser(phrase,set())
        assert i.require==["鱼"] and i.allergens==["花生"] and not i.unknown
    for phrase in ("花生过敏 想吃花生","麻油过敏 想吃鱼","花生不过敏","想吃荤菜和素菜"):
        assert local_parser(phrase,set()).unknown
    def search(text):
        return api.post("/api/recommend",json={"text":text}).raise_for_status().json()
    rows={r["key"]:r for r in api.get("/api/recipes").json()["rows"]}
    def keys(text):
        return {x["key"] for x in search(text)["results"]}
    veggie=keys("素菜")
    fast=keys("快手")
    assert veggie and all(rows[k]["complete"] and not rows[k]["supplement"] for k in veggie)
    assert "R27" not in veggie
    assert fast=={k for k,r in rows.items() if r["minutes"] and 0<r["minutes"]<=20}
    assert keys("快手素菜")==fast&veggie
    assert keys("荤菜且快手")==keys("荤菜")&fast
    assert search("快手菜 15分钟内")["intent"]["minutes"]==15
    d=search("花生过敏")
    assert d["incomplete"]>0 and d["incomplete"]<=d["excluded"]["忌口或过敏原未知"]
    assert d["incomplete"] == (124 if edition.legacy else 325)
    assert d["excluded"] == {"忌口或过敏原未知": 145 if edition.legacy else 346,
                             "忌口或过敏原冲突": 10 if edition.legacy else 41}
    assert len(d["results"]) + sum(d["excluded"].values()) == edition.total
    assert len(d["results"]) == 13 and all(rows[i["key"]]["complete"] for i in d["results"])
    assert not keys("花生过敏 想吃鱼")
    assert {rows[k]["title"] for k in keys("鱼汤")} == edition.fish_soups


def test_atomic_week(api):
    ids={r["title"]:r["key"] for r in api.get("/api/recipes").json()["rows"]}
    a,b=ids["清炒菜心"],ids["番茄牛肉蛋花汤"]
    def read():
        return api.get(WEEK).json()
    def change(w,action="batch",code=200,**kw):
        res=api.post(WEEK,json=dict(action=action,slot=w["slots"][0]["id"],revision=w["revision"],**kw))
        assert res.status_code==code,res.text[:160]
        return res.json()
    def reject(w,keys):
        before=read()
        change(w,keys=keys,code=422)
        assert before==read()
    orig=api.post(WEEK,json=dict(action="apply",revision=read()["revision"],
                                settings={"modes":{"午餐":"single"}})).raise_for_status().json()
    for bad in ([],[a,a],[a,"missing"]):
        reject(orig,bad)
    w=change(orig,keys=[a,b])
    assert [x["key"] for x in w["slots"][0]["dishes"]]==[a,b]
    assert w["days"][w["start"]]["valid_dishes"]==2
    indices=[i for group in w["pending_groups"].values() for variant in group.values() for i in variant]
    assert sorted(indices)==list(range(len(w["pending"])))
    assert {i["name"]:i["amount"] for i in w["items"]}["牛肉"]=="300"
    reject(orig,["R06"])
    reject(w,["R06",b])
    locked=change(w,"lock")
    reject(locked,["R06"])
    w=change(locked,"unlock")
    w=change(w,keys=["R06"])
    assert len(w["slots"][0]["dishes"])==3
    assert w["days"][w["start"]]["covered"]>0
    w=change(w,"swap",key=b)
    assert [x["key"] for x in w["slots"][0]["dishes"]][::2]==[a,"R06"]
    api.post("/api/kitchen",json={"allergens":["花生"]}).raise_for_status()
    try:
        w=read()
        assert not w["slots"][0]["valid"] and not w["pending"] and not w["items"]
        reject(w,["R02"])
        k=ids["凉粉"]
        hits=api.get("/api/recipes/"+k).json()["public_conservative"]["hits"]
        assert any(h.count("花生碎")==1 and "L11" in h for h in hits)
        other="/api/weeks/2027-02-01"
        before=api.get(other).json()
        allowed=next(k for k,v in before["options"].items() if not v["weekday"])
        res=api.post(other,json=dict(action="batch",revision=before["revision"],
                     slot=before["slots"][0]["id"],keys=[allowed,k]))
        assert res.status_code==422 and api.get(other).json()==before
        assert not api.post("/api/recommend",json={"text":"快手鱼汤"}).json()["results"]
        assert api.get("/api/kitchen").json()["allergens"]==["花生"]
    finally:
        api.post("/api/kitchen",json={}).raise_for_status()


def test_pairs(edition, edition_api):
    api = edition_api
    for goal in ("增甜","去腥","解腻"):
        d=api.post("/api/lab/availability",json={"goal":goal}).raise_for_status().json()
        assert len(d) == edition.total and set(d.values()) == {"可试搭配", "暂无依据"}
        assert {k for k in d if d[k] == "可试搭配"} == {
            "增甜": {"R03", "R09", "C28a9b2f06a8d", "C24562260b0e1"},
            "去腥": {"R09", "C28a9b2f06a8d"}, "解腻": {"R09"}}[goal]
        for k in (k for k in d if d[k]=="可试搭配"):
            assert api.post("/api/lab/options",json={"base":k,"goal":goal}).json()["options"]
    d=api.post("/api/lab/availability",json={"goal":"增甜","minutes":60}).json()
    assert len(d) == edition.total and set(d.values()) == {"条件受限"}
