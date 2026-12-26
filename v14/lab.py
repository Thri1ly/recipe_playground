"""Read-only pairing graph, bounded edits and version-bound derived recipes."""
import json
import re
from typing import Literal

from pydantic import Field
from rdflib import Graph, Namespace, RDF, RDFS
from rdflib.graph import ReadOnlyGraphAggregate

from v13.build import Builder
from v13.catalog import ROOT, R, P, FULL_SHA, digest
from v13.contract import Draft, clean_step
from v13.risk import assess, canonical
from v13.store import Contract, Name

F = Namespace("http://example.org/ontology/recipe/flavor#")
PATH = ROOT / "ontology/recipe_flavor_psv.ttl"
FLAVOR = Graph().parse(PATH)
VERSION = digest(PATH.read_bytes())
GOALS = Literal["增甜", "去腥", "解腻"]


class Criteria(Contract):
    goal: GOALS
    tools_ready: bool = False
    minutes: int | None = Field(None, ge=1, le=1440)


class Query(Criteria):
    base: Name


class Trial(Query):
    context: str = Field(pattern="^[0-9a-f]{64}$")
    pair: Name
    title: Name
    amount: str = Field(pattern=r"^(?:[1-9][0-9]{0,3}(?:\.[0-9]{1,2})?|0\.[0-9]?[1-9])(?:g|克|ml|毫升|片|块|个)$|^(?:少许|适量)$")
    before: int = Field(ge=1, le=100)
    preparation: Literal["按建议", "切片加入", "切块加入", "拌匀加入"] = "按建议"


class Confirm(Trial):
    token: str = Field(pattern="^[0-9a-f]{64}$")
    confirmed: bool
    accept_new: bool = False


def val(node, prop):
    return FLAVOR.value(node, prop, any=False)


def terms(node):
    return {str(t) for t in FLAVOR.objects(node, F["term"])}


def matches(d, goal):
    # An explicit ordering heuristic, never infer a main ingredient from a title.
    main = next((x for x in d["ingredients"] if not x["optional"] and
                 x["name"] not in {"水", "盐", "油", "食用油", "清水"}), None)
    if not main:
        return
    used = {canonical(x["name"]) for x in d["ingredients"]}
    for pair in sorted(FLAVOR.subjects(RDF.type, F.Pair)):
        food, side = val(pair, F.main), val(pair, F.side)
        method, flavor, src = val(pair, F.uses), val(pair, F.supports), val(pair, F.cites)
        name = str(val(side, RDFS.label))
        if (main["name"] not in terms(food) or canonical(name) in used
                or str(val(flavor, F.goal)) != goal or (side, F.hasFlavor, flavor) not in FLAVOR
                or (side, F.suitableFor, method) not in FLAVOR):
            continue
        hits = [(n, s) for n, s in enumerate(d["steps"], 1)
                if any(t in s["text"] for t in terms(method))
                and not re.search("不[要用可必需]?|无需|禁止|避免|别", s["text"])]
        if not hits:
            continue
        before, step = hits[0]
        # Some suggestions belong in preparation, before the heat step.
        action = str(val(pair, F.action))
        if "腌" in action:
            before = next((i for i, s in enumerate(d["steps"], 1) if "腌" in s["text"]), 1)
        elif "预处理" in action:
            before = 1
        yield dict(pair=str(pair).split("#")[-1], name=name, main=main["name"], main_line=main["line"],
                   method=str(val(method, RDFS.label)), method_line=step["line"], flavor=str(val(flavor, RDFS.label)),
                   why=str(val(pair, F.note)), source=str(val(src, RDFS.label)), url=str(val(src, F.url)),
                   amount=str(val(pair, F.trial)), action=action, before=before)


def compose(d, choice, title, amount, before, preparation):
    if before > len(d["steps"]):
        raise ValueError("指定步骤不存在")
    lines = ["【实验室改良稿】行号仅指本稿，底菜证据另列。", title]
    ingredients, steps = [], []
    for x in d["ingredients"]:
        raw = x["amount"].replace("–", "-") if x["amount"] != "用量未知" else None
        if raw and (len(raw) > 64 or re.search(r"[\x00-\x1f<>]", raw)):
            raw = None
        lines.append("底菜投料 · " + x["name"] + (" " + raw if raw else "") + (" （可选）" if x["optional"] else ""))
        ingredients.append(dict(text=x["name"], amount=raw, optional=x["optional"], line=len(lines)))
    edited = (before, amount, preparation) != (choice["before"], choice["amount"], "按建议")
    status = "用户编辑" if edited else "实验建议"
    name = choice["name"]
    lines.append(f"{status} · {name} {amount}")
    ingredients.append(dict(text=name, line=len(lines), amount=amount))
    action = choice["action"] if preparation == "按建议" else preparation
    for i, s in enumerate(d["steps"], 1):
        if i == before:
            lines.append(f"{status} · {name} {amount}，{action}。")
            steps.append(dict(text=lines[-1], line=len(lines)))
        lines.append("底菜步骤 · " + clean_step(s["text"]))
        steps.append(dict(text=lines[-1], line=len(lines)))
    return Draft.model_validate(dict(extractor="manual", source=dict(text="\n".join(lines)),
                                     title=dict(line=2, text=title), ingredients=ingredients, steps=steps))


