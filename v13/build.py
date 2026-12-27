"""Deterministic conversion. Only fixed predicates and locally minted identifiers."""
from copy import copy
from datetime import datetime
from decimal import Decimal
import re

from rdflib import Graph, RDF, RDFS, OWL, Literal, URIRef
import pantry

from .food import PRODUCTS
from .catalog import R, P, digest, label, form_for_title, fast_enabled

ALIASES = {
    R.Ingredient: {"番茄": "西红柿", "食盐": "盐", "食用盐": "盐", "生姜": "姜",
                   "姜片": "姜", "大蒜": "蒜", "蒜瓣": "蒜", "开水": "水", "清水": "水",
                   "凉水": "水", "马铃薯": "土豆", "猪里脊肉": "猪里脊"},
    R.Equipment: {"大碗": "碗", "电饭煲锅": "电饭煲"},
    R.Unit: {"克": "g", "毫升": "ml", "L": "升", "千克": "kg"},
}
TYPES = {R.Dish: "菜品", R.Equipment: "厨具", R.Ingredient: "食材", R.Unit: "单位"}


def put(graph, node, prop, value):
    graph.add((node, prop, value if isinstance(value, URIRef) else Literal(value)))


def props(g, node, ns=R, **pairs):
    for name, value in pairs.items():
        put(g, node, ns[name], value)


def instance(graph, node, kind, name=None, **values):
    graph.add((node, RDF.type, OWL.NamedIndividual))
    graph.add((node, RDF.type, kind))
    if name:
        graph.add((node, RDFS.label, Literal(name, lang="zh")))
    props(graph, node, **values)
    return node


def unresolved(g, item, status, *, category, compound, target, basis, origin="unknown"):
    """An unverified formulation owns its evidence even when aligned to a known food."""
    props(g, item, originStatus=origin, hasAssessment=instance(
        g, status, R.Assessment, target="composition", status="unknown", basis=basis))
    if compound:
        g.add((item, RDF.type, R.CompoundIngredient))
        props(g, item, componentListComplete=False, componentBasis=compound)
        if target:
            put(g, item, pantry.NS.alignedIngredient, target)
    elif category:
        g.add((item, RDF.type, category))


def quantity(raw):
    if not raw:
        return {"quantityKind": "Unknown", "missingReason": "未列独立用量"}, None
    simple = raw.translate(str.maketrans("一二两三四五六七八九", "1223456789")) if re.fullmatch(
        r"[一二两三四五六七八九]\s*[片瓣块根条个斤勺颗份]", raw) else raw
    m = re.fullmatch(r"(\d+(?:\.\d+)?)(?:\s*[-~至]\s*(\d+(?:\.\d+)?))?\s*"
                     r"(g|kg|克|千克|ml|毫升|升|L|片|瓣|块|根|条|个|斤|勺|颗|份)", simple)
    if not m:
        return {"quantityKind": "Qualitative", "rawQuantityText": raw, "description": raw}, None
    lo = Decimal(m[1])
    hi = Decimal(m[2]) if m[2] else None
    if lo <= 0 or (hi is not None and hi < lo):
        raise ValueError("用量应为正数，且下界不大于上界")
    values = dict(quantityKind="Range", lower=lo, upper=hi) if hi is not None else dict(
        quantityKind="Exact", amount=lo)
    return dict(**values, rawQuantityText=raw), m[3]


class RecipeGraph:
    """Write usage, quantity and instruction nodes under one evidence key."""
    def __init__(self, graph, key, recipe, prefix):
        self.graph, self.key = graph, key
        self.rec, self.prefix = recipe, prefix

    def usage(self, i, food, line, optional, role, values):
        q = instance(self.graph, URIRef(f"{self.prefix}q{i}"), R.QuantitySpecification, **values)
        usage = instance(self.graph, URIRef(f"{self.prefix}u{i}"), R.IngredientUsage,
                         refersToIngredient=food, usageEvidence=f"{self.key}:{line}",
                         role=role, isOptional=optional, hasQuantity=q)
        props(self.graph, self.rec, hasIngredientUsage=usage)
        return usage

    def step(self, i, text, line):
        node = instance(self.graph, URIRef(f"{self.prefix}s{i}"), R.CookingStep,
                        stepIndex=i, stepText=text, stepEvidence=f"{self.key}:{line}")
        props(self.graph, self.rec, hasStep=node)
        return node


