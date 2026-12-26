"""Rebuild shopping and daily estimates exclusively from currently valid dishes."""
from fractions import Fraction

from v13.catalog import P, R, label
from v13.library import NUTRI, line, quantity
from v13.risk import canonical

METRIC = {"g": ("g", 1), "克": ("g", 1), "kg": ("g", 1000), "千克": ("g", 1000),
          "ml": ("ml", 1), "毫升": ("ml", 1), "升": ("ml", 1000), "L": ("ml", 1000)}
REASONS = {"Unknown": "缺用量", "Conditional": "条件用量", "Range": "区间", "Qualitative": "定性或约数"}


def number(value):
    """Keep exact rational values, including non-terminating serving ratios."""
    n, d = value.numerator, value.denominator
    for places in range(13):
        if n % d == 0:
            digits = str(n // d).zfill(places + 1)
            return digits[:-places] + "." + digits[-places:] if places else digits
        n *= 10
    return str(value)


def portion(graph, rec):
    fixed = graph.value(rec, R.servingSize)
    lo, hi = graph.value(rec, R.servingMin), graph.value(rec, R.servingMax)
    if lo is not None or hi is not None:
        return None, f"原方 {lo or '?'}–{hi or '?'} 人份，区间未折算"
    if fixed and not graph.value(rec, R.servingUnknown) and int(fixed) > 0:
        return int(fixed), f"原方 {fixed} 人份"
    return None, "原方份数未知，未折算"


def purchase(g, usage, ratio):
    q = g.value(usage, R.hasQuantity)
    kind = str(g.value(q, R.quantityKind)) if q else "Unknown"
    unit = g.value(q, R.hasUnit) if q else None
    name = label(g, unit) if unit else ""
    raw = quantity(g, usage) if q else "用量未知"
    if q and kind in ("Qualitative", "Conditional"):
        raw = str(g.value(q, R.rawQuantityText) or raw)
    amount = g.value(q, R.amount) if q else None
    reasons = []
    if ratio is None:
        reasons.append("份数不确定")
    if g.value(usage, R.isOptional):
        reasons.append("可选")
    if kind != "Exact":
        reasons.append(REASONS.get(kind, "用量待核"))
    elif not amount or Fraction(str(amount)) <= 0:
        reasons.append("无有效数值")
    elif name not in METRIC:
        reasons.append("计件或单位未换算")
    if reasons:
        return raw, "、".join(reasons), None, None
    base, factor = METRIC[name]
    return raw, None, base, Fraction(str(amount)) * factor * ratio


def summary(lib, slots, people, stock):
    g = lib.graph
    groups, pending, days = {}, [], {}

    def include(day, slot, key):
        meal = slot["meal"]
        row = lib.rows[key]
        rec = P[key] if row["private"] else R[key]
        size, basis = portion(g, rec)
        ratio = Fraction(people, size) if size else None
        if size:
            basis += f" × {number(ratio)}"
        src = dict(date=slot["date"], meal=meal, title=row["title"], key=key, basis=basis,
                   derived=bool(g.value(rec, P.derivedFrom)))
        usages = sorted(g.objects(rec, R.hasIngredientUsage), key=lambda u: (line(g, u, R.usageEvidence), str(u)))
        for usage in usages:
            item = g.value(usage, R.refersToIngredient)
            name = label(g, item)
            raw, reason, unit, value = purchase(g, usage, ratio)
            q = g.value(usage, R.hasQuantity)
            original_unit = g.value(q,R.hasUnit) if q else None
            ref = dict(**src, line=line(g, usage, R.usageEvidence), raw=raw,
                       original=str(g.value(q,R.rawQuantityText) or raw) if q else raw,
                       unit=label(g,original_unit) if original_unit else "")
            common = dict(name=name, ingredient=str(item), stock=canonical(name) in stock)
            if reason:
                if size:
                    ref["basis"] = f"原方 {size} 人份，未折算"
                pending.append(dict(**common, reason=reason, source=ref))
                continue
            group = groups.setdefault((item, unit), dict(**common, unit=unit, amount=Fraction(), sources=[]))
            group["amount"] += value
            group["sources"].append(dict(**ref, amount=number(value)))

        nut = NUTRI.get(key)
        day["total"] += len(usages)
        if not nut or not size or not nut["covered"]:
            why = "份数不确定" if not size else "无已覆盖投料"
            day["gaps"].append(f"{meal} {row['title']} 未计入 · {why}")
            return
        day["covered"] += nut["covered"]
        day["batches"].append(f"{meal} {row['title']} · {basis}")
        if day["kcal"] is None:
            day["kcal"] = [Fraction(), Fraction()]
        for idx, kcal in enumerate(nut["subtotal"]["kcal"]):
            day["kcal"][idx] += Fraction(kcal) * ratio
        missing = [c["ingredient"] for c in nut["contributions"] if c.get("missing")]
        if missing:
            day["gaps"].append(f"{meal} {row['title']} 缺 " + "、".join(missing))
        if not row["complete"]:
            day["gaps"].append(f"{meal} {row['title']} 投料清单未核全")

    for slot in slots:
        day = days.setdefault(slot["date"], dict(meals=0, valid=0, valid_dishes=0, covered=0,
                                                 total=0, gaps=[], kcal=None, batches=[]))
        day["meals"] += 1
        day["valid"] += int(slot["valid"])
        if not slot["dishes"]:
            day["gaps"].append(slot["meal"] + "未计入（空位）")
        for dish in slot["dishes"]:
            if dish["valid"]:
                day["valid_dishes"] += 1
                include(day, slot, dish["key"])
            else:
                day["gaps"].append(f"{slot['meal']} {dish['title']} 未计入 · 待处理")
    for day in days.values():
        if day["kcal"] is not None:
            day["kcal"] = [round(float(x), 1) for x in day["kcal"]]
    compounds = {}
    for row in [*groups.values(), *pending]:
        compounds.setdefault(row["name"], set()).add(row["ingredient"])
    for row in [*groups.values(), *pending]:
        row["separate"] = len(compounds[row["name"]]) > 1
    for group in groups.values():
        group["amount"] = number(group["amount"])
    # Folding by display name never authorizes arithmetic or identity merging.
    # Each variant points to every original occurrence in the flat export list.
    folds = {}
    for idx,row in enumerate(pending):
        variants = folds.setdefault(canonical(row["name"]),{})
        variants.setdefault(row["ingredient"],[]).append(idx)
    return dict(items=list(groups.values()), pending=pending, pending_groups=folds, days=days)
