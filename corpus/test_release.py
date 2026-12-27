"""Check the release as published. Never rewrite the installed module in a test."""
import csv
import json
import re
from decimal import Decimal
from shutil import copyfile

import pytest
from rdflib import RDF, URIRef

import corpus
from . import C, HERE, FILES, build, collect
from v13 import checks
from v13.catalog import Catalog, R, digest, label
from v13.build import ALIASES


def rows(path):
    with (HERE/path).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def test_rebuild_and_fail_closed(tmp_path, monkeypatch):
    assert {HERE/name for name in (*FILES, "lock.json", "shapes.ttl")} <= set(checks.RULES)
    for mod in (build, collect, corpus):
        monkeypatch.setattr(mod, "HERE", tmp_path)
    for name in ("recipes.txt", "sources.json"):
        copyfile(HERE/name, tmp_path/name)
    for turn in range(2):
        build.build()
        for name in (*FILES, "lock.json", "bindings.csv", "index.csv"):
            assert (tmp_path/name).read_bytes() == (HERE/name).read_bytes(), (turn,name)
    (tmp_path/"recipes.txt").write_bytes(b"changed")
    with pytest.raises(ValueError, match="摘要不符"):
        Catalog()


def test_graph_and_traceability(edition):
    cat = Catalog()
    g = cat.base + cat.overlay
    assert len(set(cat.base.subjects(RDF.type,R.Recipe))) == 54
    assert len(set(g.subjects(RDF.type, R.Recipe))) == edition.total
    assert len(set(g.objects(None, R.realizesDish))) == (164 if edition.legacy else 396)
    volumes = [("", 114, 1106, "纳入")]
    if not edition.legacy:
        volumes.append(("family/", 232, 1978, "采纳"))
    expected = {}
    for prefix, count, events, conclusion in volumes:
        lock = json.loads((HERE / prefix / "lock.json").read_bytes())
        keys = {x["编号"] for x in rows(prefix + "index.csv")}
        assert len(keys) == count and keys.isdisjoint(expected)
        expected.update(dict.fromkeys(keys, lock["recipes.ttl"]))
        selected = [x for x in rows(prefix + "candidates.csv") if x["结论"] == conclusion]
        assert len(selected) == count
        assert {x["链接"] for x in selected} == {cat.records[k]["url"] for k in keys}
        if prefix:
            for x in selected:
                rec = cat.records[x["食谱编号或说明"]]
                assert (x["来源码"], x["链接"]) == (rec["code"], rec["url"])
        anchors = rows(prefix + "anchors.csv")
        bindings = rows(prefix + "bindings.csv")
        assert len(bindings) == len(anchors) == events
        assert {b["食谱"] for b in bindings} == keys
        check_bindings(cat, g, anchors, bindings, family=bool(prefix))
    assert cat.versions == expected
    check_recipes(cat, g)


def check_bindings(cat, g, anchors, bindings, *, family):
    assert len({(x["食谱"],x["证据行"]) for x in bindings}) == len(bindings)
    for a,b in zip(anchors,bindings,strict=True):
        key,n = b["食谱"],int(b["证据行"])
        if family:
            assert (a["编号"],a["证据行"],a["材料"],a["量"]) == (key,str(n),b["原词"],b["用量"])
            assert a["原位置"] and a["来源码"] == cat.records[key]["code"]
            for field in ("原字段SHA256", "步骤字段SHA256"):
                assert re.fullmatch("[0-9a-f]{64}", a[field])
        else:
            assert (a["编号"],a["摘要行"],a["原词"],a["原量"]) == (key,str(n),b["原词"],b["用量"])
            assert a["上游行或序号"] and a["定位方式"]!="查全段"
            if a["定位方式"]!="食谱卡序号":
                lo,hi = map(int,re.findall(r"\d+",cat.records[key]["locator"])[:2])
                assert all(lo<=int(i)<=hi for i in a["上游行或序号"].split(","))
        u = C[f"{key}u{n-1}"]
        assert (R[key],R.hasIngredientUsage,u) in g
        assert str(g.value(u,R.usageEvidence))==f"{key}:{n}"
        assert g.value(u,R.isOptional).toPython()==(b["可选或替代"]=="True")
        assert str(g.value(u,C.raw))==b["原词"]
        assert g.value(u,R.refersToIngredient,any=False)==URIRef(b["实体"])
        q = g.value(u,R.hasQuantity,any=False)
        assert str(g.value(q,R.quantityKind))==b["类型"]
        assert str(g.value(q,R.rawQuantityText) or "")==b["用量"]
        unit = g.value(q,R.hasUnit,any=False)
        if b["类型"] in ("Exact","Range"):
            assert unit and (unit,RDF.type,R.Unit) in g
            assert label(g,unit)==ALIASES[R.Unit].get(b["单位"],b["单位"])
            numbers = [Decimal(v) for v in re.findall(r"\d+(?:\.\d+)?",b["用量"])]
            preds = [R.amount] if b["类型"]=="Exact" else [R["lower"],R["upper"]]
            assert numbers == [g.value(q,p).toPython() for p in preds]
        else:
            assert unit is None


def check_recipes(cat, g):
    for key in cat.versions:
        r = R[key]
        assert key == 'C'+digest(cat.records[key]["source_path"])[:12]
        assert str(g.value(r,C.url))==cat.records[key]["url"]
        steps = set(g.objects(r,R.hasStep))
        assert {int(g.value(s,R.stepIndex)) for s in steps} == set(range(1,len(steps)+1))
        for s in steps:
            idx = int(g.value(s,R.stepIndex))
            assert (s,RDF.type,R.CookingStep) in g
            parents = set(g.subjects(R.directlyPrecedes,s))
            assert bool(parents)==(idx>1)
            assert parents <= steps and all(int(g.value(p,R.stepIndex))<idx for p in parents)
        for plan in g.objects(r,R.hasEquipmentPlan):
            assert all((tool,RDF.type,R.Equipment) in g for tool in g.objects(plan,R.requiresEquipment))
