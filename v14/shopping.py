"""Rebuild shopping and daily estimates exclusively from currently valid dishes."""
from collections import Counter
from fractions import Fraction
import json
import pantry

from v13.catalog import P, R, digest, label
from v13.library import line, quantity_info
from v13.risk import canonical
from .balance import structure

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


def purchase(g, usage, ratio, info=None):
    kind, name, amount, text, original = info or quantity_info(g, usage)
    raw = original if kind in ("Qualitative", "Conditional") else text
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


def scale(slot, option, people, sides):
    size, basis = option["servings"], option["basis"]
    if not size:
        return dict(scale_factor="1", scale_basis=f"{basis} · 原谱 × 1 待核")
    if slot["mode"] == "single":
        ratio = Fraction(people, size)
        rule = f"单菜 {people} 人"
    else:
        soup = option["features"]["soup"]
        divisor = (2 if sides else 1) if soup else max(1, sides)
        ratio = max(Fraction(1), Fraction(people, size * divisor))
        role = "汤" if soup else "非汤"
        rule = f"合餐 {people} 人，{role}需求 ÷ {divisor}，至少一份原谱"
        if size > people and ratio == 1:
            rule += "，原谱超过用餐人数，份量偏大"
    return dict(scale_factor=number(ratio), scale_basis=f"{rule} · {basis} × {number(ratio)}")


def totals(dishes, day=None):
    rows = [d["nutrition"] for d in dishes]
    known = [r for r in rows if r["subtotal"]]
    covered = sum(r["covered"] for r in rows)
    total = sum(r["total"] for r in rows)
    exact = {name: [sum(Fraction(r["subtotal"][name][i]) for r in known) for i in (0, 1)]
             for name in known[0]["subtotal"]} if known else {}
    if day is not None:
        day.update(valid_dishes=len(rows), covered=covered, total=total,
                   kcal=[round(float(x), 1) for x in exact["kcal"]] if exact else None)
    subtotal = {name: [round(float(x), 2) for x in pair] for name, pair in exact.items()} or None
    missing = Counter()
    for r in rows:
        missing.update(r["missing"])
    return dict(missing=dict(missing), known_dishes=len(known), valid_dishes=len(rows), covered=covered, total=total,
                coverage=round(covered / total, 4) if total else None, subtotal=subtotal)


