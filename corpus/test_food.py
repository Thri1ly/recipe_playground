import pytest
from fastapi.testclient import TestClient
from rdflib import RDF
from . import C
from v13.catalog import R,T,Catalog
from v13.library import Library,local_parser
from v13.store import Snapshot
from v13.web import create_app
from v14.planner import category

@pytest.mark.parametrize("q",["花生过敏","对花生过敏","我对花生、牛奶过敏","花生和鸡蛋都过敏",
                              "想吃鱼但花生过敏","花生过敏，想吃鱼","花生过敏和牛奶过敏"])
def test_allergy(q):
    intent=local_parser(q,set())
    assert not intent.unknown and "花生" in intent.allergens
    assert intent.require==(["鱼"] if "鱼" in q else [])
    assert len(intent.allergens)==1+int("牛奶" in q or "鸡蛋" in q)


def test_denial():
    for bad in ["对麻油过敏","对牛油过敏","花生不过敏","对秘密酱过敏","对花生和不明物过敏","过敏"]:
        result=local_parser(bad,set())
        assert result.unknown and not result.require
    for q in ["不吃花生和牛奶","忌口花生、牛奶","不能吃花生，牛奶","不吃 花生 和 牛奶","不要 花生、 牛奶","不含 花生 ， 牛奶"]:
        assert local_parser(q,set()).avoid==["花生","牛奶"]


def test_index():
    c=Catalog()
    lib=Library(c,Snapshot())
    for k in c.versions:
        row=lib.rows[k]
        title=row["title"]
        if c.records[k]["category"] in ("meat_dish","aquatic") or title in ("手抓饼","上汤娃娃菜","鸡蛋火腿炒黄瓜","茄子炖土豆"):
            assert category(row)=="荤菜",title
        if title in ("油焖大虾","玉米排骨汤"):
            assert "碗" not in str(row["plans"])
        if title=="豆豉鲮鱼油麦菜":
            g=c.corpus
            fish,=g.objects(R[k],R.usesIngredient)
            can,=g.subjects(R.hasComponent,fish)
            assert (fish,RDF.type,T.Fish) in g and (can,RDF.type,R.CompoundIngredient) in g
            assert not g.value(can,R.componentListComplete).toPython()
        if title in ("昂刺鱼豆腐汤","奶白鱼汤"):
            assert c.records[k]["note"] and "换" not in str(c.corpus.value(C[k+"s1"],R.stepText))
    assert sum(x['fish'] for x in c.audit())>=11


def test_all_four(tmp_path):
    with TestClient(create_app(tmp_path),base_url="http://127.0.0.1:8731") as c:
        c.headers['X-Notebook']=c.get("/api/session").json()["token"]
        ids={r["title"]:r["key"] for r in c.get("/api/recipes").json()["rows"]}
        for title,target,raw,opt in [('凉粉','花生','花生碎',False),('手抓饼','牛奶','芝士片',False),
             ('豆豉鲮鱼油麦菜','鱼','鲮鱼罐头',False),('排骨苦瓜汤','贝类','瑶柱',True),('螺蛳粉','贝类','螺蛳肉',True)]:
            k=ids[title]
            kitchen=dict(allergens=[target],absent={raw:[target]})
            c.post("/api/kitchen",json=kitchen).raise_for_status()
            d=c.get("/api/recipes/"+k).json()
            risk=d["personal_override"]
            assert risk["status"]=="冲突" and any(raw in h and ("可选或替代" if opt else "必选") in h and "L" in h for h in risk["hits"])
            rec=c.post("/api/recommend",json={"text":"对花生过敏"}).json()
            assert all(x["key"]!=k and x["personal_override"]["status"]=="通过" for x in rec["results"])
            assert c.get("/api/kitchen").json()["allergens"]==[target]
            assert c.get("/api/weeks/2027-01-04").json()["options"][k]["public"]=="冲突"
            lab=c.post("/api/lab/options",json={"base":k,"goal":"增甜"}).raise_for_status().json()
            assert not lab["options"] and "冲突" in str(lab["errors"])
        assert not c.post("/api/recommend",json={"text":"对麻油过敏"}).json()["results"]
