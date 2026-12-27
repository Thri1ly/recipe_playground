"""Check the current preview boundary with actual OWL, SHACL and private drafts."""
from rdflib import Graph, Literal, OWL, RDF
import pytest

from v13 import checks, incremental
from v13.catalog import R, T, P, Catalog, ROOT
from v13.contract import offline
from v13.extension_guard import partition
from v13.ingest import Pipeline
from v13.store import UserKB
from v13.build import Builder


def test_current_guard_and_stale_confirmation(tmp_path, monkeypatch):
    monkeypatch.setenv("RECIPE_INFERENCE_FAST", "1")
    pipeline = Pipeline(UserKB(tmp_path))
    calls = []
    reject = False
    original = checks.run

    def record(*args):
        guarded = "--guarded-extension" in args
        calls.append(guarded)
        if reject and guarded:
            return "CONSISTENT CLASSIFIED"
        return original(*args)

    monkeypatch.setattr(checks, "run", record)
    drafts = [offline(f"校验试作{i}号\n食材：{food}、盐 2克\n步骤：\n1. 切片。\n2. 煮熟。")
              for i, food in enumerate(("土豆 150克", "番茄 2个"))]
    first = pipeline.preview(drafts[0])
    assert not any(calls) and first["checks"]["consistent"]
    second = pipeline.preview(drafts[1])
    assert any(calls) and second["checks"]["consistent"]
    audit = pipeline._audit
    assert len(audit.public) == 117370
    with pytest.raises(TypeError):
        audit.rows[None] = b"changed"
    rules = Graph()
    rules += audit.shapes
    g = checks.StagingGraph(rules)
    g += audit.rows.keys()
    g.version, g.previous, g.separate_classes = audit.version, audit, True
    rec = P[second["key"]]
    step, other = list(g.objects(rec, R.hasStep))
    for triple in [(rec, R.hasStep, P.foreign), (rec, R.hasIngredientUsage, P.other),
                   (step, R.directlyPrecedes, step), (rec, OWL.sameAs, R.R01),
                   (rec, RDF.type, T.Fish), (rec, R.ingredientListComplete, Literal(True)),
                   (R.R01, R.hasStep, step), (R.R01, RDF.type, T.Fish),
                   (R.hasStep, RDF.type, OWL.DatatypeProperty)]:
        g.add(triple)
        assert not partition(g, audit.public)[1]
        g.remove(triple)
    g.set((step, R.stepIndex, g.value(other, R.stepIndex)))
    with pytest.raises(ValueError, match="SHACL"):
        checks.shacl(g, pipeline.catalog.base)
    assert g.guarded and g.focus_count > 1
    assert {rec, step, other} <= incremental.impacted(audit.rows, set(audit.rows)-{(rec, R.hasStep, step)})
    reject = True
    with pytest.raises(ValueError, match="校验结果异常"):
        pipeline.preview(drafts[0])
    assert pipeline._audit is None
    with pytest.raises(ValueError):
        pipeline.confirm(drafts[0], first["token"], confirmed=True, accept_new=True)
    assert not pipeline.store.snapshot().entries


def test_full_negative_controls():
    c = Catalog()
    graph = c.base + c.overlay + Graph().parse(ROOT / "v13/personal.ttl")
    probes = [("煎鲫鱼", "鲫鱼"), ("鱼香肉丝", "猪肉"), ("鱼片粥", "鱼片"),
              ("鱼片汤面", "鱼片"), ("鲜虾汤", "虾仁"), ("贝壳汤", "扇贝"),
              ("麻辣减脂荞麦面", "鲈鱼"), ("西红柿鸡蛋汤", "西红柿、鸡蛋"), ("烤鱼", "鲈鱼")]
    ids = []
    for i, (title, items) in enumerate(probes):
        key = f"U{i:020x}"
        ids.append(str(P[key]))
        builder = Builder(c, key, Graph())
        builder.build(offline(f"{title}\n食材：{items}\n步骤：\n1. 处理食材。"))
        assert not set(builder.graph.subjects()).intersection(c.base.subjects())
        graph += builder.graph
    result = checks.check(graph, c.base, realize=True)
    checks.require_complete(result, len(graph), True)
    expected = {"昂刺鱼豆腐汤","鲫鱼豆腐汤","宋嫂鱼羹","奶白鱼汤","白菜豆腐鱼头汤"}
    assert set(result["FishSoupRecipe"]) == {str(R[k]) for k,r in c.records.items() if r["title"] in expected}
    assert {ids[0], ids[8], str(R.R19)} <= set(result["FishRecipe"])
    assert ids[1] not in result["FishRecipe"] and ids[8] not in result["SoupRecipe"]
    assert str(R.R16) in result["SoupRecipe"]
