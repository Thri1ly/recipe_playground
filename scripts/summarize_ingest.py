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


def validated(versions):
    """Compare every observation and enforce each generation's inference path."""
    base = versions["base"]
    assert all(data.keys() == base.keys() for data in versions.values())
    for key, rows in base.items():
        case, api, status = key
        main = status == 200 and api.endswith(("preview","confirm"))
        expected = outcome(rows[0])
        for label, data in versions.items():
            full = main and (api.endswith("preview") or label in ("base","off"))
            split = full and label == "fast"
            counts = {"checks.check":full, "checks.validate":full, "robot_jvm":full, "hermit_jvm":full and not split}
            if "fast" in versions:
                counts["classify_jvm"] = split
            assert len(data[key]) == len(rows)
            for row in data[key]:
                assert outcome(row) == expected, (key, label)
                for tag, count in counts.items():
                    assert len(row["stages"].get(tag, [])) == int(count), (key, label, tag)
        print(*key, "n =", len(rows))
        yield key, rows, main


def stages(rows):
    for tag in sorted({t for r in rows for t in r["stages"]}):
        values = [r["stages"].get(tag, []) for r in rows]
        yield tag, list(map(len, values)), summary(list(map(sum, values)))


def report(before, after):
    print("单位 ms，中位数 [最小值, 最大值]。分项含子项，不能相加。")
    for key, left, main in validated(dict(base=before, interim=after)):
        right = after[key]
        for field in ("ms", "verified_ms"):
            if field in left[0]:
                a, b = ([r[field] for r in rows] for rows in (left, right))
                if median(a):
                    print(" ", field, summary(a), "→", summary(b), f"{100*(1-median(b)/median(a)):+.1f}%")
        if main or key[1] == "ready":
            for label, rows in (("before", left), ("after", right)):
                for line in stages(rows):
                    print(" ", label, *line)


if __name__ == "__main__":
    report(read(sys.argv[1]), read(sys.argv[2]))
