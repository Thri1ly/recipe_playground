"""Evidence in the public graph and household declarations stay separate."""
from rdflib import RDF, Namespace
import pantry
from .catalog import CORE, R, T, label
from .build import ALIASES
from .food import families

X = Namespace(f"{CORE}/v12#")
TARGETS = {"虾": "shrimp", "花生": "peanut", "葱": "onion", "洋葱": "onion", "蒜": "garlic", "姜": "ginger"}
GROUPS = {"鱼": T.Fish, "虾": T.Shrimp, "牛肉": T.Beef, "猪肉": T.Pork,
          "禽肉": T.Poultry, "贝类": T.Shellfish, "蔬菜": T.Vegetable,
          "水果": T.Fruit, "谷物": T.Grain, "植物": R.PlantIngredient}
# Broth and animal fat can trigger restrictions without being cuts of meat.
RELATED = {"肉":{"鸡汤","猪油","猪油渣"},"禽肉":{"鸡汤"},"鸡肉":{"鸡汤"},
           "猪肉":{"猪油","猪油渣"},"鱼":{"鱼露"},"贝类": {"牡蛎汁", "牡蛎", "生蚝", "鲍鱼"}, "牛奶": {"乳原料", "淡奶油", "全脂牛奶", "重奶油"},
           "小麦": {"小麦系", "小麦粉"}, "大豆": {"大豆系", "大豆油"}, "鸡蛋": {"蛋黄", "蛋清"},
           "花生": {"花生油", "花生酱"}, "虾": {"虾皮", "虾仁", "罗氏虾"}}


for group in ("鸡肉", "禽肉", "肉"):
    RELATED[group].update({"鸡汤粉", "减盐鸡汤粉", "鸡白汤调味料", "清鸡汤", "鸡粉", "低钠鸡汤"})
RELATED["鱼"].update({"鲣鱼高汤粉", "木鱼花"})
RELATED["贝类"].update({"干贝汤粉", "蚝油", "减盐蚝油", "蚝油酱油炒酱"})
RELATED["鸡蛋"].update({"蛋黄酱", "即食蛋花汤料"})


ALIASES_BY_NAME = {"禽":"禽肉","肉类":"肉","奶制品":"牛奶","奶": "牛奶", "乳": "牛奶", "乳制品": "牛奶", "蛋": "鸡蛋", "鱼类": "鱼",
            "虾类": "虾", **ALIASES[R.Ingredient]}


def canonical(s):
    return ALIASES_BY_NAME.get(s) or pantry.preferred(s)


def matches(name, target):
    return canonical(name) == target or target in families(name) or name in RELATED.get(target, ())


def assess(g, recipe, kitchen, extra=(), allergies=()):
    allergens = set(map(canonical, [*kitchen.allergens, *allergies]))
    restrictions = allergens | set(map(canonical, [*kitchen.avoid, *extra]))
    if not restrictions:
        return {name: dict(status="未设置", hits=[], unknown=[], notes=[])
                for name in ("public_conservative", "personal_override")}
    evidence, originals = {}, {}
    for u in g.objects(recipe,R.hasIngredientUsage):
        node = g.value(u,R.refersToIngredient)
        ref = str(g.value(u,R.usageEvidence) or "").split(":")[-1]
        role = "可选或替代" if g.value(u,R.isOptional) else "必选"
        raw = g.value(u,Namespace(f"{CORE}/corpus#").raw) or g.value(u,Namespace(f"{CORE}/personal#").originalTerm)
        if raw:
            originals.setdefault(node, set()).add(str(raw))
        alias = f"{raw} " if raw and str(raw)!=label(g,node) else ""
        evidence.setdefault(node,[]).append(f"{alias}{role} L{ref}")
    roots = set(evidence)
    roots.update(g.objects(recipe, X.declaresIngredient))
    known, unknown, personal, unresolved, declarations = [], [], [], [], []
    for target in sorted(restrictions):
        if not g.value(recipe, R.ingredientListComplete):
            unknown.append(f"{target} · 投料清单未核全")
            unresolved.append(unknown[-1])
        for root in sorted(roots):
            name = label(g, root)
            reasons = [term for term in sorted(originals.get(root, ())) if matches(term, target)]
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
                details = [t for t in dict.fromkeys(reasons) if t!=name]
                path = target if target==name else f"{target} · {name}"
                if details:
                    path += " → " + "、".join(details)
                known.append(" ".join(filter(None,[path, " / ".join(sorted(evidence.get(root,())))])))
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
        return dict(status="冲突" if hits else "未知" if gaps else "通过",
                    hits=hits, unknown=gaps, notes=notes)
    return dict(public_conservative=result(known, unknown, []),
                personal_override=result(known + personal, unresolved, declarations))
