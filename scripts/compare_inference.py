"""Assert identical outcomes and count validators, then print serial medians/ranges in ms."""
import sys
from pathlib import Path
from statistics import median
from .summarize_ingest import read, outcome, summary


def compare(base, fast, **others):
    versions = dict(base=base, **others, fast=fast)
    for k, rows in base.items():
        case, api, code = k
        print(*k, "n =", len(rows))
        for label, data in versions.items():
            group = data[k]
            assert data.keys() == base.keys() and len(group) == len(rows)
            assert all(outcome(r) == outcome(rows[0]) for r in group), (k, label)
            full = code == 200 and (api.endswith("preview") or (
                api.endswith("confirm") and label in ("base", "off")))
            for row in group:
                s = row["stages"]
                for tag in ("checks.check", "checks.validate", "robot_jvm"):
                    assert len(s.get(tag, [])) == int(full), (k, tag, label)
                split = full and label == "fast"
                assert len(s.get("hermit_jvm", [])) == int(full and not split), (k, label)
                assert len(s.get("classify_jvm", [])) == int(split), (k, label)
            print(" ", label, summary([r["ms"] for r in group]),
                  "readback " + summary([r["verified_ms"] for r in group]) if "verified_ms" in group[0] else "")
        if code == 200 and api.endswith("preview"):
            speed = 1 - median(r["ms"] for r in fast[k]) / median(r["ms"] for r in rows)
            print("  preview reduction", f"{speed:.1%}")
    for name in ("preview", "confirm"):
        for label, data in versions.items():
            samples = data["fresh", name, 200]
            for tag in sorted({t for r in samples for t in r["stages"]}):
                values = [r["stages"].get(tag, []) for r in samples]
                print(name, label, tag, list(map(len, values)), summary(list(map(sum, values))))


if __name__ == "__main__":
    root = Path("reports")
    current = Path(sys.argv[1]) if len(sys.argv) > 1 else root / "perf2"
    compare(read(root / "perf/before"), read(current / "fast"),
            interim=read(root / "perf/after"), off=read(current / "off"))
