"""Integration through the shared application, with private temporary SQLite files."""
from datetime import date
from fractions import Fraction
import json
import sqlite3

import pytest
from fastapi.testclient import TestClient
from rdflib import Graph, Literal

from v13.build import Builder
from v13.catalog import Catalog, FULL, FULL_SHA, R, digest
from v13.contract import offline
from v13.library import Library
from v13.store import Entry, Kitchen, Snapshot, UserKB
from v13.web import create_app
from . import planner
from .planner import Planner, Settings
from .shopping import number, purchase

START = "2026-12-28"
SLOT = START + "/午餐"
URL = "/api/weeks/" + START


@pytest.fixture(scope="module")
def lib():
    return Library(Catalog(), Snapshot())


def plan(lib, profile=None, **settings):
    return Planner(lib, profile or Kitchen(), date.fromisoformat(START), {}, Settings(**settings))


def test_determinism_and_family(lib):
    def run():
        p = plan(lib, Kitchen(ingredients=["西红柿", "鸡蛋"]))
        p.change(planner.Change(action="generate", revision="x" * 64))
        return p.render()
    w = run()
    assert w == run()
    assert len(w["days"]) == 7 and len(w["slots"]) == 14
    selected = [w["options"][s["key"]] for s in w["slots"]]
    assert len({x["family"] for x in selected}) == 14
    assert {"荤菜", "蔬菜", "汤", "主食"} <= {x["kind"] for x in selected}
    assert any("库存" in s["reason"] for s in w["slots"])
    assert any("共用" in s["reason"] for s in w["slots"])
    for group in (["R20","R21"], ["R30","R31","R32"], ["R45","R46"]):
        assert len({w["options"][k]["family"] for k in group}) == 1


def test_strict_tools_and_time(lib):
    p = plan(lib, Kitchen(equipment=["炒锅"]), tools_ready=True)
    assert not p.options["R08"]["weekday"]
    assert "缺少厨具" in p.options["R09"]["weekday"]
    assert "无可核实厨具方案" in p.options["R02"]["weekday"]
    assert all(x["weekday"] for x in plan(lib, tools_ready=True).options.values())
    assert all(x["weekday"] for x in plan(lib, Kitchen(enabled=False, equipment=["炒锅"]),
                                         tools_ready=True).options.values())
    timed = plan(lib, minutes=10, meals=["晚餐", "早餐"])
    assert list(timed.positions)[0].endswith("早餐")
    assert not timed.options["R01"]["weekday"]
    assert "超出工作日上限" in timed.options["R02"]["weekday"]
    assert "总时长未知" in timed.options["R09"]["weekday"]
    assert not timed.options["R09"]["weekend"]
    assert not plan(lib).options["R09"]["weekday"]


def test_avoid_override_and_allergy(lib):
    claims = {"料酒": ["花生"], "酱油": ["花生"]}
    for enabled in [True, False]:
        x = plan(lib, Kitchen(enabled=enabled, avoid=["花生"], absent=claims)).options["R09"]
        assert (x["public"], x["personal"]) == ("未知", "通过")
        assert bool(x["weekday"]) != enabled
    p = plan(lib, Kitchen(allergens=["花生"], absent=claims))
    assert p.options["R09"]["weekend"] == ["忌口或过敏原未知"]
    assert p.options["R24"]["weekend"] == ["忌口或过敏原冲突"]
    with pytest.raises(ValueError, match="未知"):
        p.choose(SLOT, "R09", "手动选菜")
    assert all(x["weekday"] for x in plan(lib, Kitchen(avoid=["尚未识别的原料"])).options.values())


