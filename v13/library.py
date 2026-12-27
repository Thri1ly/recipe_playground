"""Read models and deterministic intent parser. All explicit conditions are conjunctive."""
import json
import re
from collections import Counter, namedtuple
from functools import cached_property
from typing import Protocol

from rdflib import RDF
import pantry
from v14.estimate import estimate
from pydantic import Field

from .catalog import ROOT, FULL_SHA, P, R, T, Union, label, fast_enabled, digest
from .build import ALIASES
from corpus import C
from .food import ALLERGY_TERMS, families, browse_tags
from .risk import GROUPS, assess, canonical
from .store import Contract, Names

NUTRI = json.loads((ROOT / "v12/out/contributions.json").read_bytes())
FORMS = ["汤羹", "汤面", "粥", "米饭", "蒸蛋羹", "拌面", "饮品", "炒菜", "凉拌", "糕点"]
PHOTO_DIR = ROOT / "v13/static/photos"
PHOTOS = {p.stem for p in PHOTO_DIR.glob("*.webp")}
AI_PHOTOS = {p.stem for p in (PHOTO_DIR / "ai").glob("*.webp")} - PHOTOS
ORDER = "R11 R19 R45 R27 R25 R06 R42 R37 R04 R30 R18 R12 R38 R05 R14 R20 R31 R44 R46 R51 R33".split()


def vegetarian_evidence():
    raw = (ROOT/"v12/out/extended.json").read_bytes()
    if digest(raw) != "fd26ac0af92862e7e714c103c75b1095a86352595a7972a6fcaf80037c011886":
        raise ValueError("原有素食推理证据版本不匹配")
    return {key for key,cls in json.loads(raw)["cq6"] if cls=="VegetarianRecipe"}


VEGETARIAN = vegetarian_evidence()
DEFINITIONS = {"素菜":"仅限有蛋奶素推理证据的食谱，含纯素，可含蛋奶",
               "荤菜":"必选投料含肉、禽、鱼、虾或贝类，含汤和主食",
               "快手":"明确总时长不超过 20 分钟，不采用估时"}


class Conditions(Contract):
    styles: Names = []
    require: Names = []
    avoid: Names = []
    allergens: Names = []
    forms: Names = []
    minutes: int | None = Field(None, gt=0, le=1440)
    unknown: Names = []


class Request(Contract):
    text: str = Field("", max_length=180)
    ingredient: str = Field("", max_length=64)
    form: str = Field("", max_length=32)
    minutes: int | None = Field(None, gt=0, le=1440)
    in_stock: bool = False
    tools_ready: bool = False


class IntentParser(Protocol):
    def __call__(self, text: str, vocabulary: set[str]) -> Conditions: ...


def local_parser(text, vocabulary):
    # Consume complete allergy clauses before looking for positive ingredient words.
    # A malformed clause must never leave behind a requirement for its own allergen.
    text = text.strip()
    if "过敏" not in text:
        return _parse_food(text,vocabulary)
    invalid = Conditions(unknown=["请确认过敏原，例：对花生和牛奶过敏。歧义或不支持的说法请在厨房核对"])
    text = re.sub(r"(?<=过敏)\s+(?=我?想|要|不|忌|避开|我?对)", "；", text)
    text = re.sub(r"\s*([，,])\s*(?=(?:我?对|想|要|不|忌|避开))", "；",text)
    parts = re.split(r"但是|但|不过(?=我?对)|并且|而且|同时|[；;。]|(?<=过敏)[，,、和且]|(?<=过敏)(?=想|要|不)|且", text)
    foods, allergens = [], []
    for part in parts:
        part=part.strip(" ，,。！!")
        if not part:
            continue
        if "过敏" not in part:
            foods.append(part)
            continue
        if re.match(r"^(?:我?想|要|吃|喝|推荐|给我|不吃|不要|忌口)",part) and re.search(r"[，,]",part):
            first,part=re.split(r"[，,]",part,maxsplit=1)
            if "过敏" in first:
                return invalid
            foods.append(first)
        match=re.fullmatch(r"(?:我)?(?:对)?\s*(.+?)\s*(?:都|也)?过敏",part)
        if not match:
            return invalid
        for term in re.split(r"\s*(?:、|和|及|与|，|,|还有)\s*",match[1]):
            target=canonical(term)
            if not term or pantry.norm(term) in pantry.ambiguous() or target not in ALLERGY_TERMS:
                return invalid
            allergens.append(target)
    if not allergens:
        return invalid
    result=_parse_food("，".join(foods),vocabulary)
    result.allergens=sorted(set(allergens))
    if set(result.require)&set(allergens):
        result.unknown.append("必选与过敏条件冲突，请确认")
        result.require=[t for t in result.require if t not in allergens]
    return result