def blocked(checks, kitchen):
    effective = checks["personal_override" if kitchen.enabled else "public_conservative"]
    if effective["status"] in ("冲突", "未知"):
        return [effective["status"] + " · " + s for s in (effective["hits"] or effective["unknown"])[:3]]
    return []


def inspect(lib, kitchen, query):
    if query.base not in lib.rows:
        raise ValueError("底菜已删除或替换，请重选")
    d = lib.detail(query.base, kitchen)
    query_data = {k: getattr(query, k) for k in Query.model_fields}
    version = next((digest(e.payload + e.triples) for e in lib.snapshot.entries if e.key == query.base), lib.catalog.versions.get(query.base, FULL_SHA))
    context = digest(json.dumps([VERSION, version, lib.snapshot.revision, kitchen.model_dump(), query_data], sort_keys=True))
    if isinstance(query, Trial) and query.context != context:
        raise ValueError("底菜、食谱库、厨房或条件已变化，请重新选配")
    base_errors = blocked(d, kitchen)
    # The trial is a new recipe. Neither tool compatibility nor elapsed time has been verified.
    if query.minutes is not None:
        base_errors.append("改良稿总时长未知，无法核实上限")
    if query.tools_ready:
        base_errors.append("改良稿厨具方案未核全")
    options, rejected = [], []
    for choice in matches(d, query.goal):
        choice["title"] = (choice["name"] + "·" + d["title"])[:64]
        chosen = isinstance(query, Trial) and query.pair == choice["pair"]
        draft = compose(d, choice, query.title if chosen else choice["title"],
                        query.amount if chosen else choice["amount"], query.before if chosen else choice["before"],
                        query.preparation if chosen else "按建议")
        key = "U" + digest(draft.source.text)[:20]
        builder = Builder(lib.catalog, key, lib.graph)
        builder.build(draft)
        graph = ReadOnlyGraphAggregate([builder.graph, lib.graph])
        checks = assess(graph, P[key], kitchen)
        errors = blocked(checks, kitchen)
        info = dict(**choice, **checks, errors=errors)
        (rejected if errors or base_errors else options).append(info)
    return dict(context=context, version=version, options=options, rejected=rejected, errors=base_errors,
                title=d["title"], steps=d["steps"], ingredients=d["ingredients"], profile=kitchen.enabled,
                public_conservative=d["public_conservative"], personal_override=d["personal_override"])


def availability(lib, kitchen, criteria):
    """Index using exactly the same admissibility checks as the individual trial."""
    index = {}
    for key in lib.rows:
        record = inspect(lib,kitchen,Query(base=key,**criteria.model_dump()))
        index[key] = ("可试搭配" if record["options"] else
                      "条件受限" if record["errors"] or record["rejected"] else "暂无依据")
    return index


def experiment(pipeline, lib, kitchen, query, mode):
    result = inspect(lib, kitchen, query)
    if mode == "options":
        return result
    candidate = next((c for c in result["options"] if c["pair"] == query.pair), None)
    if not candidate:
        raise ValueError("底菜或辅料未通过核查，或没有匹配证据")
    d = lib.detail(query.base, kitchen)
    draft = compose(d, candidate, query.title, query.amount, query.before, query.preparation)
    source = d["source"]
    refs = {str(x["line"]): d["lines"][x["line"]-1] for x in [*d["ingredients"], *d["steps"]]}
    lineage = dict(base=query.base, version=result["version"], title=d["title"], goal=query.goal,
                   source=source.get("url") or source.get("source_path") or "本地记录",
                   evidence=refs, context=query.context, pair=query.pair, url=candidate["url"],
                   why=candidate["why"], name=candidate["name"], before=query.before,
                   suggested=candidate["amount"], amount=query.amount, preparation=query.preparation)
    if mode == "draft":
        return dict(draft=draft, lineage=lineage)
    saving = mode == "confirm"
    if saving and (not isinstance(query, Confirm) or not query.confirmed):
        raise ValueError("需要显式确认")

    def recheck(profile):
        # Pipeline has verified that lib.snapshot still equals the locked database.
        fresh = inspect(lib, profile, query)
        if candidate not in fresh["options"]:
            raise ValueError("底菜或辅料未通过核查，请重新预览")

    response = pipeline._stage(draft, query.token if saving else None, derivation=lineage,
                               revision=lib.snapshot.revision, accept_new=saving and query.accept_new,
                               lab_context=(lib.snapshot, kitchen, recheck))
    return response if saving else dict(**response, lineage=lineage)
