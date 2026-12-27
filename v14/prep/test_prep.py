"""End-to-end notebook requests use temporary SQLite files and no network listener."""
from concurrent.futures import ThreadPoolExecutor
import json
import sqlite3
from threading import Barrier

import pytest
from fastapi.testclient import TestClient
from rdflib import Graph

from v13.build import Builder
from v13.catalog import Catalog
from v13.contract import offline
from v13.library import Library
from v13.store import Kitchen, Entry, Snapshot, UserKB
from v13.web import create_app
from .evaluate import fixed
from .extract import actions, batches, durations
from .knowledge import knowledge
from .safety import review
from .schedule import plan_meal, topology, resources

START = "2026-12-28"
MEAL = "2026-12-29/晚餐"
KEYS = ["R42","C51a4793a1e08","C9d5b2964d96a","C949bd05cd61f"]
URL = "/api/weeks/" + START


@pytest.fixture(scope="module")
def catalog():
    return Catalog()


@pytest.fixture(scope="module")
def meals(catalog):
    return dict(fixed(Library(catalog, Snapshot())))


def connect(path):
    c = TestClient(create_app(path), base_url="http://127.0.0.1:8731")
    c.headers["X-Notebook"] = c.get("/api/session").json()["token"]
    return c


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    path = tmp_path_factory.mktemp("prep")
    with connect(path) as c:
        yield c, UserKB(path)


def change(c, action, url=URL, **args):
    response = c.post(url, json=dict(action=action, revision=c.get(url).json()["revision"], **args))
    assert response.status_code == 200, response.text[:300]
    return response.json()


def read(c, slot=MEAL, **args):
    r = c.get("/api/prep", params=dict(slot=slot, **args))
    assert r.status_code == 200, r.text[:300]
    return r.json()


def update(c, view, status=200, **data):
    r = c.post("/api/prep", json=dict(slot=view["slot"], revision=view["revision"], **data))
    assert r.status_code == status, r.text[:300]
    return r.json()


def test_all_edges_and_time(edition, edition_library):
    from . import knowledge as loader
    meals = dict(fixed(edition_library))
    assert len(meals) == 14
    for group in meals.values():
        view = plan_meal(group, {}, 2, None)
        assert not view["time"]["conflict"] and view["time"]["window_minutes"] is None
        seen = set()
        for step in view["order"]:
            assert set(step["after"]) <= seen
            assert step["id"] not in seen and step["seq"] == len(seen)+1
            seen.add(step["id"])
        assert len(seen) == sum(len(d["steps"]) for d in group)
    with pytest.raises(ValueError):
        list(topology([dict(id="x", after=["y"]), dict(id="y", after=["x"])]))
    profiles, _, _, cards, _ = knowledge()
    assert len(profiles) == (80 if edition.legacy else 175) and len(cards) == 40
    assert len(Graph().parse(loader.HERE / "handling.ttl")) == (1117 if edition.legacy else 2536)
    if not edition.legacy:
        assert profiles["扇贝柱"]["group"] == "生水产"
        assert profiles["去皮鸡柳"]["group"] == "生禽"


def test_evening(meals):
    one, two = [plan_meal(meals[MEAL], {}, n, 40) for n in [1,2]]
    assert two["time"]["elapsed_lower_seconds"] >= 2700 and two["time"]["conflict"]
    assert two["time"]["hands_lower_seconds"] == 120
    assert two["waits"][0]["seconds"] == 2700 and two["waits"][0]["conflict"]
    assert not two["blocked"] and set(two["pending"]) == set(KEYS[2:])
    assert not any(s["task"] for s in two["order"] if s["key"] in two["pending"])
    assert [q["kind"] for q in two["questions"]] == ["熟透","初态"]
    garlic, = [b for b in two["preparation"] if b["merge_opportunity"]]
    assert [(a["name"], a["source"]["raw"]) for a in garlic["parts"]] == [("蒜","5–8 瓣")]
    assert len(garlic["executable"]) == 1 and not garlic["merged"] and not garlic["executable_merge"]
    assert any(g["label"].startswith("大葱") and not g["id"] for g in two["preparation"])
    assert any("切法不同" in pair["reasons"] for pair in two["refused"])
    assert all(s.get("burner", 1) == 1 for s in one["order"])
    assert any(s.get("burner") == 2 and s["line"] == 49 for s in two["order"])
    assert any(o["evidence"][0][0] == 46 and not o["preview_only"] for o in one["opportunities"])
    assert any(r["resource"] == ["通用灶"] for r in one["resources"])
    assert any(r["resource"] == "锅" for r in two["resources"])