def _parse_food(text, vocabulary):
    aliases = {"肉类":"肉","肉":"肉","鱼类":"鱼", "猪":"猪肉", "牛":"牛肉", "禽":"禽肉", "汤":"汤羹", "羹":"汤羹",
               "鸡":"鸡肉", "青菜":"蔬菜", "虾类":"虾", "番茄":"西红柿", "喝的":"饮品"}
    terms = sorted(vocabulary | ALLERGY_TERMS | set(aliases) | set(FORMS) | set(GROUPS) | set(pantry.ambiguous()),
                   key=lambda v: (-len(v),v))
    rest = re.sub(r"\s+([，、,])",r"\1",text.strip())
    result = Conditions()
    negative = False
    list_negative = False
    while rest:
        if m := re.match(r"[\s，、,。？?！!]+|但是|但|以及|与|及|而且|并且|还要|还想|同时|且|和|也", rest):
            rest = rest[m.end():]
            # Whitespace after a negative prefix or between list members
            # cannot reverse the next ingredient into a positive request.
            if not m[0].strip():
                negative = negative or list_negative
            else:
                negative = negative or (list_negative and m[0].strip() in ("、","和","及","与","以及","，",","))
        elif m := re.match(r"(?:不能吃|不可以吃|不想吃|不要|不吃|不含|忌口|忌|避开|避免|别放|无|去掉|禁食)", rest):
            rest = rest[m.end():]
            negative = True
        elif m := re.match(r"(?:我|今天|晚餐|午餐|晚上|中午|想要|想|要|吃|喝|做|来|点|一碗|一些|有|的|推荐|给我|请|含|个|道|菜谱|以内)", rest):
            if m[0].startswith("想"):
                negative = list_negative = False
            rest = rest[m.end():]
        elif m := re.match(r"(素菜|荤菜|快手)(?:菜)?", rest):
            if negative:
                result.unknown.append("请直接指定需要的类别")
                break
            result.styles.append(m[1])
            rest=rest[m.end():]
        elif m := re.match(r"(\d{1,4})\s*分钟(?:内|以内)?", rest):
            result.minutes = min(result.minutes or 1440,int(m[1]))
            rest = rest[m.end():]
        elif rest.startswith("鱼香"):
            result.unknown.append("鱼香是口味，请到食谱库搜菜名")
            break
        elif word := next((v for v in terms if rest[:len(v)].casefold() == v.casefold()), None):
            item = aliases.get(word, canonical(word))
            if pantry.norm(word) in pantry.ambiguous():
                result.unknown.append(word + " 需要确认具体原料")
            elif negative and item in FORMS:
                result.unknown.append("暂不支持排除形态")
            else:
                destination = result.avoid if negative else result.forms if item in FORMS else result.require
                destination.append(item)
            list_negative = negative
            negative = False
            rest = rest[len(word):]
        else:
            result.unknown.append(rest[:50])
            break
    if "快手" in result.styles:
        result.minutes=min(result.minutes if result.minutes is not None else 20,20)
    if {"素菜","荤菜"} <= set(result.styles):
        result.unknown.append("素菜与荤菜不能同时指定")
    if negative:
        result.unknown.append("请补充忌口")
    return result


Quantity = namedtuple("Quantity", "kind unit amount text original")


def quantity_info(g, node):
    q = g.value(node, R.hasQuantity)
    if not q:
        return Quantity("Unknown", "", None, "用量未知", "用量未知")
    kind = str(g.value(q,R.quantityKind))
    unit = g.value(q,R.hasUnit)
    suffix = label(g,unit) if unit else ""
    amount = g.value(q,R.amount)
    raw = g.value(q,R.rawQuantityText)
    def display(n):
        return re.sub(r"^([+-]?\d+)\.0+$",r"\1",str(n))
    if kind == "Exact":
        text = f"{display(amount)} {suffix}"
    elif kind == "Range":
        text = f"{display(g.value(q,R['lower']))}–{display(g.value(q,R['upper']))} {suffix}"
    else:
        text = "用量未知" if kind == "Unknown" else str(g.value(q,R.description) or raw or "用量未知")
    return Quantity(kind, suffix, amount, text, str(raw or text))


Use = namedtuple("Use", "line usage item name quantity optional")


def line(g, node, field):
    return int(str(g.value(node, field)).split(":")[-1])


