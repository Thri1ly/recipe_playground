"""Compare two sets of scripts.bench_ingest JSONL files. No application imports."""
import json
import sys
from collections import defaultdict
from pathlib import Path
from statistics import median


def read(directory):
    groups = defaultdict(list)
    files = sorted(Path(directory).glob("*.jsonl"))
    assert files
    for path in files:
        rows = [json.loads(line) for line in path.read_text("utf-8-sig").splitlines()]
        assert rows[-1]["api"] == "versions" and len(rows) == 21, path
        for row in rows:
            groups[row["case"], row["api"], row.get("status", 0)].append(row)
    assert all(len(group) == len(files) for group in groups.values())
    return groups


def summary(values):
    return f"{median(values):.2f} [{min(values):.2f}, {max(values):.2f}]"


def outcome(row):
    return {k: v for k, v in row.items() if k not in {"ms", "stages", "verified_ms", "round"}}


def stages(rows):
    return {name: [sum(r["stages"].get(name, [])) for r in rows]
            for name in sorted({name for r in rows for name in r["stages"]})}


def report(before, after):
    assert before.keys() == after.keys()
    print("单位 ms，中位数 [最小值, 最大值]。分项含子项，不能相加。")
    for key, left in before.items():
        right = after[key]
        assert len(left) == len(right)
        assert all(outcome(row) == outcome(left[0]) for row in left + right), key
        case, api, status = key
        main = api.endswith(("preview", "confirm")) and status == 200
        for side, rows in enumerate([left, right]):
            full = main and (not side or api.endswith("preview"))
            for row in rows:
                for tag in ("checks.check", "checks.validate", "robot_jvm", "hermit_jvm"):
                    assert len(row["stages"].get(tag, [])) == int(full), (key, side, tag)
        print(case, api, status, "n =", len(left))
        for field in ("ms", "verified_ms"):
            if field in left[0]:
                a, b = ([r[field] for r in rows] for rows in (left, right))
                if median(a):
                    print(" ", field, summary(a), "→", summary(b), f"{100*(1-median(b)/median(a)):+.1f}%")
        if main or api == "ready":
            for label, rows in (("before", left), ("after", right)):
                for tag, values in stages(rows).items():
                    counts = [len(row["stages"].get(tag, [])) for row in rows]
                    print(" ", label, tag, counts, summary(values))


if __name__ == "__main__":
    report(read(sys.argv[1]), read(sys.argv[2]))
