"""Rebuild, validate USDA values independently and tabulate the 114 public extensions."""
import csv
from decimal import Decimal as D
import io
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import zipfile

from v13.catalog import Catalog, R
from .shopping import portion
from v13.library import Library
from v13.store import Snapshot
from .build_foods import build
from .estimate import estimate


def audit(archive, output):
    with TemporaryDirectory() as directory:
        rebuilt = Path(directory) / "foods.csv"
        build(archive, rebuilt)
        assert rebuilt.read_bytes() == Path(__file__).with_name("foods.csv").read_bytes()
    library = Library(Catalog(), Snapshot())
    rows = [r for r in library.rows.values() if r["supplement"]]
    assert len(rows) == 114
    # West Lake beef soup. Check the calibrated portion extrema separately from the estimator.
    masses = {"174030": [D("226.796185")]*2, "174536": [1494]*2, "169251": [D("113.3980925")]*2,
              "172183": [99]*2, "170005": [5, 25]}
    metrics = dict(kcal="1008", proteinG="1003", fatG="1004", carbG="1005")
    with zipfile.ZipFile(archive) as z:
        path, = [n for n in z.namelist() if n.endswith("/food_nutrient.csv")]
        with z.open(path) as stream:
            values = {(r["fdc_id"], r["nutrient_id"]): D(r["amount"])
                      for r in csv.DictReader(io.TextIOWrapper(stream, encoding="utf8"))
                      if r["fdc_id"] in masses and r["nutrient_id"] in metrics.values()}
    soup = library.rows["Ce412eb1903fc"]["nutrition"]
    for metric, nutrient in metrics.items():
        expected = [sum(masses[f][i]*values[f,nutrient]/100 for f in masses) for i in (0, 1)]
        assert expected == list(map(D, soup["subtotal"][metric]))
        print(metric, *expected)

    with output.open("x", encoding="utf-8-sig", newline="") as out:
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(["编号","菜名","原谱已核投料","总投料","可靠份数","对应FDC及摘要行","缺失项及摘要行"])
        for row in rows:
            info = estimate(row["ingredients"])
            assert info["covered"] == row["nutrition"]["covered"]
            mapped, gaps = [], []
            for c in info["contributions"]:
                prefix = f"{c['ingredient']} L{c['line']} "
                if c.get("fdc"):
                    mapped.append(prefix + c["fdc"])
                else:
                    gaps.append(prefix + c["missing"])
            size, _ = portion(library.graph, R[row["key"]])
            writer.writerow([row["key"], row["title"], info["covered"], info["total"], size,
                             "、".join(mapped), "、".join(gaps)])


if __name__ == "__main__":
    audit(Path(sys.argv[1]), Path(sys.argv[2]))
