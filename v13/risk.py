"""Evidence in the public graph and household declarations stay separate."""
from rdflib import RDF, Namespace
import pantry
from .catalog import CORE, R, T, label
from .build import ALIASES

X = Namespace(f"{CORE}/v12#")
TARGETS = {"虾": "shrimp", "花生": "peanut", "葱": "onion", "洋葱": "onion", "蒜": "garlic", "姜": "ginger"}
GROUPS = {"鱼": T.Fish, "虾": T.Shrimp, "牛肉": T.Beef, "猪肉": T.Pork,
          "禽肉": T.Poultry, "贝类": T.Shellfish, "蔬菜": T.Vegetable,
          "水果": T.Fruit, "谷物": T.Grain, "植物": R.PlantIngredient}
RELATED = {"贝类": {"牡蛎汁", "牡蛎", "生蚝", "鲍鱼"}, "牛奶": {"乳原料", "淡奶油", "全脂牛奶", "重奶油"},
           "小麦": {"小麦系", "小麦粉"}, "大豆": {"大豆系", "大豆油"}, "鸡蛋": {"蛋黄", "蛋清"},
           "花生": {"花生油", "花生酱"}, "虾": {"虾皮", "虾仁", "罗氏虾"}}


def canonical(s):
    return {"奶": "牛奶", "乳": "牛奶", "乳制品": "牛奶", "蛋": "鸡蛋", "鱼类": "鱼",
            "虾类": "虾", **ALIASES[R.Ingredient]}.get(s, pantry.preferred(s))


def matches(name, target):
    return canonical(name) == target or name in RELATED.get(target, ())


def assess(g, recipe, kitchen, extra=()):
    roots = {g.value(u, R.refersToIngredient) for u in g.objects(recipe, R.hasIngredientUsage)}
    roots.update(g.objects(recipe, X.declaresIngredient))
    allergens = set(map(canonical, kitchen.allergens))
    restrictions = allergens | set(map(canonical, [*kitchen.avoid, *extra]))
    known, unknown, personal, unresolved, declarations = [], [], [], [], []
    for target in sorted(restrictions):
        if not g.value(recipe, R.ingredientListComplete):
            unknown.append(f"{target} · 投料清单未核全")
            unresolved.append(unknown[-1])
        for root in sorted(roots):
            name = label(g, root)
            reasons = []
            for node in g.transitive_objects(root, R.hasComponent):
                term = label(g, node)
                if matches(term, target) or (target in GROUPS and (node, RDF.type, GROUPS[target]) in g):
                    reasons.append(term)
                for a in g.objects(node, R.hasAllergen):
                    if matches(label(g, a), target):
                        reasons.append("过敏原 " + target)
                for a in g.objects(node, R.hasAssessment):
                    if (str(g.value(a, R.target)) == TARGETS.get(target, target)
                            and str(g.value(a, R.status)) == "present"):
                        reasons.append("原料评估命中")
            if reasons:
                known.append(f"{target} · {name} → " + "、".join(dict.fromkeys(reasons)))
            statuses = {str(g.value(a, R.status)) for a in g.objects(root, R.hasAssessment)
                        if str(g.value(a, R.target)) == TARGETS.get(target, target)}
            if any(matches(v, target) for v in kitchen.contains.get(name, [])):
                personal.append(f"{name} · 自家声明含{target}")
            if reasons or statuses == {"verifiedAbsent"}:
                continue
            msg = f"{name} · 未排除{target}"
            unknown.append(msg)
            if (target not in allergens and (root, RDF.type, R.CompoundIngredient) in g
                    and target in set(map(canonical, kitchen.absent.get(name, [])))):
                declarations.append(f"{name} · 自家标签已核不含{target}")
            else:
                unresolved.append(msg)

    def result(hits, gaps, notes):
        return dict(status="冲突" if hits else "未知" if gaps else "通过" if restrictions else "未设置",
                    hits=hits, unknown=gaps, notes=notes)
    return dict(public_conservative=result(known, unknown, []),
                personal_override=result(known + personal, unresolved, declarations))
