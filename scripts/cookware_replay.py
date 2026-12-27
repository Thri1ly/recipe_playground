"""Reproduce the ordered pair audit using a fresh private notebook, never a saved kitchen."""
import argparse
import csv
from datetime import date
from pathlib import Path
import tempfile

from corpus.collect import export
from corpus.verify_family import table, VOLUME
from v13.catalog import Catalog
from v13.library import Library
from v13.store import Kitchen, Snapshot, UserKB
from v14.planner import Change, Planner
from v14.prep.api import build, Update

DAY = "2026-12-28"
SLOT = DAY + "/午餐"


def observe(case, view, a, b, burners):
    names = dict(zip((case["ID1"], case["ID2"]), (case["先选"], case["后选"])))
    order = view["order"]
    assert not view["pending"] and not view["blocked"] and all(s["task"] for s in order)
    seen = {}
    for step in order:
        assert set(step["after"]) <= seen.keys() and step["id"] not in seen
        assert set(step.get("resource_after", [])) <= seen.keys()
        seen[step["id"]] = names[step["key"]] + "." + str(step["index"]+1)
    pan = case["同锅"]
    using = [s for s in order if pan in {n.removeprefix("带盖") for n in s["devices"]}]
    assert {s["key"] for s in using} == {a, b}
    if "shared_pans" in view:
        owners = [step["key"] for step in order if pan in step["assigned"]]
        assert owners == sorted(owners, key=(a, b).index)
    segments = [s["key"] for i, s in enumerate(using) if i == 0 or s["key"] != using[i-1]["key"]]
    # On one pan there must be no A-B-A equipment sequence or concurrent assignment.
    overlapping = []
    ids = {s["id"] for s in using}
    for w in view["opportunities"]:
        if w["host"] in ids and w["task"] in ids:
            overlapping.append(seen[w["host"]] + "→" + seen[w["task"]])
    t = view["time"]
    return dict(组=case["组"], 先选=names[a], 后选=names[b], 灶数=burners, 同锅=pan,
                窗口分=case["窗口分"], 排序=" ".join(seen.values()),
                锅序=" ".join(seen[s["id"]] for s in using), 交错=int(len(segments) > 2),
                同锅并行=" ".join(overlapping), 灶秒=t["stove_load_seconds"],
                下限秒=t["elapsed_lower_seconds"], 时间冲突=int(t["conflict"]))


def replay(store):
    planner = Planner(Library(Catalog(), Snapshot()), Kitchen(), date.fromisoformat(DAY), {})
    assert len(planner.lib.rows) == 400
    results = []
    cases = table("pan_cases.csv")
    visited = set()
    for case in cases:
        for a, b in ((case["ID1"], case["ID2"]), (case["ID2"], case["ID1"])):
            pair = case["组"], a, b
            if pair in visited:
                continue
            visited.add(pair)
            planner.picks.clear()
            state = planner.change(Change(action="batch", slot=SLOT, keys=[a, b], revision="0"*64))
            store.save_week(DAY, state, store.week_context(DAY))
            context = store.week_context(DAY)
            week = planner.render()
            slot = week["slots"][0]
            assert slot["id"] == SLOT and slot["valid"]
            args = (store, planner, context, week, state, slot)
            v = build(*args)
            answers = {q["id"]: next(x for x in q["options"] if x in {"鲜湿", "鲜或已解冻"})
                       for q in v["questions"]}
            window = int(case["窗口分"] or 0)
            cfg = {"arrival": "17:00", "serve": f"17:{window:02}"} if window else {}
            for burners in (1, 2):
                v = build(*args, update=Update(slot=SLOT, revision=v["revision"], answers=answers if burners == 1 else {},
                                               settings=dict(burners=burners, **cfg)))
                results.append(observe(case, v, a, b, burners))
        if len(results) % 200 == 0:
            print(len(results), flush=True)
    assert len(results) == 1180
    return results


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        rows = replay(UserKB(Path(tmp)))
    print(len(rows), sum(x["交错"] for x in rows), sum(x["时间冲突"] for x in rows))
    cli = argparse.ArgumentParser()
    cli.add_argument("--capture", type=Path, help="Save this version's observations separately")
    cli.add_argument("--compare", type=Path, help="Rebuild the paired table from an earlier capture")
    args = cli.parse_args()
    if args.capture:
        export(args.capture.resolve(), rows)
    else:
        assert all(not r["交错"] and not r["同锅并行"] for r in rows)
        assert all(r["时间冲突"] for r in rows if r["组"] == "计时")
        if args.compare:
            with args.compare.open(encoding="utf-8-sig") as stream:
                old = list(csv.DictReader(stream))
        else:
            old = [{k.removeprefix("旧"): v for k, v in r.items() if not k.startswith("新")}
                   for r in table("pan_results.csv")]
        pairs = []
        for a, b in zip(old, rows, strict=True):
            pair = {}
            for k, value in b.items():
                if k in ("组", "先选", "后选", "灶数", "同锅", "窗口分"):
                    assert a[k] == str(value)
                    pair[k] = a[k]
                else:
                    pair["旧" + k] = a[k]
                    pair["新" + k] = str(value)
            pairs.append(pair)
        if args.compare:
            export(VOLUME / "pan_results.csv", pairs)
        else:
            assert pairs == table("pan_results.csv")
