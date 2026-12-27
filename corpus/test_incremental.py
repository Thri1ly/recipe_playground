"""Run a real cold validation, then exercise guarded replay on that exact proof."""
import pytest
from rdflib import Graph, RDF, OWL, Literal
from v13 import checks, incremental
from v13.catalog import P, R, T
from v13.contract import offline
from v13.ingest import Pipeline
from v13.store import UserKB
from v13.extension_guard import partition


def test_incremental_boundary(tmp_path,monkeypatch,edition):
    monkeypatch.setenv("RECIPE_INFERENCE_FAST","1")
    pipe=Pipeline(UserKB(tmp_path))
    calls=[]
    fail=False
    run=checks.run
    def record(*args):
        calls.append(args)
        if fail and "--guarded-extension" in args:
            return "CONSISTENT CLASSIFIED"
        return run(*args)
    monkeypatch.setattr(checks,"run",record)
    old=offline("鲜香番茄汤\n食材：番茄 150克、鸡蛋 2个、盐 2克\n步骤：\n1. 切块。\n2. 加水煮熟。")
    new=offline("家常土豆丝\n食材：土豆 200克、姜 3片、盐 1克\n步骤：\n1. 切丝。\n2. 翻炒至熟。")
    pre=pipe.preview(old)
    assert not any("--guarded-extension" in a for a in calls)
    ok=pipe.preview(new)
    assert ok["checks"]["consistent"] and any("--guarded-extension" in a for a in calls)
    audit=pipe._audit
    assert len(audit.public) == (58403 if edition.legacy else 117494)
    with pytest.raises(TypeError):
        audit.rows[None]=b"tampered"
    rec=P[ok["key"]]
    rules=Graph()
    rules+=audit.shapes
    g=checks.StagingGraph(rules)
    g+=audit.rows.keys()
    g.version=audit.version
    g.previous=audit
    g.separate_classes=True
    step=next(g.objects(rec,R.hasStep))
    usage=next(g.objects(rec,R.hasIngredientUsage))
    # Cardinality, schema, cross-boundary links, identity and cycles are all
    # outside the proof. They must never get the local consistency verdict.
    for triple in [(rec,R.hasStep,P.foreign),(rec,R.hasIngredientUsage,P.otherUsage),
                   (step,R.directlyPrecedes,step),(rec,OWL.sameAs,R.R01),
                   (rec,RDF.type,T.Fish),(rec,R.ingredientListComplete,Literal(True)),
                   (R.R01,R.hasStep,step),(R.R01,RDF.type,T.Fish),
                   (R.hasStep,RDF.type,OWL.DatatypeProperty)]:
        g.add(triple)
        assert not partition(g,audit.public)[1],triple
        g.remove(triple)
    other=next(s for s in g.objects(rec,R.hasStep) if s!=step)
    g.set((step,R.stepIndex,g.value(other,R.stepIndex)))
    with pytest.raises(ValueError,match="SHACL"):
        checks.shacl(g,pipe.catalog.base)
    assert g.guarded and g.focus_count>1
    # Old and new edges both participate in the dependency walk after deletion.
    assert {rec,step,other} <= incremental.impacted(audit.rows,set(audit.rows)-{(rec,R.hasStep,step)})
    # A successful old preview is never authority to commit after a tool error.
    fail=True
    with pytest.raises(ValueError,match="校验结果异常"):
        pipe.preview(old)
    assert pipe._audit is None
    with pytest.raises(ValueError):
        pipe.confirm(old,pre["token"],confirmed=True,accept_new=True)
    assert not pipe.store.snapshot().entries