class Builder(RecipeGraph):
    def __init__(self, catalog, key, existing):
        self.catalog = catalog
        super().__init__(Graph(), key, P[key], P[key+"_"])
        self.matches = []
        self.index = catalog.entity_index if fast_enabled() else catalog.build_index()
        self.existing = existing

    def resolve(self, cls, spelling, line):
        g = self.graph
        name = ALIASES.get(cls, {}).get(spelling, spelling)
        entry = pantry.lookup(spelling) if cls == R.Ingredient else None
        review = pantry.ambiguous().get(pantry.norm(spelling)) if cls == R.Ingredient else None
        name = entry["简中名"] if entry else name
        candidates = self.index.get((cls, name), ())
        # A directory entry takes precedence over similarly named legacy entities.
        if entry:
            candidates = [URIRef(entry["IRI"])]
            compound = entry["按制品核配方"] == "是"
        else:
            compound = any((v, RDF.type, R.CompoundIngredient) in self.catalog.base for v in candidates)
        compound = cls == R.Ingredient and (compound or name in PRODUCTS)
        category = self.catalog.terms.get(name) if cls == R.Ingredient and not review else None
        if review:
            candidates = []
        if candidates and not compound:
            node = candidates[0]
            decision = "复用" if spelling == name else "别名"
            # Preserve personal evidence types without redefining release entities.
            if entry and entry["复用旧IRI"] == "否" and category:
                g.add((node, RDF.type, category))
        else:
            scope = self.key if compound or review else ""
            node = P[cls.split("#")[-1] + digest(scope + name)[:24]]
            reused = (node, RDF.type, cls) in self.existing
            decision = "复用个人实体" if reused else "待确认"
            # Keep the definition with each private recipe so later deletion
            # of another recipe cannot leave an orphan.
            instance(g, node, cls, name)
            if cls == R.Ingredient:
                unresolved(g, node, URIRef(str(node)+"_status"), category=category,
                           compound="未核对当前制品的配方" if compound else None,
                           target=candidates[0] if entry and candidates else None,
                           origin="lexical" if category and not compound else "unknown",
                           basis="个人原文未核全，不排除忌口成分")
        self.matches.append(dict(kind=TYPES[cls], line=line, raw=spelling, name=name, iri=str(node),
                                 status=decision, alternatives=[str(v) for v in candidates if v != node]))
        if cls == R.Ingredient:
            self.matches[-1]["category"] = (label(self.catalog.overlay, category) if category and not compound
                                            else entry["分类"] if entry else None)
        if entry:
            self.matches[-1].update(directory=entry["IRI"], group=entry["分类"])
        if review:
            self.matches[-1]["review"] = copy(review)
        return node

    def build(self, draft):
        g, key = self.graph, self.key
        rec = instance(g, self.rec, R.Recipe, draft.title.text)
        g.add((rec, RDF.type, P.PersonalRecipe))
        dish = self.resolve(R.Dish, draft.title.text, draft.title.line)
        if (dish, RDF.type, R.Dish) in self.catalog.base:
            # A match by title is a reference, never owl:sameAs.
            aligned = dish
            dish = instance(g, P[key + "_dish"], R.Dish, draft.title.text)
            put(g, dish, P.alignedDish, aligned)
        form = form_for_title(draft.title.text)
        if form:
            g.add((rec, P.personalForm, Literal(label(self.catalog.overlay, form))))
            put(g, rec, P.formEvidence, f"{key}:{draft.title.line}")
            g.add((dish, RDF.type, form))
        props(g, rec, realizesDish=dish, sourceId=key, ingredientListComplete=False,
              listBasis="本次选用的投料及可选标注，清单未核全", plansComplete=False,
              servingUnknown="未核实", difficultyUnknown="未核实", timeUnknown="未核实",
              timeSource="不将步骤时长或估算作为确定总时间")
        src = draft.source
        props(g, rec, P, sourceText=src.text, sourceHash=digest(src.text),
              extractor=draft.extractor, titleLine=draft.title.line)
        if src.url:
            props(g, rec, P, sourceUrl=src.url, fetchedAt=datetime.fromisoformat(src.fetched_at))
        plan = instance(g, P[key + "_plan"], R.EquipmentPlan, planComplete=False,
                        compatible=bool(draft.equipment), prerequisite="仅列原文明示工具，设备适配性未核全")
        props(g, rec, hasEquipmentPlan=plan)
        put(g, plan, P.fitStatus, "unknown")
        for tool in draft.equipment:
            target = self.resolve(R.Equipment, tool.text, tool.line)
            props(g, plan, requiresEquipment=target)
            put(g, plan, P.equipmentEvidence, f"{target}|{key}:{tool.line}|{tool.text}")
        for idx, event in enumerate(draft.ingredients, 1):
            name = event.choice or event.text
            item = self.resolve(R.Ingredient, name, event.line)
            values, unit = quantity(event.amount)
            if unit:
                values["hasUnit"] = self.resolve(R.Unit, unit, event.line)
            usage = self.usage(idx, item, event.line, event.optional, "未区分", values)
            props(g, usage, P, originalTerm=event.text, selectedTerm=name)
        for idx, step in enumerate(draft.steps, 1):
            self.step(idx, step.text, step.line)
        return label(self.catalog.overlay, form) if form else None