def test_merge_pending_stock_and_coverage(lib):
    p = plan(lib, Kitchen(ingredients=["清水", "食盐"]), people=3)
    for pos, key in zip(p.positions, ["R02", "R22", "R06", "R07", "R03", "R04"]):
        p.choose(pos, key, "手动选菜")
    w = p.render()
    water, = [i for i in w["items"] if i["name"] == "水"]
    assert water["amount"] == "4575" and water["unit"] == "ml" and water["stock"]
    assert sorted(s["amount"] for s in water["sources"]) == ["1500", "3000", "75"]
    assert {s["key"] for s in water["sources"]} == {"R02", "R22"}
    salt, = [i for i in w["items"] if i["name"] == "盐"]
    assert salt["amount"] == "18" and salt["stock"]
    assert all(s["line"] and s["date"] and s["meal"] for s in salt["sources"])
    assert sum(len(i["sources"]) for i in w["items"]) + len(w["pending"]) == sum(
        day["total"] for day in w["days"].values())
    why = {i["reason"] for i in w["pending"]}
    assert {"区间", "定性或约数", "条件用量", "缺用量", "计件或单位未换算"} <= why
    assert all("份数不确定" in x["reason"] for x in w["pending"] if x["source"]["key"] == "R03")
    assert not any(s["key"] == "R03" for i in w["items"] for s in i["sources"])
    d = w["days"][START]
    assert d["covered"] == 4 and d["total"] == 10 and d["gaps"]
    assert d["kcal"] == [round(float(x)*1.5, 1) for x in lib.rows["R02"]["nutrition"]["subtotal"]["kcal"]]
    assert w["days"]["2027-01-03"]["kcal"] is None
    assert len(w["days"]["2027-01-03"]["gaps"]) == 2


def test_unknown_serving_and_no_conversion(lib):
    p = plan(lib)
    p.choose(SLOT, "R03", "手动选菜")
    w = p.render()
    assert not w["items"] and w["pending"] and w["days"][START]["kcal"] is None
    assert "区间" in p.options["R03"]["basis"]
    assert number(Fraction(1, 3)) == "1/3"
    assert number(Fraction(7, 8)) == "0.875"


@pytest.mark.parametrize("unit,target,amount", [("kg", "g", "375"), ("L", "ml", "375"), ("勺", None, None)])
def test_dimensions(lib, unit, target, amount):
    draft = offline(f"试验汤\n食材：水 0.25{unit}\n步骤：\n1. 处理食材。")
    b = Builder(lib.catalog, "U" + "1"*20, Graph())
    b.build(draft)
    u, = b.graph.subjects(R.hasQuantity, None)
    g = lib.graph + b.graph
    _, reason, base, value = purchase(g, u, Fraction(3, 2))
    assert base == target and (number(value) if value else None) == amount
    assert bool(reason) == (amount is None)
    g.set((u, R.isOptional, Literal(True)))
    assert "可选" in purchase(g, u, Fraction(3, 2))[1]


@pytest.fixture
def api(tmp_path_factory):
    path = tmp_path_factory.mktemp("server")
    with TestClient(create_app(path, 8814), base_url="http://127.0.0.1:8814") as c:
        c.headers["X-Notebook"] = c.get("/api/session").json()["token"]
        yield c, UserKB(path)


def post(c, w, action, expected=200, **more):
    result = c.post(URL, json=dict(action=action, revision=w["revision"], **more))
    assert result.status_code == expected, result.text[:250]
    return result.json()


def test_app_lock_and_revision(api):
    c, db = api
    assert c.get("/static/week.js").headers["content-type"].startswith("text/javascript")
    w = c.get(URL).json()
    assert not db.file.exists()
    assert c.get("/api/weeks/2026-12-29").status_code == 422
    assert c.post(URL, headers={"X-Notebook":""}, json={}).status_code == 403
    for settings in ({"people":0}, {"meals":[]}, {"meals":["午餐","午餐"]}, {"minutes":0}):
        post(c, w, "apply", expected=422, settings=settings)
    x = post(c, w, "generate")
    post(c, w, "generate", expected=422)
    y = post(c, x, "lock", slot=SLOT)
    for action in ("swap", "clear", "pick"):
        post(c, y, action, expected=422, slot=SLOT, key="R02" if action=="pick" else None)
    post(c, y, "generate", expected=422, settings={"meals":["晚餐"]})
    z = post(c, y, "generate")
    assert z["slots"][0] == y["slots"][0] and z["slots"][1:] != y["slots"][1:]
    assert not c.get("/api/weeks/2027-01-04").json()["saved"]
    assert c.get(URL).json() == z
    z = post(c, z, "unlock", slot=SLOT)
    swapped = post(c, z, "swap", slot=SLOT)
    assert swapped["slots"][0]["key"] != z["slots"][0]["key"]
    assert swapped["slots"][1:] == z["slots"][1:] and z["items"] != swapped["items"]