class Library:
    def __init__(self, catalog, snapshot):
        self.catalog, self.snapshot = catalog, snapshot
        personal = snapshot.graph()
        self.batches = {}
        self.versions = {k: catalog.versions.get(k, FULL_SHA) for k in catalog.records}
        self.versions.update({e.key: digest(e.payload + e.triples) for e in snapshot.entries})
        self.private = {e.key: json.loads(e.payload) for e in snapshot.entries}
        if self.private.keys() & catalog.records.keys():
            raise ValueError("个人菜标识与发布集冲突")
        ids = [*ORDER, *(i for i in catalog.records if i not in ORDER)]
        if not fast_enabled() or not catalog.private_only(personal):
            self.graph = catalog.base + catalog.overlay + personal
            self.rows = {i:self.project(i) for i in [*self.private, *ids]}
            return
        if not hasattr(catalog, "_public_rows"):
            self.graph = Union(catalog.base, catalog.overlay)
            public = json.dumps({i:self.project(i) for i in ids}, ensure_ascii=False)
            catalog._public_rows = public, self.batches.copy()
        public, batches = catalog._public_rows
        self.batches.update(batches)
        self.graph = Union(catalog.base, catalog.overlay, personal)
        self.rows = {i:self.project(i) for i in self.private}
        self.rows.update(json.loads(public))

    def project(self,key):
        c, g = self.catalog, self.graph
        draft = self.private.get(key)
        rec = P[key] if draft else R[key]
        # Public and personal rows use the same evidence. Only the ordering differs in shopping.
        ingredients, uses = [], []
        for u in g.objects(rec,R.hasIngredientUsage):
            node = g.value(u,R.refersToIngredient)
            name = label(g, node)
            if not draft and c.records[key].get("code"):
                # Keep a prepared spoon measure attached to the cut ingredient.
                raw = str(g.value(u, C.raw))
                if raw in ("姜末", "蒜末", "蒜蓉"):
                    name = raw
            uses.append(Use(line(g,u,R.usageEvidence), u, node, name,
                            quantity_info(g,u), bool(g.value(u,R.isOptional))))
        uses.sort(key=lambda x:(x.line,len(x.usage),x.usage))
        for ln, u, node, name, info, optional in uses:
            types = set(g.objects(node, RDF.type))
            raw = g.value(u, C.raw if not draft else P.originalTerm)
            groups = families(name) | families(str(raw)) | {tag for tag, cls in GROUPS.items() if cls in types}
            if types.intersection((T.Vegetable, T.Grain, T.Aromatic, T.Fruit)):
                groups.add("植物")
            if groups & {"牛肉","猪肉","禽肉","羊肉"}:
                groups.add("肉")
            entry = pantry.lookup(name)
            ingredients.append(dict(name=name, amount=info.text, groups=sorted(groups),
                                    aliases=pantry.words(entry) if entry else [],
                                    optional=optional, line=ln))
        plans = []
        for plan in sorted(g.objects(rec,R.hasEquipmentPlan)):
            if not g.value(plan,R.compatible):
                continue
            plans.append(dict(names=sorted(label(g,n) for n in g.objects(plan,R.requiresEquipment)),
                              complete=bool(g.value(plan,R.planComplete))))
        cls, refs = c.forms.get(key,(None,[]))
        form = str(g.value(rec,P.personalForm) or "") if draft else label(c.overlay,cls) if cls else ""
        if draft and form:
            refs = [draft["title"]["line"]]
        minutes = g.value(rec,R.totalTimeMinutes)
        approx = g.value(rec,R.estimatedTimeMinutes)
        nut = estimate(ingredients) if key in c.versions else NUTRI.get(key)
        self.batches[key] = tuple(uses), nut or {}
        nutrition = nut and {k:nut[k] for k in ("covered","total","status","subtotal")}
        row = dict(key=key, title=label(g,rec), supplement=key in c.versions, private=bool(draft), form=form, form_lines=refs,
                    ingredients=ingredients, plans=plans, minutes=float(minutes) if minutes else None,
                    estimate=float(approx) if approx else None, time_ref=str(g.value(rec,R.timeSource)),
                    complete=bool(g.value(rec,R.ingredientListComplete)), nutrition=nutrition,
                    photo=key in PHOTOS or key in AI_PHOTOS, ai_photo=key in AI_PHOTOS,
                    derived=bool(g.value(rec,P.derivedFrom)))
        # Kneaded wrappers with a filling belong with staples, even when the
        # second filling is seafood. Require both flour and actual step evidence.
        if any(i["name"]=="面粉" and not i["optional"] for i in ingredients):
            steps = "".join(str(g.value(step,R.stepText)) for step in g.objects(rec,R.hasStep))
            row["wrapped"] = "擀" in steps and "包入" in steps
        if not draft and c.records[key].get("code"):
            row["preparation"] = c.records[key]["category"]
        return dict(**row, **browse_tags(row))

    @cached_property
    def foods(self):
        return {k: {canonical(i["name"]) for i in row["ingredients"] if not i["optional"]}
                for k, row in self.rows.items()}

    def steps(self, rec):
        return sorted(self.graph.objects(rec, R.hasStep), key=lambda s: int(self.graph.value(s, R.stepIndex)))

    def lines(self, key):
        if key in self.private:
            return self.private[key]["source"]["text"].splitlines()
        return list(self.catalog.sources[key])

    def detail(self, key, kitchen):
        row = self.rows[key]
        g = self.graph
        draft = self.private.get(key)
        rec = P[key] if draft else R[key]
        source = draft["source"] if draft else dict(self.catalog.records[key])
        derivation = g.value(rec, P.derivation)
        lineage = json.loads(str(derivation)) if derivation else None
        if lineage:
            version = self.versions.get(lineage["base"])
            lineage["state"] = "底菜已删除或替换" if not version else (
                "底菜版本一致" if version == lineage["version"] else "底菜版本已变化")
        return dict(**row, revision=self.snapshot.revision, draft=draft, source=source, lineage=lineage,
                    lines=self.lines(key), steps=[dict(text=str(g.value(s,R.stepText)),line=line(g,s,R.stepEvidence))
                                        for s in self.steps(rec)], **assess(g,rec,kitchen))

    def recommend(self, query, kitchen, parser: IntentParser = local_parser):
        vocabulary = {term for row in self.rows.values() for x in row["ingredients"]
                      for term in [x["name"], *x["aliases"]]}
        intent = parser(query.text, vocabulary)
        if query.ingredient:
            intent.require.append(canonical(query.ingredient))
        if query.form:
            intent.forms.append(query.form)
        if query.minutes:
            intent.minutes = min(intent.minutes or query.minutes,query.minutes)
        required = set(intent.require)
        stock = {canonical(i) for i in kitchen.ingredients} if kitchen.enabled else set()
        tools = {ALIASES[R.Equipment].get(i,i) for i in kitchen.equipment} if kitchen.enabled else set()
        results, excluded = [], Counter()
        incomplete = 0
        for key,row in self.rows.items():
            items = row["ingredients"]
            hits = [x for x in items if not x["optional"]]
            terms = self.foods[key] | {t for x in hits for t in x["groups"]}
            if intent.unknown or not required <= terms or any(f!=row["form"] for f in intent.forms):
                excluded["食材或形态不符"] += 1
                continue
            if "素菜" in intent.styles and (key not in VEGETARIAN or row["private"] or not row["complete"]):
                excluded["无蛋奶素证据"] += 1
                continue
            if "荤菜" in intent.styles and not terms.intersection({"肉","鱼","虾","贝类","禽肉"}):
                excluded["未见必选荤料"] += 1
                continue
            if intent.minutes is not None and (not row["minutes"] or row["minutes"]>intent.minutes):
                excluded["耗时超限或缺少明确总时长"] += 1
                continue
            rec = P[key] if row["private"] else R[key]
            checks = assess(self.graph,rec,kitchen,intent.avoid,intent.allergens)
            effective = checks["personal_override" if kitchen.enabled else "public_conservative"]
            if effective["status"] in ("冲突","未知"):
                excluded["忌口或过敏原" + effective["status"]] += 1
                incomplete += int(effective["status"]=="未知" and not row["complete"])
                continue
            missing = sorted({x["name"] for x in hits if canonical(x["name"]) not in stock})
            choices = [(sorted(set(p["names"])-tools), p["complete"]) for p in row["plans"]]
            needed, ready = min(choices or [([],False)],key=lambda p:(not p[1],len(p[0])))
            if query.in_stock and (missing or not row["complete"] or not stock):
                excluded["缺料或投料未知"] += 1
                continue
            if query.tools_ready and (needed or not ready or not tools):
                excluded["厨具不足或方案未知"] += 1
                continue
            reasons = [f'{x["name"]} L{x["line"]}' for x in hits if required.intersection([canonical(x["name"]),*x["groups"]])]
            if intent.forms:
                reasons.append(row["form"]+" L"+",".join(map(str,row["form_lines"])))
            if intent.minutes:
                reasons.append(f'{row["minutes"]:g} 分钟')
            if stock:
                reasons.append(f"现有 {len(self.foods[key] & stock)} 种")
            results.append(dict(key=key,reasons=reasons,missing=missing if stock else None,
                                tools=needed if tools else None, plan_complete=ready, **checks))
        if stock or tools:
            results.sort(key=lambda r:(len(r["missing"] or []),len(r["tools"] or [])))
        return dict(intent=intent.model_dump(), results=results, excluded=excluded, profile=kitchen.enabled,
                    incomplete=incomplete, definitions={k:DEFINITIONS[k] for k in intent.styles})
