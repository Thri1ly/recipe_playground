"""Replay all family recipes through week selection, purchasing and preparation.

Test meals group four records in file order to exercise combinations. They are
not automatically recommended menus. Never write to a real user's notebook.
"""
from collections import Counter
import csv
import json
from pathlib import Path
import tempfile

from scripts.bench_ingest import server
from v13.catalog import ROOT
from v14.prep.schedule import plan_meal

VOLUME = ROOT / "corpus/family"
WEEK = "/api/weeks/2026-12-28"
SLOT = "2026-12-28/午餐"


def replay():
    records = json.loads((VOLUME / "records.json").read_bytes())
    with (VOLUME / "bindings.csv").open(encoding="utf-8-sig") as f:
        evidence = {(r["食谱"], int(r["证据行"])): r for r in csv.DictReader(f)}
    keys = list(records)
    counts = Counter()
    with tempfile.TemporaryDirectory() as tmp, server(Path(tmp)) as (client, _):
        state = client.get(WEEK).raise_for_status().json()

        def update(**change):
            nonlocal state
            r = client.post(WEEK, json=dict(slot=SLOT, revision=state["revision"], **change))
            assert r.is_success, r.text[:220]
            state = r.json()

        for offset in range(0, len(keys), 4):
            subset = keys[offset:offset+4]
            if offset:
                update(action="clear_meal", confirm_drop=True)
            update(action="batch", keys=subset)
            query = dict(slot=SLOT, revision=state["revision"])
            shop = client.get(WEEK+"/shopping", params=query).raise_for_status().json()
            view = client.get("/api/prep", params=dict(slot=SLOT)).raise_for_status().json()
            assert not view["blocked"] and not view["holds"]
            assert [d["key"] for d in view["dishes"]] == subset
            assert {s["key"] for s in view["order"] if not s["task"]} == set(view["pending"])
            # For a second pass simulate a household using fresh/thawed raw
            # foods and fresh mushrooms when the recipe does not specify state.
            answers = {q["id"]:next(x for x in q["options"] if x in {"鲜湿", "鲜或已解冻"})
                       for q in view["questions"]}
            checked = plan_meal(view["dishes"], answers, 2, None)
            assert not checked["blocked"] and not checked["pending"]
            assert all(s["task"] and not s["alternative"] for s in checked["order"])
            paid = [src for i in shop["items"] for src in i["sources"]] + [i["source"] for i in shop["pending"]]
            assert Counter(s["usage"] for s in paid) == Counter(
                u["usage"] for d in view["dishes"] for u in d["uses"])
            for d in view["dishes"]:
                key = d["key"]
                rows = [s for s in checked["order"] if s["key"] == key]
                record = records[key]
                assert len(d["uses"]) + len(rows) + 1 == len(record["lines"])
                assert [s["text"] for s in rows] == record["lines"][1+len(d["uses"]):]
                for u in d["uses"]:
                    raw = evidence.pop((key, u["line"]))
                    assert u["ingredient"] == raw["实体"] and u["original"] == raw["用量"]
                    assert u["optional"] == (raw["可选或替代"] == "True")
                    if raw["原词"] in ("蒜末", "蒜蓉", "姜末"):
                        assert u["name"] == raw["原词"]
                        counts["minced"] += 1
                    if u["optional"]:
                        assert any(i["source"]["usage"] == u["usage"] for i in shop["pending"])
                        counts["optional"] += 1
                counts.update(recipes=1, steps=len(rows), uses=len(d["uses"]))
            counts.update(meals=1, questions=len(answers), overrides=len(view["overrides"]),
                          separate_cuts=sum("切法不同" in i["reasons"] for i in view["refused"]))
    assert not evidence and counts["recipes"] == 232 and counts["uses"] == 1978 and counts["steps"] == 750
    assert counts["optional"] == 13 and counts["overrides"] == 0
    print(dict(counts))


if __name__ == "__main__":
    replay()