def test_devices_and_durations():
    assert resources(dict(plans=[]), {"text":"锅中加水"}) == ["通用灶","锅"]
    assert resources(dict(plans=[]), {"text":"放入电压力锅煮"}) == ["电压力锅"]
    assert resources(dict(plans=[]), {"text":"烤箱预热"}) == ["烤箱"]
    assert list(durations("慢炖至软")) == []
    assert list(durations("鸡翅腌制 30-40 分钟"))[0]["high"] == 2400
    assert list(durations("炒约40秒"))[0]["conditional"]


@pytest.mark.parametrize("name,step", [
    ("银耳","常温浸泡一夜，煮熟。"), ("木耳","前一天泡发，第二天炒15分钟。"),
    ("干木耳","木耳冷水泡4小时，煮12分钟。"), ("鸡肉","放在台面上解冻，再加热。"),
    ("鸡腿","室温腌30分钟后烤熟。"), ("花甲","吐沙即可杀菌。"), ("鲜木耳","洗净后直接凉拌。")])
def test_unsafe(name, step):
    d = dict(key="other", title="新试做", uses=[dict(binding="b", optional=False, line=2, key="other",
             title="新试做", usage="urn:u", name=name, ingredient="urn:ingredient", evidence=name)],
             steps=[dict(line=4,id="one",text=step)])
    assert review(d,{})["issues"]


def test_no_merge_when_unsafe(meals):
    first = plan_meal(meals[MEAL], {}, 2, None)
    a, b = [a for a in first["cuts"] if a["name"] == "蒜"]
    for change_b in [dict(movable=False),dict(cut="末"),dict(group="待加热"),
                     dict(source=dict(b["source"], ingredient="different"))]:
        groups, refused = batches([a,dict(b,**change_b)])
        assert all(len(g["parts"]) == 1 for g in groups) and refused


def test_unknown_and_conditional(meals):
    group = meals["2027-01-02/晚餐"]
    view = plan_meal(group, {}, 2, None)
    mushroom = next(q for q in view["questions"] if q["name"] == "香菇")
    wet = plan_meal(group, {mushroom["id"]:"鲜湿"}, 2, None)
    dry = plan_meal(group, {mushroom["id"]:"干"}, 2, None)
    assert any(w["seconds"] == 1200 for w in dry["waits"])
    assert not any(w["seconds"] == 1200 for w in wet["waits"])
    assert not any("泡发" in r["message"] for r in wet["reminders"])
    assert any("泡发" in r["message"] for r in dry["reminders"])
    alt = plan_meal(meals["2026-12-29/午餐"], {}, 1, 40)
    assert any("电压力锅" in s["devices"] and s["alternative"] and not s["task"] for s in alt["order"])
    # One burner must also cover edamame, greens and corn. Pressure cooking is an alternative.
    assert alt["time"]["elapsed_lower_seconds"] == 7200 + 1200 + 30 + 210
    assert plan_meal(meals["2026-12-29/午餐"], {}, 2, 40)["time"]["elapsed_lower_seconds"] == 7200


