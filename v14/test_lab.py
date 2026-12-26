"""Real reasoning for the independent graph. Inject validators only for race tests."""
from copy import deepcopy
import pytest
from rdflib import RDF, OWL
from pydantic import ValidationError

from v13 import checks
from v13.catalog import Catalog, P, R, FULL_SHA
from v13.ingest import Pipeline
from v13.library import Library
from v13.store import Kitchen, UserKB, Snapshot
from .lab import FLAVOR, F, Query, Trial, Confirm, inspect, matches, val, experiment
from .seed_beef import beef


@pytest.fixture(scope="module")
def lib():
    return Library(Catalog(), Snapshot())


def test_module():
    report = checks.reason(FLAVOR)
    print(report)
    assert report["DL"] and report["consistent"] and not report["unsatisfiable"]
    assert not list(FLAVOR.triples((None, OWL.imports, None)))
    for pair in FLAVOR.subjects(RDF.type, F.Pair):
        side, method, flavor = val(pair,F.side),val(pair,F.uses),val(pair,F.supports)
        assert (side,F.hasFlavor,flavor) in FLAVOR and (side,F.suitableFor,method) in FLAVOR
        assert str(val(val(pair,F.cites),F.url)).startswith("https://")
        assert val(pair,F.note) and val(pair,F.trial) and val(pair,F.action)


@pytest.mark.parametrize("base,goal,expected",[
    ("R09","增甜",["蜂蜜","白砂糖"]), ("R09","去腥",["姜","柠檬"]),
    ("R09","解腻",["柠檬"]), ("R03","增甜",["蜂蜜","白砂糖"]), ("R04","去腥",[])])
def test_matches(lib,base,goal,expected):
    data=inspect(lib,Kitchen(),Query(base=base,goal=goal))
    assert [x["name"] for x in data["options"]]==expected
    assert all(x["main_line"] and x["method_line"] and x["url"] for x in data["options"])


def test_no_title_guess_or_duplicate(lib):
    d=deepcopy(lib.detail("R09",Kitchen()))
    d["title"]="胡萝卜牛肉汤"
    d["steps"]=[dict(text="切块，不要烤制",line=4)]
    assert not list(matches(d,"增甜"))
    d["steps"]=[dict(text="炖至酥软",line=4)]
    assert not list(matches(d,"增甜"))
    d["ingredients"][0]["name"]="牛腩"
    assert [x["name"] for x in matches(d,"增甜")]==["胡萝卜","白萝卜"]
    d["ingredients"].append(dict(name="胡萝卜",optional=False,line=2))
    assert [x["name"] for x in matches(d,"增甜")]==["白萝卜"]


def test_both_tracks_and_unknowns(lib):
    q=Query(base="R09",goal="增甜")
    profile=Kitchen(avoid=["花生"],absent={"酱油":["花生"],"料酒":["花生"]})
    data=inspect(lib,profile,q)
    assert data["public_conservative"]["status"]=="未知"
    assert data["personal_override"]["status"]=="通过"
    assert not data["options"] and data["rejected"]  # new recipe list is unverified
    for k in [Kitchen(avoid=["蜂蜜"]), Kitchen(enabled=False,allergens=["蜂蜜"])]:
        result=inspect(lib,k,q)
        assert not result["options"] and result["rejected"][0]["public_conservative"]["status"]=="冲突"
    for setting in [dict(minutes=1440),dict(tools_ready=True)]:
        result=inspect(lib,Kitchen(equipment=["烤盘","烤箱","碗"]),Query.model_validate({**q.model_dump(),**setting}))
        assert not result["options"] and result["errors"]


def proposal(lib, base, pair="P04"):
    q=Query(base=base,goal="增甜")
    data=inspect(lib,Kitchen(),q)
    return Trial(**q.model_dump(),context=data["context"],pair=pair,title="家常试作",amount="8g",before=2)


@pytest.fixture
def pipeline(lib, tmp_path, monkeypatch):
    monkeypatch.setattr(checks, "runtime_version", lambda: "tools")
    monkeypatch.setattr(checks, "check", lambda graph, *a, **k: dict(
        SHACL=True, DL=True, consistent=True, unsatisfiable=[], triples=len(graph)))
    return Pipeline(UserKB(tmp_path),lib.catalog)


def call(p, trial, mode):
    return experiment(p,Library(p.catalog,p.store.snapshot()),p.store.kitchen(),trial,mode)


def confirmation(p, t):
    preview=call(p,t,"preview")
    return Confirm(**t.model_dump(),token=preview["token"],accept_new=True,confirmed=True)


