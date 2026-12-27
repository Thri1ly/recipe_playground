"""Reproduce A/B/C against a human line ledger, independently of menu generation."""
from collections import Counter
import csv
from datetime import date
import json
import re
from pathlib import Path
import sys

from v13.catalog import Catalog, ROOT
from v13.library import Library
from v13.store import Kitchen, Snapshot
from v14.planner import Planner
from .extract import actions, batches, dishes, durations
from .knowledge import records, knowledge
from .schedule import plan_meal, waits


def menu():
    with (ROOT/"v14/final/menu/week.csv").open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def fixed(lib):
    rows = menu()
    p = Planner(lib, Kitchen(), date.fromisoformat(rows[0]["餐位"].split("/")[0]), {})
    for row in rows:
        p.choose(row["餐位"], row["食谱"], "固定评测", role=row["角色"])
        p.picks[row["餐位"]]["dishes"][-1].pop("instance")  # reproducible offline inputs
    week = p.render()
    assert len(week["slots"]) == 14 and len(rows) == 56
    for slot in week["slots"]:
        yield slot["id"], list(dishes(p, week, slot, "offline"))


def write(out, path, data):
    (out/path).write_text(json.dumps(data, ensure_ascii=False, indent=1)+"\n", encoding="utf8", newline="\n")


def evaluate(out):
    out.mkdir(exist_ok=True, parents=True)
    lib = Library(Catalog(), Snapshot())
    meals = dict(fixed(lib))
    raw = [dish for group in meals.values() for dish in group]
    origins = {d["key"]: d["title"] for d in raw}
    names = {d["title"]: d for d in raw}
    assert len(names) == 56
    gold = {(r["title"], int(r["line"])): r for r in records("reference.tsv")}
    for title, ln in gold:
        assert any(s["line"] == ln for s in names[title]["steps"])
    pairs = records("pairs.tsv")
    safety = records("safety.tsv")
    results = {}
    for slot, group in meals.items():
        a = [w for d in group for w in waits(d, False)]
        candidates = [x for d in group for x in actions(d)]
        parts, refused = batches(candidates)
        def show(x):
            return [x["source"]["title"], x["line"], x["name"], x["cut"], x["group"]]
        merges = [[show(x) for x in b["parts"]] for b in parts if len(b["parts"]) > 1]
        b = dict(waits=[w for d in group for w in waits(d)], merges=merges,
                 cuts=[show(x) for x in candidates], refused=refused)
        c = plan_meal(group, {}, 2, 40)
        combined = [[show(a) for a in g["parts"] if a["source"]["binding"] in g["executable"]]
                    for g in c["preparation"] if len(g["executable"]) > 1]
        steps = [s for d in group for s in d["steps"]]
        heat = [(s["title"],s["line"]) for s in steps if re.search(r"[煮烤蒸焖炖]\d+分钟",s["text"])]
        b["heat"] = [(s["title"],s["line"]) for s in steps if any(
            t["kind"] == "等待" for t in durations(s["text"]))]
        inaccessible = set(c["blocked"] + c["pending"])
        leaks = [show(x) for g in c["preparation"] for x in g["parts"] if x["source"]["key"] in inaccessible]
        assert not leaks and not any(s["task"] and s["key"] in inaccessible for s in c["order"])
        results[slot] = dict(A=dict(waits=a, merges=[], heat=heat), B=b,
                             C=dict(b, waits=c["waits"], executable_merges=combined,
                                    excluded_parts=[e for g in c["preparation"] for e in g["excluded"]],
                                    unauthorized=leaks,
                                    **{a:c[a] for a in ("issues","overrides","questions","reminders","blocked","pending","holds")}))
    scores = {}
    for stage in "ABC":
        rows = [r[stage] for r in results.values()]
        found = {(origins[w["key"]], w["line"]): w["seconds"] for r in rows for w in r["waits"]}
        def classify(gold_set, observations):
            return dict(tp=len(gold_set & observations), fn=sorted(gold_set-observations),
                        fp=sorted(observations-gold_set))
        score = classify(set(gold), set(found))
        score["heat"] = classify({(r["title"],int(r["line"])) for r in records("heat.tsv")},
                                 {k for row in rows for k in row["heat"]})
        score["timed"] = sum(bool(v["seconds"]) and found.get(k)==int(v["seconds"]) for k,v in gold.items())
        score["timed_reference"] = sum(bool(v["seconds"]) for v in gold.values())
        score["pairs"] = []
        for pair in pairs:
            l, r = [(pair[side], int(pair["line"+index])) for side,index in (("left","1"),("right","2"))]
            assert all(any(s["line"]==ln for s in names[t]["steps"]) for t,ln in [l,r])
            expected = {(l, lc, r, rc) for lc in pair["left_cuts"].split("|")
                        for rc in pair["right_cuts"].split("|")}
            merged = any((tuple(a[:2]),a[2]+a[3],tuple(b[:2]),b[2]+b[3]) in expected
                         for row in rows for batch in row["merges"] for a in batch for b in batch)
            lines = {s["id"]:(d["title"],s["line"]) for d in raw for s in d["steps"]}
            found_pairs = set()
            for row in rows:
                for x in row.get("refused",[]):
                    if pair["required"] not in x["reasons"]:
                        continue
                    a,b = [(lines[step],"".join(cut)) for step,cut in zip(x["pair"],x["cuts"])]
                    found_pairs.update([a+b,b+a])
            rejected = expected <= found_pairs
            score["pairs"].append(dict(**pair, detected="合" if merged else "分" if rejected else "未识别"))
        score["question_count"] = sum(len(r.get("questions", [])) for r in rows)
        score["risks"] = {}
        for kind, field in (("禁洗","overrides"), ("阻断","issues"), ("提前","reminders"),
                            ("初态","questions"), ("熟透","questions")):
            expected = {(r["title"], int(r["line"])) for r in safety if r["kind"] == kind}
            observed = {(i["title"], i.get("line",0)) for row in rows for i in row.get(field, [])
                        if field != "questions" or i["kind"] == kind}
            score["risks"][kind] = classify(expected, observed)
        scores[stage] = score
    freq = Counter(u["name"] for r in lib.rows.values() for u in r["ingredients"])
    profiles, _, _, cards, _ = knowledge()
    counts = dict(recipes=len(lib.rows), unique=len(freq), occurrences=sum(freq.values()),
                  steps=sum(len(d["steps"]) for d in raw), uses=sum(len(d["uses"]) for d in raw),
                  linked_names=len(freq.keys() & profiles.keys()), hits=sum(freq[n] for n in profiles),
                  gaps=freq.most_common(), card_hits=sum(freq[n] for n in cards))
    counts["gaps"] = [(n,v) for n,v in counts["gaps"] if n not in profiles]
    write(out,"origins.json",raw)
    write(out,"abc.json",results)
    write(out,"metrics.json",dict(counts=counts, scores=scores))
    small = next(iter(meals))
    write(out,"pilot.json",dict(slot=small, results=results[small]))
    print(json.dumps(scores["C"], ensure_ascii=False))
    print({k:v for k,v in counts.items() if k!="gaps"})


if __name__ == "__main__":
    evaluate(Path(sys.argv[1]))