def test_multi_dish_actions_and_summary(api):
    c, _ = api
    initial = c.get(URL).json()
    w = post(c, initial, "pick", slot=SLOT, key="R02")
    w = post(c, w, "add", slot=SLOT, key="R06")
    w = post(c, w, "pick", slot=SLOT, key="R22")
    dishes = w["slots"][0]["dishes"]
    assert [x["key"] for x in dishes] == ["R02", "R06", "R22"]
    assert w["days"][START]["kcal"] == [275, 386.7] and len(w["pending"]) == 9
    assert w["days"][START]["covered"] == 8 and w["days"][START]["total"] == 16
    salt, = [x for x in w["items"] if x["name"] == "盐"]
    assert salt["amount"] == "9" and {x["key"] for x in salt["sources"]} == {"R02", "R06"}
    for action, key in [("add","R02"), ("remove","R09"), ("clear",None), ("swap",None)]:
        post(c, w, action, expected=422, slot=SLOT, key=key)
    post(c, w, "apply", expected=422, settings={"meals":["晚餐"]})
    assert c.get(URL).json() == w
    w = post(c, w, "lock", slot=SLOT)
    for action in ("swap", "remove", "recheck", "add"):
        post(c, w, action, expected=422, slot=SLOT, key="R04" if action=="add" else "R06")
    post(c, w, "generate", expected=422, settings={"meals":["晚餐"]}, confirm_drop=True)
    w = post(c, w, "unlock", slot=SLOT)
    w = post(c, w, "remove", slot=SLOT, key="R06")
    assert w["slots"][0]["dishes"] == dishes[::2]
    assert w["days"][START]["kcal"] == [8.9, 13.4] and len(w["pending"]) == 5
    assert w["days"][START]["covered"] == 4 and w["days"][START]["total"] == 10
    assert all(s["key"] != "R06" for i in w["items"] for s in i["sources"])
    assert all(i["source"]["key"] != "R06" for i in w["pending"])
    for key in ("R02", "R22"):
        w = post(c, w, "remove", slot=SLOT, key=key)
    for k in ("slots", "days", "items", "pending", "options"):
        assert w[k] == initial[k]


def test_legacy_week_recheck_and_partial_conflict(api):
    c, db = api
    old = dict(key="R04", title="糖拌西红柿", locked=True, version=FULL_SHA, rules="1.4.1", reason="手动选菜")
    saved = json.dumps(dict(picks={SLOT: old}, roll=2, settings=Settings().model_dump()))
    db.save_week(START, saved, db.week_context(START))
    w = c.get(URL).json()
    assert db.week_context(START)[2] == saved and w["roll"] == 2
    assert w["slots"][0]["locked"] and w["slots"][0]["dishes"][0]["valid"]
    w = post(c, w, "unlock", slot=SLOT)
    for key in ("R09","R24"):
        w = post(c, w, "add", slot=SLOT, key=key)
    original = w["slots"][0]
    w = post(c, w, "generate")
    assert w["slots"][0] == original
    w = post(c, w, "swap", slot=SLOT, key="R09")
    changed = w["slots"][0]["dishes"]
    assert changed[::2] == original["dishes"][::2]
    assert changed[1]["key"] not in ("R04", "R09", "R24")
    w = post(c, w, "lock", slot=SLOT)
    db.save_kitchen(Kitchen(allergens=["花生"]))
    w = c.get(URL).json()
    s = w["slots"][0]
    assert s["locked"] and not s["valid"] and s["dishes"][0]["valid"]
    assert "忌口或过敏原冲突" in s["dishes"][2]["errors"]
    assert any(src["key"] == "R04" for i in w["items"] for src in i["sources"])
    assert not any(src["key"] == "R24" for i in w["items"] for src in i["sources"])
    w = post(c, w, "unlock", slot=SLOT)
    for action, key in (("recheck","R24"), ("add","R09"), ("lock",None)):
        post(c, w, action, slot=SLOT, key=key, expected=422)
    w = post(c, w, "apply", settings={"meals":["晚餐"]}, confirm_drop=True)
    assert all(s["meal"] == "晚餐" for s in w["slots"])


