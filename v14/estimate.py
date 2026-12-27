"""Offline SR Legacy ingredient proxies. Never used to infer identity, safety or yield."""
import csv
from decimal import Decimal as D
from pathlib import Path
import re

METRICS = ("kcal", "proteinG", "fatG", "carbG")
MASS = {"g": D(1), "克": D(1), "kg": D(1000), "千克": D(1000), "盎司": D("28.349523125"),
        "oz": D("28.349523125"), "磅": D("453.59237"), "lb": D("453.59237")}
VOLUME = {"ml": 1, "毫升": 1, "升": 1000, "L": 1000, "茶匙": 5, "汤匙": 15, "杯": 240}
PORTION_ML = {"ml": 1, "tsp": 5, "tbsp": 15, "cup": 240}
with Path(__file__).with_name("foods.csv").open(encoding="utf-8-sig") as source:
    FOODS = {name: row for row in csv.DictReader(source) for name in row["规范名"].split("/")}


def quantity(text):
    match = re.fullmatch(r"(约)?\s*(半|\d+(?:\.\d+)?)(?:[–-](\d+(?:\.\d+)?))?\s*([a-zA-Z一-龥]+)", text)
    if match:
        low = D("0.5") if match[2] == "半" else D(match[2])
        high = D(match[3]) if match[3] else low
        if 0 < low <= high:
            return low, high, match[4], bool(match[1])


def contribution(item):
    if item["optional"]:
        return dict(missing="可选或替代")
    name = item["name"]
    ref = FOODS.get(name)
    if not ref:
        return dict(missing="无适用食品映射")
    parsed = quantity(item["amount"])
    if not parsed:
        return dict(missing="用量缺失或不可独立折算")
    lo, hi, unit, approx = parsed
    basis = ref["份量单位"]
    via = ("原文约数 " if approx else "") + unit
    if unit in MASS:
        a = b = MASS[unit]
    elif basis and (unit == basis or (basis in PORTION_ML and unit in VOLUME)
                    or (name == "鸡蛋" and unit in {"枚", "只"})):
        weights = list(map(D, ref["克重"].split(",")))
        a, b = min(weights), max(weights)
        via += " · USDA 份量 " + ref["份量ID"] + " · " + ref["克重"] + "g/" + basis
        if basis in PORTION_ML:
            a = a * VOLUME[unit] / PORTION_ML[basis]
            b = b * VOLUME[unit] / PORTION_ML[basis]
            via += f"（{PORTION_ML[basis]} ml）"
    else:
        return dict(missing="该食材无此单位换算依据")
    mass = (lo*a, hi*b)
    return dict(fdc=ref["fdc"], food=ref["USDA可食部及状态"], via=via, proxy=ref["依据"],
                massG=list(map(str, mass)), approx=True,
                values={k: [str(w*D(ref[k])/100) for w in mass] for k in METRICS})


def estimate(ingredients):
    rows = [dict(ingredient=i["name"], line=i["line"], **contribution(i)) for i in ingredients]
    known = [r["values"] for r in rows if "values" in r]
    subtotal = {k: [str(sum(D(row[k][n]) for row in known)) for n in (0, 1)] for k in METRICS} if known else None
    return dict(covered=len(known), total=len(rows), subtotal=subtotal, contributions=rows,
                status="none" if not known else "complete" if len(known) == len(rows) else "partial")