def test_public_derived_and_duplicate(lib,pipeline):
    t=proposal(lib,"R09")
    c=confirmation(pipeline,t)
    result=call(pipeline,c,"confirm")
    snap=pipeline.store.snapshot()
    key=result["saved"]
    assert (P[key],P.derivedFrom,R.R09) in snap.graph()
    assert str(snap.graph().value(P[key],P.baseVersion))==FULL_SHA
    d=Library(lib.catalog,snap).detail(key,Kitchen())
    assert not d["minutes"] and not d["nutrition"] and "用户编辑" in d["steps"][1]["text"]
    assert d["lineage"]["evidence"]["32"]==lib.catalog.sources["R09"][31]
    with pytest.raises(ValueError,match="重复"):
        call(pipeline,proposal(Library(lib.catalog,snap),"R09"),"preview")
    with pytest.raises(ValueError,match="历史版本"):
        pipeline.preview(beef(),replace=key,revision=snap.revision)
    assert pipeline.store.snapshot()==snap


def test_profile_race_and_failed_validation(lib,pipeline,monkeypatch):
    monkeypatch.setenv("RECIPE_INFERENCE_FAST", "0")
    original = checks.check
    mode = "preview"
    def interrupt(*args, **kw):
        if mode == "fail":
            raise ValueError("校验失败")
        if mode == "change":
            pipeline.store.save_kitchen(Kitchen(avoid=["蜂蜜"]))
        return original(*args, **kw)
    monkeypatch.setattr(checks, "check", interrupt)
    c=confirmation(pipeline,proposal(lib,"R09"))
    mode = "fail"
    with pytest.raises(ValueError,match="校验失败"):
        call(pipeline,c,"confirm")
    mode = "preview"
    c=confirmation(pipeline,proposal(lib,"R09"))
    mode = "change"
    with pytest.raises(ValueError,match="变化"):
        call(pipeline,c,"confirm")
    assert not pipeline.store.snapshot().entries
    with pytest.raises(ValueError,match="变化"):
        call(pipeline,c,"confirm")


def test_deleted_base(pipeline):
    d=beef()
    token=pipeline.preview(d)["token"]
    key=pipeline.confirm(d,token,confirmed=True,accept_new=True)["saved"]
    snap=pipeline.store.snapshot()
    t=proposal(Library(pipeline.catalog,snap),key,"P01")
    c=confirmation(pipeline,t)
    pipeline.store.remove(key,snap.revision)
    with pytest.raises(ValueError,match="删除"):
        call(pipeline,c,"confirm")
    assert not pipeline.store.snapshot().entries


def test_changed_base_and_retained_evidence(pipeline):
    d=beef()
    db=pipeline.store
    key=pipeline.confirm(d,pipeline.preview(d)["token"],confirmed=True,accept_new=True)["saved"]
    snap=db.snapshot()
    c=confirmation(pipeline,proposal(Library(pipeline.catalog,snap),key,"P01"))
    # Same source and key, different extraction. The version, not just the key, must be checked.
    d.ingredients[0].amount=None
    change=dict(replace=key,revision=snap.revision)
    preview=pipeline.preview(d,**change)
    pipeline.confirm(d,preview["token"],confirmed=True,accept_new=True,**change)
    with pytest.raises(ValueError,match="变化"):
        call(pipeline,c,"confirm")
    t=proposal(Library(pipeline.catalog,db.snapshot()),key,"P01")
    derived=call(pipeline,confirmation(pipeline,t),"confirm")["saved"]
    db.remove(key,db.snapshot().revision)
    detail=Library(pipeline.catalog,db.snapshot()).detail(derived,Kitchen())
    assert "删除" in detail["lineage"]["state"]
    assert "牛肉" in detail["lineage"]["evidence"]["2"]
    assert not detail["nutrition"] and not detail["minutes"]


def test_draft_cannot_smuggle_edits(lib,pipeline):
    t=proposal(lib,"R03","P09")
    for edit in [dict(amount="5g 加花生"),dict(preparation="加入花生"),dict(steps=["加花生"])]:
        with pytest.raises(ValidationError):
            Trial.model_validate({**t.model_dump(),**edit})
    for edit in [dict(pair="P02"),dict(before=99),dict(tools_ready=True)]:
        with pytest.raises(ValueError):
            call(pipeline,t.model_copy(update=edit),"draft")
    raw=call(pipeline,t,"draft")["draft"]
    with pytest.raises(ValueError,match="实验室"):
        pipeline.preview(raw)
    assert not pipeline.store.file.exists()
