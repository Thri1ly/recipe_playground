"""Assert identical outcomes and count validators, then print serial medians/ranges in ms."""
import sys
from pathlib import Path
from statistics import median
from .summarize_ingest import read, validated, stages, summary


def compare(base, fast, **others):
    versions = dict(base=base, **others, fast=fast)
    for k, rows, main in validated(versions):
        for label, data in versions.items():
            group = data[k]
            print(" ", label, summary([r["ms"] for r in group]),
                  "readback " + summary([r["verified_ms"] for r in group]) if "verified_ms" in group[0] else "")
        if main and k[1].endswith("preview"):
            speed = 1 - median(r["ms"] for r in fast[k]) / median(r["ms"] for r in rows)
            print("  preview reduction", f"{speed:.1%}")
    for name in ("preview", "confirm"):
        for label, data in versions.items():
            samples = data["fresh", name, 200]
            for line in stages(samples):
                print(name, label, *line)


if __name__ == "__main__":
    root = Path("reports")
    current = Path(sys.argv[1]) if len(sys.argv) > 1 else root / "perf2"
    compare(read(root / "perf/before"), read(current / "fast"),
            interim=read(root / "perf/after"), off=read(current / "off"))