def test_new_dish_uses_no_title_rules(meals):
    group = meals[MEAL]
    a = next(u for u in group[0]["uses"] if u["name"] == "蒜")
    cases = []
    for i,text in enumerate(["蒜切碎，调汁。", "切碎蒜拌酱油调汁。", "先煮熟蒜再切碎蒜调汁。"]):
        key = str(i)
        dish = dict(key=key,title="自拟", form="", uses=[dict(a,key=key,binding=key)],
                    steps=[dict(id=key,text=text,index=0,line=3,after=[],parallel=[])])
        cases.extend(actions(dish))
    groups, refused = batches(cases)
    assert len(cases)==3 and len(groups)==1 and len(groups[0]["parts"])==2 and len(refused)==2


def test_old_store_restart_stale_and_scope(client):
    c, db = client
    week = change(c,"batch",slot=MEAL,keys=KEYS)
    other = START+"/午餐"
    change(c,"batch",slot=other,keys=KEYS)
    before = db.week_context(START)
    v = read(c, arrival="18:50", serve="19:30")
    assert v["time"]["window_minutes"] == 40 and v["settings"]["burners"] == 2
    assert not sqlite3.connect(db.file).execute("SELECT name FROM sqlite_master WHERE name='meal_prep'").fetchone()
    assert [s["key"] for s in v["dishes"]] == KEYS and v["mode"] == "balanced"
    q = next(q["id"] for q in v["questions"] if q["kind"] == "初态")
    for other_view, answer in [(read(c,other),"冷冻"), (v,"已经处理")]:
        update(c,other_view,422,answers={q:answer})
    task = v["preparation"][0]["id"]
    update(c,read(c,other),422,checks={task:True})
    st = update(c,v,answers={q:"冷冻"},settings=dict(burners=1,arrival="18:50",serve="19:30"))
    assert any("冷藏解冻" in r["message"] for r in st["reminders"])
    update(c,v,422,checks={task:True})
    st = update(c,st,answers={q:"鲜或已解冻"})
    assert not any("冷藏解冻" in r["message"] for r in st["reminders"])
    checked = update(c,st,checks={task:True})
    assert checked["preparation"][0]["done"] and db.week_context(START) == before
    with connect(db.file.parent) as c2:
        after = read(c2)
        assert after["preparation"][0]["done"] and after["settings"]["burners"] == 1
        assert next(x["answer"] for x in after["questions"] if x["id"] == q) == "鲜或已解冻"
        assert not read(c2,other)["preparation"][0]["done"]
        update(c2,after,checks={task:False})
    assert not read(c)["preparation"][0]["done"]
    change(c,"remove",slot=MEAL,key=KEYS[-1])
    update(c,checked,422,checks={task:True})
    for params in [dict(burners=3),dict(arrival="33:30"),dict(arrival="20:00",serve="19:30")]:
        assert c.get("/api/prep",params=dict(slot=MEAL,**params)).status_code == 422
    assert c.get("/api/prep",params=dict(slot="2026-12-01/夜宵")).status_code == 422


def test_race_and_unaffected_dish(client,monkeypatch):
    c,db = client
    slot = START+"/晚餐"
    change(c,"batch",slot=slot,keys=["R42","R02","R04"])
    v = read(c,slot)
    task = v["order"][0]["task"]
    barrier = Barrier(2)
    save = UserKB.save_prep
    def race(*args):
        barrier.wait(timeout=30)
        return save(*args)
    with monkeypatch.context() as m:
        m.setattr(UserKB,"save_prep",race)
        with ThreadPoolExecutor(2) as pool:
            statuses = list(pool.map(lambda _: c.post("/api/prep", json=dict(slot=slot,
                            revision=v["revision"],checks={task:True})).status_code,range(2)))
        assert sorted(statuses) == [200,422]
    change(c,"remove",slot=slot,key="R02")
    assert any(s["task"] == task and s["done"] for s in read(c,slot)["order"])
    change(c,"remove",slot=slot,key="R42")
    change(c,"add",slot=slot,key="R42")
    assert not any(s["done"] for s in read(c,slot)["order"])
    v = read(c,slot)
    update(c,v,checks={v["order"][0]["task"]:True})
    change(c,"apply",settings=dict(people=5))
    assert not any(s["done"] for s in read(c,slot)["order"])
    change(c,"apply",settings=dict(people=2))
    assert not any(s["done"] for s in read(c,slot)["order"])


