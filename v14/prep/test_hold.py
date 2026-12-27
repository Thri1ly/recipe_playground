"""Incremental checks for the mid-review hold."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from rdflib import Graph

from v13.build import Builder
from v13.contract import offline
from v13.store import Entry, UserKB
from .ear import CONFIRM
from .extract import token
from .safety import review
from .schedule import plan_meal
from .test_prep import catalog, meals, change, connect, read, update, KEYS, MEAL


def fixture(steps, name="干木耳", cold=False, independent=False):
    return dict(key="custom", title="外部原谱", form="凉拌" if cold else "",
                uses=[dict(name=name, ingredient="urn:ear", binding="b", usage="urn:u", key="custom",
                           optional=False, evidence=name, title="外部原谱", line=2)],
                steps=[dict(id=str(i), line=i+4, text=text,
                            after=[str(i-1)] if i and not independent else [])
                       for i,text in enumerate(steps)])


def test_pending_cut_exclusion_every_slot(meals):
    excluded = []
    for slot,group in meals.items():
        v = plan_meal(group,{},2,40)
        denied = set(v["blocked"]+v["pending"])
        for g in v["preparation"]:
            assert len(g["parts"]) == len(g["portions"]) == len(g["executable"])
            assert bool(g["id"]) == bool(g["parts"])
            assert g["merged"] == g["executable_merge"] == (len(g["parts"])>1)
            assert not any(p["source"]["key"] in denied for p in g["parts"])
            excluded.extend([slot for e in g["excluded"] if e["key"]!=KEYS[2]])
        assert not any(s["task"] or s["prep"] for s in v["order"] if s["key"] in denied)
    assert len(excluded)>=9 and len(set(excluded))>=6


@pytest.mark.parametrize("soak,result", [
    ("冷水浸泡120分钟","pass"), ("冷水浸泡121分钟","block"),
    ("温水浸泡1小时","pass"), ("温水泡61分钟","block"),
    ("温水泡50至70分钟","block"), ("冷水泡2至3小时","block"),
    ("常温泡一夜","block"), ("常温隔夜泡发","block"),
    ("密封冷藏浸泡25小时","block"), ("密封冷藏浸泡24小时","hold"),
    ("温水浸泡一个半小时","block"), ("温水泡发1小时30分钟","block"),
    ("密封冷藏隔夜浸泡12小时","hold"), ("冷藏泡发5小时","hold"),
    ("浸泡4小时","hold"), ("泡45分钟","pass"), ("泡90分钟","hold"),
    ("温水泡发","hold"), ("常温泡3小时","block")])
def test_soaking(soak,result):
    dish = fixture(["木耳"+soak, "沸水焯2分钟", "再炖15分钟"])
    r=review(dish,{})
    status = "block" if r["issues"] else "hold" if r["holds"] or r["questions"] else "pass"
    assert status==result, r


@pytest.mark.parametrize("steps,valid", [
    (["木耳焯水1至3分钟", "再炖15分钟"],True),
    (["木耳焯水2分钟后炒10分钟"],True),
    (["沸水焯木耳2分钟", "继续煮10至15分钟"],True),
    (["焯胡萝卜2分钟", "木耳炒15分钟"],False),
    (["胡萝卜焯水2分钟再放木耳炖15分钟"],False),
    (["木耳焯2分钟", "胡萝卜炖15分钟"],False),
    (["木耳焯2分钟", "再炖8至15分钟"],False),
    (["木耳焯2分钟", "再炖约15分钟"],False),
    (["木耳焯2分钟", "炒肉片20分钟"],False),
    (["焯2分钟","炖15分钟"],True),
    (["木耳炒15分钟", "木耳焯2分钟"],False),
    (["木耳焯2分钟","加木耳和胡萝卜一起炖15分钟"],True)])
def test_heat(steps,valid):
    r=review(fixture(["木耳冷水浸泡45分钟",*steps]),{})
    assert not r["issues"]
    assert (not r["holds"])==valid, r


def test_independent_and_wrong_object():
    r=review(fixture(["木耳冷水浸泡45分钟","木耳焯2分钟","木耳炖15分钟"], independent=True),{})
    assert r["holds"]
    r=review(fixture(["木耳泡4小时洗切，椒和胡萝卜切丝，焯胡萝卜，葱姜蒜切碎。",
                      "肉用一半生抽和淀粉抓腌15至30分钟。",
                      "热锅油滑肉变白捞出，另油炒葱姜蒜酱，胡萝卜炒20秒，下椒和木耳炒2分钟。"]),{})
    assert r["holds"] and not any(e["action"].startswith("焯") for e in r["ear_evidence"]["b"])


@pytest.mark.parametrize("unsafe",["生吃","免煮","常温浸泡隔夜","温水泡2小时"])
def test_hard_stop_not_confirmable(unsafe):
    r=review(fixture(["木耳"+unsafe,"水沸下木耳煮2分钟","拌匀"],cold=True),{"b":CONFIRM})
    assert r["issues"] and not any(q["kind"]=="熟透" for q in r["questions"])


def test_prepared_and_fresh():
    d=fixture(["沸水焯木耳2分钟","木耳炖15分钟"],name="湿木耳")
    assert review(d,{"b":"鲜木耳"})["issues"]
    ready=review(d,{"b":"已泡发"})
    assert not ready["issues"] and not ready["holds"] and "不重复泡" in ready["reminders"][0]["message"]
    assert review(fixture(["沸水焯木耳2分钟","木耳炖15分钟"],name="鲜木耳"),{})["issues"]
    explicit=review(fixture(["沸水焯木耳2分钟","木耳炖15分钟"],name="已泡发干木耳"),{})
    assert not explicit["issues"] and not explicit["questions"] and not explicit["holds"]


@pytest.mark.parametrize("step",["水沸下木耳煮1至3分钟", "沸水焯木耳60至180秒", "木耳焯水2分钟"])
def test_cold_step_binding(step):
    d=fixture(["木耳用冷水泡45分钟",step,"沥水冷拌"],cold=True)
    first=review(d,{})
    q,=first["questions"]
    assert q["kind"]=="熟透" and q["step"]=="1" and not q["answer"]
    assert review(d,{q["id"]:CONFIRM})["questions"][0]["answer"]==CONFIRM
    d["steps"][1]["id"]="other-step"
    assert not review(d,{q["id"]:CONFIRM})["questions"][0]["answer"]
    d["steps"][1]["text"]="沸水焯木耳30秒"
    assert review(d,{q["id"]:CONFIRM})["holds"]


def test_obsolete_pending_portion(meals):
    group=meals[MEAL]
    denied=plan_meal(group,{},2,None)
    q=next(q for q in denied["questions"] if q["name"]=="羊肉")
    cut=next(a for a in denied["cuts"] if a["name"]=="大葱")
    obsolete=token("cut",cut["cut"],cut["group"],cut["source"]["binding"])
    enabled=plan_meal(group,{q["id"]:"鲜或已解冻"},2,None,[obsolete])
    portion=next(g for g in enabled["preparation"] if g["label"].startswith("大葱"))
    assert portion["id"] and not portion["done"] and obsolete not in portion["portions"]


def test_cut_alias_and_cards(meals):
    v=plan_meal(meals["2026-12-31/晚餐"],{},2,None)
    cuts=[a for a in v["cuts"] if a["line"]==13 and a["source"]["title"]=="清蒸鳜鱼"]
    assert {(a["name"],a["cut"]) for a in cuts} == {("大葱","丝"),("小葱","丝"),("红辣椒","丝")}
    d=fixture(["蒜切末。"],name="蒜")
    d["uses"].append(dict(d["uses"][0],binding="b2",usage="urn:u2"))
    assert len(review(d,{})["cards"])==1


def garlic(v):
    return next(g for g in v["preparation"] if g["label"].startswith("蒜 "))


def test_api_mixed_restart_and_rollback(tmp_path,catalog,monkeypatch):
    db=UserKB(tmp_path)
    private=[]
    for i,(food,step) in enumerate([("鸡肉","鸡肉煮熟"),("羊肉","羊肉煮熟"),
                                    ("干木耳","木耳温水泡2小时后直接生吃"),("银耳","银耳常温泡一夜")]):
        key="U"+str(i)*20
        draft=offline(f"自订调汁菜{i}\n食材：蒜 3瓣、{food} 100克\n步骤：\n1. 蒜切碎，调汁。\n2. {step}。")
        b=Builder(catalog,key,Graph())
        b.build(draft)
        db._append(Entry(key,key,key,draft.model_dump_json(),b.graph.serialize(format="nt")),db.snapshot().revision)
        private.append(key)
    with connect(tmp_path) as c:
        for slot,keys,flag in [("2026-12-28/午餐",private[:1],"待核"),
                               ("2026-12-28/晚餐",private[:2],"待核"),
                               ("2026-12-29/午餐",private[2:],"阻断")]:
            change(c,"batch",slot=slot,keys=keys)
            view=read(c,slot)
            g=garlic(view)
            assert not any([g["id"],g["parts"],g["portions"],g["completed"],g["done"],g["executable_merge"]])
            assert flag in g["note"] and len(g["excluded"])==len(keys)
            update(c,view,422,checks={"0"*64:True})
            if flag=="阻断":
                update(c,view,422,answers={"0"*64:CONFIRM})
        change(c,"batch",slot=MEAL,keys=[KEYS[0],private[0]])
        v=read(c)
        q=v["questions"][0]["id"]
        g=garlic(v)
        assert g["merge_opportunity"] and not g["merged"] and len(g["parts"])==1
        assert g["parts"][0]["source"]["raw"]=="5–8 瓣"
        forged=token("batch",sorted(token("cut","碎","即食",a["source"]["binding"])
                                    for a in v["cuts"] if a["name"]=="蒜"))
        update(c,v,422,checks={forged:True})
        checked=update(c,v,checks={g["id"]:True})
        now=update(c,checked,answers={q:"鲜或已解冻"})
        both=garlic(now)
        assert both["merged"] and not both["done"] and len(both["completed"])==1
        assert len(both["parts"])==2 and both["id"]!=g["id"]
        update(c,now,422,checks={g["id"]:True})
        update(c,now,checks={both["id"]:True})
    with connect(tmp_path) as c:
        v=read(c)
        assert garlic(v)["done"]
        barrier=Barrier(2)
        save=UserKB.save_prep
        def race(*args):
            barrier.wait(timeout=20)
            return save(*args)
        def write(data):
            return c.post("/api/prep",json=dict(slot=MEAL,revision=v["revision"],**data)).status_code
        with monkeypatch.context() as m:
            m.setattr(UserKB,"save_prep",race)
            with ThreadPoolExecutor(2) as pool:
                assert sorted(pool.map(write,[dict(answers={q:None}),dict(checks={both["id"]:True})]))==[200,422]
        view=update(c,read(c),answers={q:None})
        update(c,v,422,checks={both["id"]:True})
        update(c,view,422,checks={both["id"]:True})
        assert not garlic(view)["merged"] and garlic(view)["done"]
        restored=update(c,view,answers={q:"鲜或已解冻"})
        assert not garlic(restored)["done"] and len(garlic(restored)["completed"])==1