def test_recheck_conflicts_and_no_solution(api, monkeypatch):
    c, db = api
    w = post(c, c.get(URL).json(), "pick", slot=SLOT, key="R09")
    w = post(c, w, "lock", slot=SLOT)
    timed = post(c, w, "apply", settings={"minutes":10})
    assert timed["slots"][0]["errors"] == ["总时长未知"]
    db.save_kitchen(Kitchen(avoid=["未知禁忌"]))
    post(c, timed, "generate", expected=422)
    current = c.get(URL).json()
    assert not current["items"] and not current["pending"] and current["slots"][0]["locked"]
    no = post(c, current, "generate")
    assert all(not s["key"] for s in no["slots"][1:])
    assert no["slots"][0]["key"] == "R09" and no["excluded"]["weekday"]["reasons"]
    db.save_kitchen(Kitchen())
    monkeypatch.setattr(planner, "RULES", "future")
    assert any("规则" in e for e in c.get(URL).json()["slots"][0]["errors"])


def test_old_database_and_personal_replacement(lib, tmp_path):
    db = UserKB(tmp_path)
    key = "U" + "3"*20
    draft = offline("清汤试作\n食材：盐 2g\n步骤：\n1. 化开。")
    b = Builder(lib.catalog, key, Graph())
    b.build(draft)
    payload, triples = draft.model_dump_json(), b.graph.serialize(format="nt")
    kitchen = Kitchen(ingredients=["盐"])
    with sqlite3.connect(db.file) as con:
        con.executescript("""
            CREATE TABLE recipes(key TEXT PRIMARY KEY, source TEXT UNIQUE, fingerprint TEXT UNIQUE,
                                 payload TEXT NOT NULL, triples TEXT NOT NULL);
            CREATE TABLE kitchen(id INTEGER PRIMARY KEY, data TEXT NOT NULL);""")
        con.execute("INSERT INTO recipes VALUES(?,?,?,?,?)", (key,key,key,payload,triples))
        con.execute("INSERT INTO kitchen VALUES(1,?)", (kitchen.model_dump_json(),))
    before = db.snapshot()
    def read(change=None):
        return planner.weekly(db, lambda snap: Library(lib.catalog, snap), START, change)
    w = read()
    for action in ("pick", "lock"):
        w = read(planner.Change(action=action, slot=SLOT, revision=w["revision"],
                                key=key if action=="pick" else None))
    assert w["slots"][0]["valid"] and w["pending"][0]["stock"]
    assert db.snapshot() == before and db.kitchen() == kitchen
    assert read() == w
    db._append(Entry(key,key,key,payload,triples+"\n"), before.revision, key)
    assert "已修改" in read()["slots"][0]["errors"][0]
    w = read()
    for action, target in (("unlock", None), ("add", "R02"), ("recheck", key), ("lock", None)):
        w = read(planner.Change(action=action, slot=SLOT, revision=w["revision"], key=target))
    assert w["slots"][0]["valid"] and len(w["slots"][0]["dishes"]) == 2
    db.remove(key, db.snapshot().revision)
    missing = read()
    assert missing["slots"][0]["locked"] and not missing["slots"][0]["valid"]
    assert missing["slots"][0]["dishes"][1]["valid"] and missing["items"]
    assert missing["pending"] and all(i["source"]["key"] == "R02" for i in missing["pending"])
    assert "删除" in missing["slots"][0]["errors"][0]
    assert digest(FULL.read_bytes()) == FULL_SHA


def test_concurrent_change_rolls_back(tmp_path):
    db = UserKB(tmp_path)
    previous = db.week_context(START)
    db.save_kitchen(Kitchen(avoid=["蒜"]))
    with pytest.raises(ValueError, match="已变化"):
        db.save_week(START, "{}", previous)
    assert not db.week_context(START)[2]


def test_distinct_formulations_and_public_coverage(lib):
    p = plan(lib)
    for pos, key in zip(p.positions, ["R07", "R26"]):
        p.choose(pos, key, "手动选菜")
    w = p.render()
    assert w["coverage"] == {"reliable": 62, "total": 168}
    soy = [x for x in w["items"] if x["name"] == "生抽"]
    assert len({x["ingredient"] for x in soy}) == 2
    assert all(x["separate"] and len(x["sources"]) == 1 for x in soy)