def test_shopping_and_kitchen_write_race(client,monkeypatch):
    c,db = client
    slot = "2026-12-31/午餐"
    change(c,"pick",slot=slot,key="R42")
    db.save_kitchen(Kitchen(ingredients=["蒜"]))
    v = read(c,slot)
    garlic = next(u for u in v["dishes"][0]["uses"] if u["name"] == "蒜")
    assert garlic["stock"] and "待核" in garlic["stock_note"]
    cart = c.get(URL+"/shopping",params=dict(slot=slot, revision=v["week_revision"])).json()
    assert {s["usage"] for i in cart["items"]+cart["pending"] for s in i.get("sources") or [i["source"]]} == {
        u["usage"] for u in v["dishes"][0]["uses"]}
    save = UserKB.save_prep
    def race(*args):
        db.save_kitchen(Kitchen(enabled=False, ingredients=["蒜"]))
        return save(*args)
    with monkeypatch.context() as m:
        m.setattr(UserKB,"save_prep",race)
        update(c,v,422,checks={v["order"][0]["task"]:True})
    after = read(c,slot)
    garlic = next(u for u in after["dishes"][0]["uses"] if u["name"] == "蒜")
    assert not garlic["stock"] and garlic["recorded"] and not after["order"][0]["done"]
    db.save_kitchen(Kitchen())


def test_private_and_allergy(client,catalog):
    c,db = client
    slot="2027-01-03/午餐"
    key = "U" + "9"*20
    draft = offline("晚归家常试作\n食材：鸡肉 200克、羊肉 100克、蒜 2瓣\n步骤：\n1. 蒜切碎。\n2. 鸡肉羊肉煮熟。")
    builder = Builder(catalog,key,Graph())
    builder.build(draft)
    db._append(Entry(key,key,key,draft.model_dump_json(),builder.graph.serialize(format="nt")),db.snapshot().revision)
    change(c,"apply",settings=dict(modes={"午餐":"single"}))
    change(c,"pick",slot=slot,key=key)
    view=read(c,slot)
    assert view["mode"] == "single" and view["dishes"][0]["private"]
    q1,q2 = view["questions"]
    assert q1["line"] == q2["line"] and q1["id"] != q2["id"]
    saved=update(c,view,answers={q1["id"]:"冷冻"})
    assert saved["questions"][1]["answer"] is None
    db.save_kitchen(Kitchen(enabled=False,allergens=["鸡肉"]))
    update(c,saved,422,answers={q2["id"]:"冷冻"})
    failed=read(c,slot)
    assert failed["excluded"] and not failed["order"] and not failed["questions"]
    db.save_kitchen(Kitchen(avoid=["鸡肉"]))
    assert read(c,slot)["excluded"]
    db.save_kitchen(Kitchen())
    db.remove(key,db.snapshot().revision)
    assert read(c,slot)["excluded"] and not read(c,slot)["order"]


def test_cross_week_feed(client):
    c,db = client
    change(c,"pick",slot="2027-01-03/晚餐",key="R09")
    change(c,"pick",url="/api/weeks/2027-01-04",slot="2027-01-04/午餐",key="R09")
    result=c.get("/api/prep/attention",params=dict(today="2027-01-03")).json()
    assert [r["slot"] for r in result["slots"] if r["waits"]] == ["2027-01-03/晚餐","2027-01-04/午餐"]
    assert all("order" not in s and "preparation" not in s for s in result["slots"])
