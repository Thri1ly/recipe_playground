"""Replay each public recipe through the actual planner with an empty kitchen."""
from collections import Counter
from datetime import date
import json

from corpus.collect import export
from corpus.verify_family import VOLUME
from v13.catalog import Catalog, R, label
from v13.library import Library
from v13.store import Kitchen, Snapshot
from v14.planner import Planner, Settings
from v14.prep.extract import dishes
from v14.prep.schedule import plan_meal


def simulate(meal, burners):
    first = plan_meal(meal, {}, burners, None)
    assert all(not s["task"] for s in first["order"] if s["key"] in first["pending"] + first["blocked"])
    answers = {q["id"]: x for q in first["questions"] for x in q["options"] if x in {"鲜湿", "鲜或已解冻"}}
    view = plan_meal(meal, answers, burners, None)
    seen = set()
    for step in view["order"]:
        assert set(step["after"]) <= seen and step["id"] not in seen
        assert step.get("burner", 0) <= burners
        if not step["alternative"]:
            assert bool(step.get("burner")) == ("通用灶" in step["devices"])
        if step["key"] in view["blocked"] + view["pending"]:
            assert not step["task"]
        seen.add(step["id"])
    return view


def replay(lib):
    planner = Planner(lib, Kitchen(), date(2026, 12, 28), {}, Settings(modes={"午餐": "single"}))
    pos = "2026-12-28/午餐"
    records = json.loads((VOLUME / "records.json").read_bytes())
    stats = Counter()
    rows = []
    for key in sorted(lib.rows):
        planner.picks.clear()
        planner.choose(pos, key, "手动选菜")
        week = planner.render()
        dish, = dishes(planner, week, week["slots"][0], "test")
        one, two = [simulate([dish], n) for n in (1, 2)]
        if key in records:
            assert not one["pending"] and not one["blocked"] and not one["holds"]
            assert all(s["task"] for s in one["order"] + two["order"])
            assert len(one["order"]) == len(dish["steps"])
        assert one["time"]["device_load_seconds"] == two["time"]["device_load_seconds"]
        stats.update(recipes=1, steps=len(one["order"]), blocked=len(one["blocked"]), pending=len(one["pending"]),
                     single=len(one["opportunities"]), double=len(two["opportunities"]))
        nodes = lib.steps(R[key])
        load = one["time"]["device_load_seconds"]
        for s, t in zip(one["order"], two["order"], strict=True):
            assert s["id"] == t["id"] and s["devices"] == t["devices"]
            node = nodes[s["index"]]
            assert s["id"] == str(node)
            methods = sorted(label(lib.graph, x) for x in lib.graph.objects(node, R.usesMethod))
            rows.append(dict(编号=key, 步=s["index"]+1, 证据行=s["line"], 方法="、".join(methods),
                             详情器具="或".join("、".join(p["names"]) for p in dish["plans"]),
                             排程器具="、".join(s["devices"]), 阶段=one["phases"][s["phase"]],
                             单灶=s.get("burner", ""), 双灶=t.get("burner", ""),
                             前置提醒=int(any(w["step"] == s["id"] for w in one["waits"])),
                             状态="阻断" if one["blocked"] else "待核" if one["pending"] else
                             "替代" if s["alternative"] else "可排",
                             全菜灶秒=one["time"]["stove_load_seconds"],
                             全菜设备秒="、".join(f"{k} {v:g}" for k, v in sorted(load.items()))))
    assert stats["recipes"] == 400 and stats["steps"] == 1451
    print(dict(stats))
    return rows


if __name__ == "__main__":
    export(VOLUME / "schedule.csv", replay(Library(Catalog(), Snapshot())))
