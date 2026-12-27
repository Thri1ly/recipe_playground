"""Independent optional actions, shared instructions, and food-level raw predicates."""
import pytest

from .optional import OMIT, USE
from .safety import review
from .schedule import plan_meal
from .test_optional import recipe


def shared(text, *after):
    d = recipe("鸡胸肉切片。", text, *after)
    d.update(plans=[], form="")
    d["uses"][0].update(name="鸡胸肉", evidence="鸡胸肉 100克")
    for i, step in enumerate(d["steps"]):
        step.update(index=i, parallel=[], key=d["key"], title=d["title"])
    return d


def answers(d, value=OMIT):
    q = next(q for q in review(d,{})["questions"] if q["kind"]=="选用")
    return {q["id"]:value, "c":"鲜或已解冻"}


@pytest.mark.parametrize("text", [
    "若选用木耳，将木耳切丝，无论是否选用都要把肉片煮15分钟至熟透。",
    "若用木耳：将其切丝。无论是否使用，都要把鸡肉煮15分钟！",
    "如果用木耳,切丝;不管选不选,仍要煮15分钟。",
    "若选用木耳；将木耳切丝；不论是否选用木耳，肉片仍需煮15分钟。",
    "如果加木耳切丝无论如何都要煮15分钟",
    "将鸡胸肉煮15分钟。若选用木耳，将木耳切丝。",
    "肉片煮15分钟至熟透，若选用木耳，将木耳切丝。",
    "煮15分钟；若加木耳：切丝。",
    "若选用木耳，将生木耳直接拌匀。无论是否选用，肉片都要煮15分钟。",
])
def test_explicit_shared(text):
    d = shared(text,"装盘。")
    v = plan_meal([d],answers(d),2,10)
    assert not v["blocked"] and not v["pending"]
    first, hot, last = v["order"]
    assert all(s["task"] for s in v["order"])
    assert hot["line"]==5 and hot["after"]==[first["id"]] and last["after"]==[hot["id"]]
    assert hot["original_text"]==text==d["steps"][1]["text"]
    assert "木耳" not in hot["text"] and "煮15分钟" in hot["text"]
    assert hot["phase"]==2 and "通用灶" in hot["devices"]
    assert v["time"]["elapsed_lower_seconds"]==v["time"]["stove_load_seconds"]==900
    assert v["time"]["conflict"]


@pytest.mark.parametrize("text", [
    "若选用木耳，将木耳切丝，再把肉片煮15分钟。",
    "若选用木耳，将木耳切丝并继续煮15分钟。",
    "若选用木耳，将木耳切丝，必须煮15分钟。",
    "若选用木耳切丝，然后把它和肉一起煮15分钟。",
    "若选用木耳，将木耳与鸡肉一起煮15分钟。",
    "若选用木耳，将木耳切丝。再煮15分钟。",
    "若选用木耳，煮15分钟。",
    "若选用木耳，将木耳切丝；若选用香菇则煮15分钟。",
    "若选用木耳，将木耳切丝，无论是否选用都要把木耳和肉煮15分钟。",
    "若选用木耳，将木耳切丝，无论如何可以煮15分钟。",
    "若选用木耳，将木耳切丝，无论是否选用都要把它煮15分钟。",
    "若选用木耳，将木耳切丝，无论是否选用都要将两者煮15分钟。",
    "若选用木耳，将木耳切丝，无论如何都要把耳丝和肉煮15分钟。",
    "若选用配料，将其切丝，再煮15分钟。",
    "若用耳丝，直接拌匀，再煮15分钟。",
])
def test_unclear_stays_visible_but_not_executable(text):
    d = shared(text)
    q = review(d,{})["questions"][0]
    assert OMIT not in q["options"]
    for value in (OMIT, USE, None):
        v = plan_meal([d],answers(d,value),2,None)
        assert v["pending"] and v["holds"]
        assert v["order"][-1]["text"]==text and v["order"][-1]["durations"]
        assert not any(s["task"] or s["done"] for s in v["order"])


@pytest.mark.parametrize("required",["肉片装盘", "冷藏10分钟", "把鸡胸肉切丝"])
def test_required_nonheat(required):
    d = shared(f"若选用木耳，将生木耳直接拌匀，无论选不选都要{required}。")
    v = plan_meal([d],answers(d),2,None)
    assert len(v["order"]) == 2 and v["order"][1]["task"]
    assert v["order"][1]["text"] == "无论选不选都要" + required
    assert not v["issues"] and not v["pending"]


def test_multiple_options_not_collapsed():
    d = shared("若选用木耳，将木耳切丝，无论是否选用都要把肉片煮15分钟。")
    d["uses"].append(dict(d["uses"][1], name="黑木耳",binding="other",usage="urn:other"))
    v = review(d,{})
    choices = [q for q in v["questions"] if q["kind"]=="选用"]
    assert len(choices)==2 and choices[0]["id"]!=choices[1]["id"]
    assert all(OMIT not in q["options"] for q in choices)
    assert v["holds"] and not v["skipped"]


def test_select_danger_then_omit_only_optional_clause():
    d = shared("若选用木耳，将生木耳直接拌匀，无论是否选用都要煮15分钟。")
    chosen = plan_meal([d],answers(d,USE),2,None)
    assert chosen["blocked"] and not any(s["task"] for s in chosen["order"])
    v = plan_meal([d],answers(d),2,None)
    seen = [s["task"] for s in v["order"]]
    assert len(seen)==2 and all(seen)
    changed = plan_meal([d],answers(d,USE),2,None,seen)
    assert not any(s["task"] or s["done"] for s in changed["order"])


@pytest.mark.parametrize("text", ["若选用木耳，将木耳切丝。", "如使用木耳：将生木耳直接拌匀。",
                                  "若选用木耳，将木耳洗净。"])
def test_only_optional_leaf_can_disappear(text):
    d=shared(text)
    v=plan_meal([d],answers(d),2,None)
    assert [s["text"] for s in v["order"]]==["鸡胸肉切片。"]
    assert v["order"][0]["task"]
    d=shared(text,"煮15分钟。")
    assert OMIT not in review(d,{})["questions"][0]["options"]


@pytest.mark.parametrize("other",["黄瓜洗净切片后生吃。","黄瓜切片，直接生食。","生吃黄瓜。"])
def test_cucumber_is_not_wood_ear(other):
    d = recipe(other,"木耳沸水焯2分钟后凉拌。",optional=False)
    v = review(d,{"b":"已泡发"})
    assert not v["issues"] and not v["holds"]
    assert v["questions"][-1]["kind"]=="熟透" and not v["questions"][-1]["answer"]


@pytest.mark.parametrize("text",["黄瓜洗净切片后生吃，木耳也生吃。","黄瓜和木耳直接生食。",
                                 "黄瓜切片后生吃；木耳免煮。","黄瓜切片，生吃木耳。",
                                 "木耳洗净，加入黄瓜一起生吃。","木耳洗净，黄瓜切片，两者生食。"])
def test_raw_ear_stays_blocked(text):
    d=recipe(text,"木耳沸水焯2分钟后凉拌。",optional=False)
    assert review(d,{"b":"已泡发"})["issues"]