def summary(lib, slots, people, stock, options, ingredients=()):
    g = lib.graph
    groups, pending, days = {}, [], {}
    recorded = {canonical(i): i for i in ingredients}

    def include(day, slot, dish, sides):
        key = dish["key"]
        meal = slot["meal"]
        row = lib.rows[key]
        rec = P[key] if row["private"] else R[key]
        factors = scale(slot, options[key], people, sides)
        dish.update(factors)
        ratio = Fraction(factors["scale_factor"]) if options[key]["servings"] else None
        basis = factors["scale_basis"]
        src = dict(date=slot["date"], meal=meal, title=row["title"], key=key, basis=basis, **factors,
                   derived=row["derived"])
        usages = sorted(g.objects(rec, R.hasIngredientUsage), key=lambda u: (line(g, u, R.usageEvidence), str(u)))
        lines, usage_ids = {}, {}
        for usage in usages:
            uid, ln = str(usage).split("#")[-1], line(g, usage, R.usageEvidence)
            lines[uid], usage_ids[ln] = ln, uid
            item = g.value(usage, R.refersToIngredient)
            name = label(g, item)
            info = quantity_info(g, usage)
            raw, reason, unit, value = purchase(g, usage, ratio, info)
            ref = dict(**src, line=ln, usage=str(usage), raw=raw, original=info.original, unit=info.unit)
            key_name = canonical(name)
            common = dict(name=name, ingredient=str(item), stock=key_name in stock,
                          recorded=recorded.get(key_name))
            if reason:
                ref["basis"] = basis + " · 此项列原量未合计"
                pending.append(dict(**common, reason=reason, source=ref))
                continue
            group = groups.setdefault((item, unit), dict(**common, unit=unit, amount=Fraction(), sources=[]))
            group["amount"] += value
            group["sources"].append(dict(**ref, amount=number(value)))

        nut = lib.nutrition.get(key, {})
        sources = []
        for c in nut.get("contributions", ()):
            uid = c["usage"] if "usage" in c else usage_ids[c["line"]]
            sources.append(dict(usage=uid, line=lines[uid], name=c["ingredient"], fdc=c.get("fdc"),
                                missing=c.get("missing"), via=c.get("via"), proxy=c.get("proxy"),
                                massG=c.get("massG"), food=c.get("food")))
        missing = dict(Counter(s["missing"] for s in sources if s["missing"])) if nut else {"暂无营养映射": len(usages)}
        dish["batch_nutrition"] = dict(covered=nut.get("covered", 0), total=len(usages),
                                       subtotal=nut.get("subtotal"), sources=sources,
                                       missing=missing, basis="单菜原谱参考 · 未乘系数，不另行累计")
        gaps = missing if ratio else {"原谱份数不确定": len(usages)}
        dish["nutrition"] = dict(**factors, covered=0, total=len(usages), subtotal=None,
                                 missing=gaps, sources=[])
        if not ratio or not nut.get("covered"):
            why = "份数不确定" if not ratio else "无已覆盖投料"
            day["gaps"].append(f"{meal} {row['title']} 未计入 · {why}")
            return
        dish["nutrition"].update(
            covered=nut["covered"],
            subtotal={name: [number(Fraction(x) * ratio) for x in values]
                      for name, values in nut["subtotal"].items()},
            sources=[dict(usage=s["usage"], line=s["line"], name=s["name"], fdc=s["fdc"],
                          missing=s["missing"]) for s in sources])
        day["batches"].append(f"{meal} {row['title']} · {basis}")
        missing_names = [c["ingredient"] for c in nut["contributions"] if c.get("missing")]
        if missing_names:
            day["gaps"].append(f"{meal} {row['title']} 缺 " + "、".join(missing_names))
        if not row["complete"]:
            day["gaps"].append(f"{meal} {row['title']} 投料清单未核全")

    by_date = {}
    for slot in slots:
        valid = [d for d in slot["dishes"] if d["valid"]]
        by_date.setdefault(slot["date"], []).extend(valid)
        sides = sum(not options[d["key"]]["features"]["soup"] for d in valid)
        day = days.setdefault(slot["date"], dict(meals=0, valid=0, gaps=[], batches=[]))
        day["meals"] += 1
        day["valid"] += int(slot["valid"])
        if not slot["dishes"]:
            day["gaps"].append(slot["meal"] + "未计入（空位）")
        for dish in slot["dishes"]:
            if dish["valid"]:
                include(day, slot, dish, sides)
            else:
                day["gaps"].append(f"{slot['meal']} {dish['title']} 未计入 · 待处理")
        slot["nutrition"] = totals(valid)
    for date, dishes in by_date.items():
        day = days[date]
        day["nutrition"] = totals(dishes, day)
        day["structure"] = structure([options[d["key"]]["features"] for d in dishes])
    all_dishes = [dish for dishes in by_date.values() for dish in dishes]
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
    return dict(items=list(groups.values()), pending=pending, pending_groups=folds, days=days,
                nutrition=totals(all_dishes),
                structure=structure([options[d["key"]]["features"] for d in all_dishes]))


def meal_list(week, slot, revision):
    """Project the exact contributions already used by the week, never the week totals."""
    def belongs(src):
        return src["date"] + "/" + src["meal"] == slot

    items = []
    for group in week["items"]:
        sources = [src for src in group["sources"] if belongs(src)]
        if sources:
            amount = sum(Fraction(src["amount"]) for src in sources)
            items.append(dict(group, amount=number(amount), sources=sources))
    pending = [row.copy() for row in week["pending"] if belongs(row["source"])]
    for row in items + pending:
        sources = row["sources"] if "sources" in row else [row["source"]]
        # Bind each selectable line to its evidence, including pending occurrences.
        row["id"] = digest(json.dumps([revision, slot, row["ingredient"], row.get("unit"), sources],
                                      sort_keys=True))
        review = pantry.ambiguous().get(pantry.norm(row["name"]))
        if review:
            row["warning"] = "名称有歧义，仅记原名，请确认" + review["候选"].replace("|", "或")
        elif row["separate"]:
            row["warning"] = "同名配方分列，库存只记名称，请核对配方"
    return dict(items=items, pending=pending)
