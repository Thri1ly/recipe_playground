"""Shared cookware regressions using real recipes and a disposable notebook."""
from collections import Counter
from datetime import date
import json

import pytest

from corpus.verify_family import table, VOLUME
from scripts.family_devices import simulate
from v13.catalog import Catalog, R
from v13.library import Library
from v13.store import Snapshot, Kitchen, UserKB
from v14.planner import Planner
from .extract import dishes, durations
from .schedule import plan_meal
from .test_prep import change, connect, read, update, START

KEYS = list(json.loads((VOLUME / "records.json").read_bytes()))
SLOT = START + "/午餐"


def key(n):
    return KEYS[n-1] if isinstance(n, int) else n


@pytest.fixture(scope="module")
def menus():
    lib = Library(Catalog(), Snapshot())
    assert len(lib.rows) == 400 and len(set(lib.graph.objects(None, R.realizesDish))) == 396
    p = Planner(lib, Kitchen(), date.fromisoformat(START), {})

    def load(*numbers):
        p.picks.clear()
        for n in numbers:
            p.choose(SLOT, key(n), "手动选菜")
        week = p.render()
        return list(dishes(p, week, week["slots"][0], "test"))
    return load


def lookup(view, n, index):
    return next(s for s in view["order"] if s["key"] == key(n) and s["index"] == index-1)


@pytest.mark.parametrize("first,second,name", [(214, 102, "平底锅"), (57, 203, "煮锅"), ("R42", 102, "平底锅")])
def test_continuous_claim_in_both_directions(menus, first, second, name):
    for a, b in ((first, second), (second, first)):
        for burners in (1, 2):
            v = simulate(menus(a, b), burners)
            assert all(s["task"] for s in v["order"])
            uses = [s for s in v["order"] if name in s["assigned"]]
            assert {s["key"] for s in uses} == {key(a), key(b)}
            last = max(s["seq"] for s in uses if s["key"] == key(a))
            begin = min(s["seq"] for s in uses if s["key"] == key(b))
            assert last < begin
            assert v["order"][last-1]["id"] in v["order"][begin-1]["release_after"]
            if a == "R42":
                assert lookup(v, a, 6)["seq"] == last
            if first == 214 and a == first:
                assert lookup(v, 102, 1)["seq"] < lookup(v, 214, 3)["seq"]  # free cutting
            assert "burner" not in lookup(v, second, 1 if second == 203 else 2)


def test_same_vessel_window_and_independent_heat(menus):
    for a, b in ((203, 230), (230, 203)):
        for burners in (1, 2):
            for window, conflict in ((20, True), (34, True), (35, False)):
                v = plan_meal(menus(a, b), {}, burners, window)
                t = v["time"]
                assert t["elapsed_lower_seconds"] == t["stove_load_seconds"] == 2100
                assert t["physical_load_seconds"] == {"煮锅": 2100}
                assert t["device_load_seconds"] == {"煮锅": 1200, "带盖煮锅": 900}
                assert t["conflict"] is conflict and not v["opportunities"]
    for burners in (1, 2):
        v = plan_meal(menus(135, 230), {}, burners, 45)
        assert v["time"]["elapsed_lower_seconds"] == (3300 if burners == 1 else 2400)
        assert bool(v["opportunities"]) == (burners == 2)
    # The 8 min steam and 10 min boil in the same card do not
    # consume 18 min on each vessel. Keep true per-device bounds.
    for combo in ((10, 230), (230, 10)):
        for burners in (1, 2):
            t = simulate(menus(*combo), burners)["time"]
            assert t["physical_load_seconds"]["煮锅"] == 1500
            assert t["physical_load_seconds"]["蒸锅"] == 480
            assert t["elapsed_lower_seconds"] == (1980 if burners == 1 else 1500)
    v = plan_meal(menus(135, "R12"), {}, 1, 45)
    assert v["time"]["stove_load_seconds"] == 3300 and v["time"]["conflict"]
    for pair in ((68, 105), (83, 227)):
        v = simulate(menus(*pair), 2)
        assert not v["opportunities"] and not v["time"]["stove_load_seconds"]


