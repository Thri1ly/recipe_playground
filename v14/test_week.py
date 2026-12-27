"""Integration through the shared application, with private temporary SQLite files."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from fractions import Fraction
import json
import sqlite3
from threading import Barrier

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
from .shopping import meal_list, number, purchase

START = "2026-12-28"
SLOT = START + "/午餐"
URL = "/api/weeks/" + START
SINGLE = {"午餐": "single", "晚餐": "single"}


@pytest.fixture(scope="module")
def lib():
    return Library(Catalog(), Snapshot())


def plan(lib, profile=None, **settings):
    return Planner(lib, profile or Kitchen(), date.fromisoformat(START), {}, Settings(**settings))


def test_determinism_and_family(lib):
    def run():
        p = plan(lib, Kitchen(ingredients=["西红柿", "鸡蛋"]), modes=SINGLE)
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
    x = post(c, w, "generate", settings={"modes": SINGLE})
    assert all(len(s["dishes"]) == 1 for s in x["slots"])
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
    initial = post(c, c.get(URL).json(), "apply", settings={"modes": SINGLE})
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
    saved = json.dumps(dict(picks={SLOT: old}, roll=2, settings=Settings().model_dump(exclude={"modes"})))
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
    shop = planner.shopping(db, lambda snap: Library(lib.catalog, snap), START, SLOT, w["revision"])
    assert shop["pending"][0]["source"]["key"] == key and not shop["items"]
    assert db.snapshot() == before and db.kitchen() == kitchen
    assert read() == w
    db._append(Entry(key,key,key,payload,triples+"\n"), before.revision, key)
    with pytest.raises(ValueError, match="已变化"):
        planner.shopping(db, lambda snap: Library(lib.catalog, snap), START, SLOT, w["revision"],
                         [shop["pending"][0]["id"]])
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
    current = meal_list(missing, SLOT, missing["revision"])
    assert all(x["source"]["key"] == "R02" for x in current["pending"])
    assert "删除" in missing["slots"][0]["errors"][0]
    assert digest(FULL.read_bytes()) == FULL_SHA


def test_concurrent_change_rolls_back(tmp_path):
    db = UserKB(tmp_path)
    previous = db.week_context(START)
    db.save_kitchen(Kitchen(avoid=["蒜"]))
    with pytest.raises(ValueError, match="已变化"):
        db.save_week(START, "{}", previous)
    assert not db.week_context(START)[2]


def test_distinct_formulations_and_public_coverage(edition, edition_library):
    lib = edition_library
    p = plan(lib)
    for pos, key in zip(p.positions, ["R07", "R26"]):
        p.choose(pos, key, "手动选菜")
    w = p.render()
    assert w["coverage"] == {"reliable": 62 if edition.legacy else 274, "total": edition.total}
    soy = [x for x in w["items"] if x["name"] == "生抽"]
    assert len({x["ingredient"] for x in soy}) == 2
    assert all(x["separate"] and len(x["sources"]) == 1 for x in soy)
    first = meal_list(w, SLOT, "test")
    assert "同名配方" in next(x["warning"] for x in first["items"] if x["name"] == "生抽")


def generate(p):
    p.change(planner.Change(action="generate", revision="x" * 64))
    return p.render()


def check_balanced(w):
    adjacent = set()
    for slot in w["slots"]:
        dishes = slot["dishes"]
        families = {d["family"] for d in dishes}
        assert slot["complete"] and slot["valid"] and not slot["missing"]
        assert len(dishes) == len(families) == 4 and not families & adjacent
        adjacent = families
        facts = [w["options"][d["key"]]["features"] for d in dishes]
        assert sum(f["side"] for f in facts) == 3
        soup, = [f for f in facts if f["soup"]]
        assert soup["form"] == "汤羹" and soup["liquids"] and soup["heat_lines"]
        assert any(f["protein"] for f in facts) and any(f["vegetable"] for f in facts)
        assert all(d["reason"] for d in dishes)
        assert all(f["mains"] and all(m["ingredient"] and m["line"] for m in f["mains"]) for f in facts)


def test_balanced_default_and_breakfast(edition, edition_library):
    lib = edition_library
    w = generate(plan(lib))
    assert generate(plan(lib)) == w
    check_balanced(w)
    all_dishes = [d for slot in w["slots"] for d in slot["dishes"]]
    assert len(w["slots"]) == 14 and len(all_dishes) == 56
    assert len({d["family"] for d in all_dishes}) == 56
    assert w["soup_pool"]["total"] == (18 if edition.legacy else 29) and not w["repeated_soups"]
    assert len(w["options"]) == edition.total and any(d["key"].startswith("C") for d in all_dishes)
    assert w["options"]["R26"]["features"]["protein"]
    for slot in w["slots"]:
        facts = [w["options"][d["key"]]["features"] for d in slot["dishes"]]
        mains = [name for f in facts for name in {m["rotation"] for m in f["mains"]}]
        assert len(mains) == len(set(mains))
        assert sum(bool(set(f["flags"]) & {"盐或加工肉提示", "油炸提示"}) for f in facts) <= 1
    assert "大豆制品" in w["options"]["Ce1403c7d4ce7"]["features"]["groups"]
    for key in ("R13", "R14", "R18", "R19", "R24", "R30", "R45", "R51"):
        assert not w["options"][key]["features"]["soup"]
    # Only the new edition has pineapple and avocado mains in this week's selection.
    fruits = set() if edition.legacy else {"菠萝", "牛油果"}
    assert fruits == {m["name"] for d in all_dishes for m in w["options"][d["key"]]["features"]["mains"]
                      if m["group"] == "水果"}
    for part in [w, *w["days"].values(), *w["slots"]]:
        structure = part["structure"]
        assert "主食" in structure["missing"]
        assert ("水果" in structure["missing"]) == fruits.isdisjoint(structure["mains"])
    assert sum("水果" not in s["structure"]["missing"] for s in w["slots"]) == (0 if edition.legacy else 2)
    assert w["nutrition"]["known_dishes"] == sum(bool(d["nutrition"]["subtotal"]) for d in all_dishes)
    assert w["nutrition"]["covered"] == sum(x["covered"] for x in w["days"].values())
    assert 0 < w["nutrition"]["coverage"] < 1
    three = generate(plan(lib, meals=["晚餐", "早餐", "午餐"]))
    check_balanced(three)
    assert len(three["slots"]) == 21
    assert len(three["repeated_soups"]) == (3 if edition.legacy else 0)
    assert len({d["family"] for s in three["slots"] for d in s["dishes"] if d["role"] == "汤"}) == (
        18 if edition.legacy else 21)
    for locations in three["repeated_soups"].values():
        dates = [date.fromisoformat(p.split("/")[0]) for p in locations]
        assert all((b-a).days >= 2 for a, b in zip(dates, dates[1:]))


def test_scarce_soup_and_restrictions(edition, edition_library):
    lib = edition_library
    p = plan(lib)
    for key, option in p.options.items():
        if option["features"]["soup"] and key != "R16":
            option["weekday"] = option["weekend"] = ["缺少厨具"]
    w = generate(p)
    assert w["soup_pool"]["weekday"] == 1
    assert list(w["repeated_soups"].values()) == [[w["slots"][i]["id"] for i in (0, 4, 8, 12)]]
    assert "复用" in "".join(w["slots"][4]["notes"])
    assert "间隔" in "".join(w["slots"][1]["notes"])
    assert len(w["slots"][1]["dishes"]) == 3 and w["slots"][1]["missing"] == ["汤"]
    assert w["slots"][1]["open_roles"] == []
    blocked = generate(plan(lib, tools_ready=True))
    assert not any(s["dishes"] for s in blocked["slots"])
    assert blocked["nutrition"]["subtotal"] is None and blocked["nutrition"]["coverage"] is None
    assert "无合规" in blocked["slots"][0]["notes"][0]
    timed = generate(plan(lib, minutes=10))
    assert timed["soup_pool"]["weekday"] == (0 if edition.legacy else 1)
    assert timed["slots"][0]["dishes"]
    for i, slot in enumerate(timed["slots"][:10]):
        expected = [] if edition.legacy or i not in (0, 4, 8) else ["菠菜胡萝卜蛋花汤"]
        assert [d["title"] for d in slot["dishes"] if d["role"] == "汤"] == expected
        assert ("汤" in slot["missing"]) == (not expected)
        assert all(0 < lib.rows[d["key"]]["minutes"] <= 10 for d in slot["dishes"])
    allergy = generate(plan(lib, Kitchen(allergens=["花生"], absent={"酱油": ["花生"], "料酒": ["花生"]})))
    assert allergy["options"]["R09"]["personal"] == "未知"
    assert all(allergy["options"][d["key"]]["personal"] == "通过"
               for s in allergy["slots"] for d in s["dishes"])


def test_fill_locked_replace_and_restart(api):
    c, db = api
    w = c.get(URL).json()
    post(c, w, "batch", slot=SLOT, keys=["R30", "R31"], expected=422)
    assert c.get(URL).json() == w
    w = post(c, w, "pick", slot=SLOT, key="R30")
    w = post(c, w, "lock", slot=SLOT)
    w = post(c, w, "generate")
    check_balanced(w)
    first = w["slots"][0]
    assert first["locked"] and first["dishes"][0]["key"] == "R30"
    assert all(d["key"] not in ("R30", "R31", "R32") for d in w["slots"][1]["dishes"])
    w = post(c, w, "generate")
    assert first == w["slots"][0]
    w = post(c, w, "unlock", slot=SLOT)
    for role in ("汤", "蔬菜", "互补"):
        target, = [d for d in w["slots"][0]["dishes"] if d["role"] == role]
        w = post(c, w, "swap", slot=SLOT, key=target["key"])
        assert any(d["role"] == role and d["family"] != target["family"] for d in w["slots"][0]["dishes"])
        check_balanced(w)
    with TestClient(create_app(db.file.parent, 18816), base_url="http://127.0.0.1:18816") as other:
        assert other.get(URL).json() == w
    db.save_kitchen(Kitchen(avoid=["尚未识别的原料"]))
    invalid = c.get(URL).json()
    assert not invalid["items"] and not invalid["pending"] and not invalid["structure"]["groups"]
    assert invalid["nutrition"]["valid_dishes"] == 0 and invalid["nutrition"]["subtotal"] is None


def test_meal_modes_and_manual_fill(lib):
    p = plan(lib, modes={"晚餐": "single"})
    p.choose(SLOT, "R02", "手动选菜")
    assert set(p.render()["slots"][0]["open_roles"]) == {"蛋白", "汤", "互补"}
    p.change(planner.Change(action="fill", slot=SLOT, revision="x"*64))
    assert p.picks[SLOT]["dishes"][0]["key"] == "R02" and len(p.picks[SLOT]["dishes"]) == 4
    w = generate(p)
    assert w["slots"][0]["dishes"][0]["key"] == "R02"
    assert all(len(s["dishes"]) == (1 if s["meal"] == "晚餐" else 4) for s in w["slots"])
    p = plan(lib)
    p.change(planner.Change(action="swap", slot=SLOT, revision="x"*64))
    assert len(p.picks[SLOT]["dishes"]) == 4 and len(p.picks) == 1


def test_shared_scale_and_export_sources(lib):
    p = plan(lib, people=12)
    for key in ("R02", "R06", "R03", "C28a9b2f06a8d"):
        p.choose(SLOT, key, "手动选菜")
    w = p.render()
    dishes = {d["key"]: d for d in w["slots"][0]["dishes"]}
    assert dishes["R02"]["scale_factor"] == "2" and dishes["C28a9b2f06a8d"]["scale_factor"] == "6"
    assert dishes["R03"]["scale_factor"] == "1" and "待核" in dishes["R03"]["scale_basis"]
    refs = [s for item in w["items"] for s in item["sources"]] + [i["source"] for i in w["pending"]]
    assert len(refs) == w["nutrition"]["total"]
    for src in refs:
        dish = dishes[src["key"]]
        for name in ("scale_factor", "scale_basis"):
            assert dish[name] == src[name] == dish["nutrition"][name]
        assert src["scale_basis"] in src["basis"] and src["line"]
    for key in ("R02", "R06"):
        d = dishes[key]
        for metric, pair in lib.rows[key]["nutrition"]["subtotal"].items():
            assert [Fraction(x) for x in d["nutrition"]["subtotal"][metric]] == [
                Fraction(x) * Fraction(d["scale_factor"]) for x in pair]
        assert all(s["line"] for s in d["nutrition"]["sources"])
    assert {k for k,d in dishes.items() if d["nutrition"]["subtotal"]} == {"R02","R06","C28a9b2f06a8d"}
    assert w["nutrition"]["known_dishes"] == 3
    assert next(x for x in w["items"] if x["name"] == "牛肉")["amount"] == "900"


def test_private_meal_evidence(lib):
    entries = []
    for idx, (title, items, step) in enumerate([
        ("家常豆腐汤", "豆腐 300g，水 500ml，盐 2g", "豆腐加水煮开，加盐。"),
        ("豆腐甜羹", "豆腐 300g，水 500ml，糖 50g，盐 1g", "加水煮开。"),
        ("葱花汤", "葱花 2g，水 500ml，盐 2g", "加水煮开。"),
        ("豆腐清汤", "豆腐 300g，水 500ml，盐 2g", "混合。"),
        ("家常小炒", "青菜 300g，鸡肉 2g，葱花 1g", "炒熟。"),
    ]):
        draft = offline(f"{title}\n食材：{items}\n步骤：\n1. {step}")
        key = "U" + str(idx)*20
        b = Builder(lib.catalog, key, Graph())
        b.build(draft)
        entries.append(Entry(key, key, key, draft.model_dump_json(), b.graph.serialize(format="nt")))
    private = Library(lib.catalog, Snapshot(tuple(entries)))
    p = plan(private)
    facts = [p.options[e.key]["features"] for e in entries]
    assert [f["soup"] for f in facts] == [True, False, False, False, False]
    assert facts[-1]["vegetable"] and not facts[-1]["protein"]
    for key, opt in p.options.items():
        if not opt["private"] and opt["features"]["soup"]:
            opt["weekday"] = opt["weekend"] = ["缺少厨具"]
    w = generate(p)
    assert entries[0].key in [d["key"] for d in w["slots"][0]["dishes"]]
    assert plan(private, Kitchen(allergens=["大豆"])).options[entries[0].key]["weekday"]


def test_role_boundaries(lib):
    from .balance import grams
    p = plan(lib)
    by_title = {x["title"]: x["features"] for x in p.options.values()}
    fish = by_title["豆豉鲮鱼油麦菜"]
    assert fish["protein"] and not fish["vegetable"] and "鲮鱼罐头" in fish["animal"]
    assert "水产" in fish["groups"]
    assert plan(lib, Kitchen(allergens=["鱼"])).options["C6f41690d80c8"]["public"] == "冲突"
    assert "蛋类" in by_title["蛏抱蛋"]["groups"]
    assert by_title["蒜苔炒肉末"]["animal"] == ["五花肉"] and by_title["蒜苔炒肉末"]["vegetable"]
    assert "菌藻" not in by_title["鱼香肉丝"]["groups"]
    assert "菌藻" in by_title["凉拌木耳"]["groups"]
    assert "菌藻" in by_title["西湖牛肉羹"]["groups"]
    assert grams("半磅") == pytest.approx(226.796185)
    assert grams("4 盎司") == pytest.approx(113.3980925)
    assert grams("约200g") == 200 and grams("20ml") is None and grams("1 fl oz") is None


def test_extended_nutrition_and_separation(edition, edition_library):
    lib = edition_library
    from .estimate import contribution
    def row(name, amount):
        return contribution(dict(name=name, amount=amount, optional=False))
    assert float(row("食用油", "15 ml")["massG"][0]) == 13.6
    assert float(row("生抽", "15 ml")["massG"][0]) == 16
    assert float(row("荸荠", "1.5 杯")["massG"][0]) == 186
    assert row("鸡蛋", "2 个")["massG"] == ["76", "126"]
    assert "missing" in row("鸡肉", "100 ml") and "missing" in row("姜", "少许")
    assert "约数" in row("西兰花", "约200g")["via"]
    from collections import Counter
    statuses = [r["nutrition"] for r in lib.rows.values() if r["supplement"]]
    assert len(statuses) == sum(map(bool, statuses)) == (114 if edition.legacy else 346)
    assert Counter(n["status"] for n in statuses) == {
        "partial": 110 if edition.legacy else 328, "none": 1 if edition.legacy else 15, "complete": 3}
    p = plan(lib, people=8)
    p.choose(SLOT, "C28a9b2f06a8d", "手动选菜")
    p.choose(SLOT, "C6f41690d80c8", "手动选菜")
    w = p.render()
    soup, fish = w["slots"][0]["dishes"]
    assert fish["batch_nutrition"]["covered"] and fish["nutrition"]["subtotal"] is None
    assert soup["scale_factor"] == "4"
    # USDA 174030, 170457, 171287, 173468 and 170933, per 100 g.
    from .estimate import FOODS
    weights = [("牛肉",150), ("西红柿",91), ("鸡蛋",38), ("盐",2), ("胡椒粉",0.5)]
    kcal = sum(float(FOODS[k]["kcal"])*v/100 for k,v in weights)
    assert float(soup["batch_nutrition"]["subtotal"]["kcal"][0]) == pytest.approx(kcal)
    for level in [w, w["days"][START], w["slots"][0]]:
        n = level["nutrition"]
        assert n["subtotal"]["kcal"][0] == round(kcal*4, 2)
        assert sum(n["missing"].values()) + n["covered"] == n["total"]
        assert n["known_dishes"] == 1 and n["covered"] == 5


def test_clear_meal_contract(api):
    c, _ = api
    w = post(c, c.get(URL).json(), "fill", slot=SLOT)
    post(c, w, "clear_meal", slot=SLOT, expected=422)
    w = post(c, w, "lock", slot=SLOT)
    post(c, w, "clear_meal", slot=SLOT, confirm_drop=True, expected=422)
    assert c.get(URL).json() == w
    w = post(c, w, "unlock", slot=SLOT)
    w = post(c, w, "clear_meal", slot=SLOT, confirm_drop=True)
    assert not w["slots"][0]["dishes"] and not w["pending"] and not w["items"]
    assert w["nutrition"]["subtotal"] is None


SHOP = URL + "/shopping"


def shopping(c, w, slot=SLOT):
    response = c.get(SHOP, params=dict(slot=slot, revision=w["revision"]))
    return response.raise_for_status().json()


def test_meal_purchase_projection(api):
    c, db = api
    w = c.get(URL).json()
    assert shopping(c, w) == {"items": [], "pending": []} and not db.file.exists()
    w = post(c, w, "apply", settings={"modes": SINGLE})
    w = post(c, w, "batch", slot=SLOT, keys=["R02", "R06", "R03"])
    other = START + "/晚餐"
    w = post(c, w, "pick", slot=other, key="R02")
    w = post(c, w, "lock", slot=SLOT)
    lunch, dinner = shopping(c, w), shopping(c, w, other)
    salt = next(i for i in lunch["items"] if i["name"] == "盐")
    assert salt["amount"] == "9" and {s["key"] for s in salt["sources"]} == {"R02","R06"}
    assert Fraction(next(i["amount"] for i in w["items"] if i["name"] == "盐")) > 9
    assert all(s["meal"] == "午餐" for i in lunch["items"] for s in i["sources"])
    assert all(x["source"]["meal"] == "午餐" for x in lunch["pending"])
    assert any("份数不确定" in x["reason"] for x in lunch["pending"])
    assert sum(len(i["sources"]) for i in lunch["items"]) + len(lunch["pending"]) == w["slots"][0]["nutrition"]["total"]
    value = next(i for i in lunch["pending"] if i["name"] not in ("水", "盐"))
    args = dict(slot=SLOT, revision=w["revision"], ids=[salt["id"], value["id"]])
    other_id = next(i["id"] for i in dinner["items"] if i["name"] == "盐")
    for override in [dict(ids=[]), dict(ids=[salt["id"], other_id]), dict(ids=["x"*64]),
                     dict(slot=other), dict(ids=[salt["id"]]*2), dict(ingredients=["牛肉"])]:
        assert c.post(SHOP, json={**args, **override}).status_code == 422
    assert db.kitchen() == Kitchen()
    assert c.post(SHOP, json=args).raise_for_status().json()["added"] == ["盐", value["name"]]
    assert c.post(SHOP, json=args).status_code == 422
    assert c.post("/api/kitchen", headers={"X-Kitchen-Revision": w["kitchen_revision"]},
                  json={"ingredients":["旧页面"]}).status_code == 422
    new = c.get(URL).json()
    assert new["nutrition"] == w["nutrition"] and new["slots"] == w["slots"]
    assert new["kitchen"]["ingredients"] == ["盐", value["name"]]
    assert all(i["stock"] for i in new["items"] if i["name"] == "盐")


def test_separate_dimensions_and_ambiguity():
    src = dict(date=START, meal="午餐", amount="1/3")
    group = dict(name="香油", ingredient="a", separate=False, sources=[src])
    w = dict(items=[dict(group, unit=u) for u in ("g","ml")], pending=[])
    g, ml = meal_list(w, SLOT, "test")["items"]
    assert g["amount"] == ml["amount"] == "1/3" and g["id"] != ml["id"]
    assert "名称有歧义" in g["warning"]


def test_incremental_disabled_and_recheck(api):
    c, db = api
    profile = Kitchen(enabled=False, ingredients=["清水", "食盐", "麻油"], equipment=["炒锅"],
                      contains={"酱油":["大豆"]}, absent={"酱油":["花生"]})
    db.save_kitchen(profile)
    w = post(c, c.get(URL).json(), "batch", slot=SLOT, keys=["R02","R06"])
    def save(week):
        rows = shopping(c, week)
        salt = next(i for i in rows["items"] if i["name"]=="盐")
        assert salt["recorded"] == "食盐" and not salt["stock"]
        water = next(i for i in rows["items"] if i["name"]=="水")
        food = next(i for i in rows["pending"] if i["name"] not in ("水","盐"))
        args = dict(slot=SLOT, revision=week["revision"], ids=[i["id"] for i in [salt, water, food]])
        return args, food["name"]
    old, name = save(w)
    db.save_kitchen(Kitchen(allergens=["花生"], avoid=["蒜"]))
    assert c.post(SHOP, json=old).status_code == 422
    assert db.kitchen().allergens == ["花生"] and db.kitchen().avoid == ["蒜"]
    db.save_kitchen(profile)
    assert c.post(SHOP, json=old).status_code == 422
    args, _ = save(c.get(URL).json())
    assert c.post(SHOP, json=args).raise_for_status().json() == {"added":[name], "skipped":2}
    again, _ = save(c.get(URL).json())
    assert c.post(SHOP, json=again).raise_for_status().json() == {"added":[], "skipped":3}
    profile.ingredients.append(name)
    assert db.kitchen() == profile and c.get(URL).json()["revision"] == again["revision"]


def test_two_open_lists_and_stale_plan(api, monkeypatch):
    c, db = api
    w = post(c, c.get(URL).json(), "pick", slot=SLOT, key="R02")
    old = shopping(c, w)["items"][0]["id"]
    w = post(c, w, "remove", slot=SLOT, key="R02")
    w = post(c, w, "pick", slot=SLOT, key="R02")
    assert c.post(SHOP, json=dict(revision=w["revision"], slot=SLOT, ids=[old])).status_code == 422
    rows = shopping(c, w)["items"][:2]
    barrier = Barrier(2, timeout=20)
    original = UserKB.add_ingredients
    def together(self, *args):
        barrier.wait()
        return original(self, *args)
    monkeypatch.setattr(UserKB, "add_ingredients", together)
    def add(row):
        return c.post(SHOP, json=dict(revision=w["revision"], slot=SLOT, ids=[row["id"]]))
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(add, rows))
    assert sorted(r.status_code for r in results) == [200, 422]
    assert db.kitchen().ingredients == next(r.json()["added"] for r in results if r.is_success)


def test_partial_risk_and_recommendations(api):
    c, db = api
    w = post(c, c.get(URL).json(), "batch", slot=SLOT, keys=["R04", "R24"])
    db.save_kitchen(Kitchen(avoid=["虾"], allergens=["花生"], ingredients=["番茄"],
                            equipment=["碗"], absent={"酱油":["花生"]}))
    before = db.kitchen()
    w = c.get(URL).json()
    assert [d["valid"] for d in w["slots"][0]["dishes"]] == [True, False]
    meal = shopping(c, w)
    assert {i["source"]["key"] for i in meal["pending"]} == {"R04"}
    assert {s["key"] for i in meal["items"] for s in i["sources"]} == {"R04"}
    def matches():
        return {r["key"] for r in c.post("/api/recommend", json={"in_stock": True}).json()["results"]}
    assert "R04" not in matches()
    ids = [i["id"] for i in meal["items"] + meal["pending"]]
    response = c.post(SHOP, json=dict(revision=w["revision"], slot=SLOT, ids=ids))
    result = response.raise_for_status().json()
    assert result["skipped"] == 1 and len(result["added"]) == 1
    before.ingredients.extend(result["added"])
    assert db.kitchen() == before and "R04" in matches()
    before.enabled = False
    db.save_kitchen(before)
    assert "R04" not in matches()