def test_residual_heat_and_intervals(menus):
    for n, pan, stove, held in [("R20", "煮锅", 600, 900), ("R42", "平底锅", 360, 660),
                                (66, "煮锅", 2100, 2700), ("R30", "锅", 600, 900)]:
        view = simulate(menus(n), 1)
        assert view["time"]["device_load_seconds"][pan] == held
        assert view["time"]["stove_load_seconds"] == stove
        assert view["time"]["elapsed_lower_seconds"] == held
    for n, stove, pot in [(66, 3000, 3600), ("R20", 1500, 1800)]:
        for burners in (1, 2):
            t = simulate(menus(n, 230), burners)["time"]
            assert t["stove_load_seconds"] == stove
            assert t["physical_load_seconds"] == {"煮锅": pot}
            assert t["elapsed_lower_seconds"] == pot
    assert next(durations("关火，静置5分钟"))["off_heat"]
    assert not next(durations("关火，重新加热5分钟"))["off_heat"]
    assert not next(durations("关火，复火拌炒1分钟"))["off_heat"]
    assert lookup(simulate(menus(220), 1), 220, 5)["burner"] == 1
    assert next(durations("每10分钟搅动"))["kind"] == "间隔"
    assert next(durations("每面烙1分钟"))["kind"] != "间隔"
    assert next(durations("如果没熟，再加热1分钟"))["conditional"]
    t = simulate(menus("R18"), 1)["time"]
    assert t["hands_lower_seconds"] >= 300 and t["stove_load_seconds"] == 2100


def test_all_27_step_findings(menus):
    cases = table("pan_steps.csv")
    assert len({r["位置"] for r in cases}) == len(cases) == 27
    for row in cases:
        k = row["ID"]
        idx = int(row["位置"].rsplit(".", 1)[1])
        for burners in (1, 2):
            view = simulate(menus(k), burners)
            s = lookup(view, k, idx)
            assert s["line"] == int(row["证据行"])
            assert "、".join(s["devices"]) == row["新排程器具"]
            assert str(s.get("burner", "")) == row["新单灶" if burners == 1 else "新双灶"]
            assert view["time"]["stove_load_seconds"] == float(row["新全菜灶秒"])
            assert view["phases"][s["phase"]] == row["新阶段"]
            if k == "R44":
                assert view["pending"] == [k] and view["holds"] and all(not n["task"] for n in view["order"])
            else:
                assert s["task"]
    assert lookup(simulate(menus(95), 2), 95, 3)["devices"] == ["通用灶", "汤锅"]
    assert lookup(simulate(menus("R51"), 1), "R51", 4)["devices"] == ["微波炉"]
    assert simulate(menus("R51"), 1)["time"]["device_load_seconds"] == {"微波炉": 240}
    for n, sec in [("R12", 900), ("R49", 300), ("C414dff648871", 30),
                   ("Cc57bcc7e9419", 1860), ("Cf8c41af7879a", 1080)]:
        assert simulate(menus(n), 2)["time"]["stove_load_seconds"] == sec
    for n, i in [("R11", 1), ("R29", 12)]:
        step = lookup(simulate(menus(n), 1), n, i)
        assert not step["devices"] and "burner" not in step


def test_http_second_pan_checks_and_reselection(tmp_path):
    with connect(tmp_path) as client:
        db = UserKB(tmp_path)
        # A lid or repeated names in the kitchen are not proof of two usable vessels.
        db.save_kitchen(Kitchen(equipment=["煮锅", "带盖煮锅"]))
        change(client, "batch", slot=SLOT, keys=[key(203), key(230)])
        initial = read(client, SLOT)
        assert all(s["task"] is None for s in initial["order"] if s["key"] in initial["pending"])
        answers = {q["id"]: next(x for x in q["options"] if x in {"鲜湿", "鲜或已解冻"})
                   for q in initial["questions"]}
        cfg = dict(arrival="17:00", serve="17:20", burners=2)
        view = update(client, initial, settings=cfg, answers=answers)
        assert view["time"]["conflict"] and view["shared_pans"] == ["煮锅"]
        cold = lookup(view, 203, 1)["task"]
        other = lookup(view, 230, 2)["task"]
        view = update(client, view, checks={cold: True})
        update(client, view, 422, checks={other: True})
        update(client, view, 422, settings=dict(cfg, extra_pans=["锅"]))
        update(client, view, 422, settings=dict(cfg, extra_pans=["煮锅", "煮锅"]))
        for count in (1, 2):
            view = update(client, view, settings=dict(cfg, burners=count, extra_pans=["煮锅"]))
            assert view["time"]["conflict"] == (count == 1)
            assert view["time"]["elapsed_lower_seconds"] == (2100 if count == 1 else 1200)
            assert view["time"]["physical_load_seconds"] == {"煮锅 1": 1200, "煮锅 2": 900}
            assert lookup(view, 230, 2)["burner"] == count and lookup(view, 203, 1)["done"]
        assert read(client, SLOT)["settings"]["extra_pans"] == ["煮锅"]
        view = update(client, view, checks={other: True})
        assert lookup(view, 230, 2)["assigned"] == {"煮锅": "煮锅 2"}
        assert not view["pan_conflicts"] and not view["opportunities"]
        view = update(client, view, settings=cfg)
        assert view["pan_conflicts"] == ["煮锅"]
        update(client, view, 422, checks={lookup(view, 230, 3)["task"]: True})
        view = update(client, view, checks={other: False})
        assert not view["pan_conflicts"] and lookup(view, 203, 1)["done"]
        view = update(client, view, settings=dict(cfg, extra_pans=["煮锅"]))
        db.save_kitchen(Kitchen(equipment=["煮锅"]))
        update(client, view, 422, checks={other: True})
        view = read(client, SLOT)
        assert view["time"]["conflict"] and not view["settings"]["extra_pans"]
        assert lookup(view, 203, 1)["done"]
        view = update(client, view, settings=dict(cfg, extra_pans=["煮锅"]))
        change(client, "remove", slot=SLOT, key=key(230))
        change(client, "add", slot=SLOT, key=key(230))
        fresh = read(client, SLOT)
        assert not fresh["settings"]["extra_pans"] and fresh["time"]["conflict"]
        assert lookup(fresh, 203, 1)["done"] and lookup(fresh, 230, 2)["task"] != other
        fresh = update(client, fresh, checks={lookup(fresh, 203, 2)["task"]: True})
        after = update(client, fresh, checks={lookup(fresh, 230, 2)["task"]: True})
        assert lookup(after, 230, 2)["done"] and lookup(after, 203, 1)["done"]


def test_replay_coverage():
    cases, rows = table("pan_cases.csv"), table("pan_results.csv")
    assert Counter(r["组"] for r in cases) == {"冷锅": 234, "计时": 62}
    assert Counter(r["组"] for r in rows) == {"冷锅": 932, "计时": 248}
    actual = {(r["组"], r["先选"], r["后选"], r["灶数"]) for r in rows}
    assert len(actual) == len(rows) == 1180
    assert actual == {(r["组"], r[i], r[j], b) for r in cases for b in ("1", "2")
                      for i, j in (("先选", "后选"), ("后选", "先选"))}
    assert sum(int(r["旧交错"]) for r in rows if r["组"] == "冷锅") == 468
    for r in rows:
        assert r["新交错"] == "0" and not r["新同锅并行"]
        if r["组"] == "计时":
            assert r["旧时间冲突"] == ("1" if r["灶数"] == "1" else "0")
            assert float(r["新下限秒"]) > 60 * int(r["窗口分"]) and r["新时间冲突"] == "1"
