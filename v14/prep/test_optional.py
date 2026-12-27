"""Regression cases from the independent review, with local polarity controls."""
import pytest

from .optional import OMIT, USE
from .safety import review
from .test_hold import fixture


def recipe(*steps,optional=True,name="木耳"):
    d=fixture(steps,name=name,cold=True)
    ear=d["uses"][0]
    ear["optional"]=optional
    d["uses"].insert(0,dict(ear,binding="c",usage="urn:c",name="黄瓜",evidence="黄瓜",optional=False))
    return d


@pytest.mark.parametrize("warning",[
    "切勿生食","不可生吃","不要直接凉拌","严禁生食","禁止直接拌匀","不能生食或生吃",
    "切勿将生木耳直接拌匀","不建议直接凉拌","避免生食","不要免煮","切勿仅焯2分钟",
    "切勿只煮2分钟","不要焯水2分钟，禁止炒10分钟","禁止生食或直接生拌",
    "切勿生食（木耳应焯2分钟，再炒10分钟）","切勿生食，提示：木耳焯水2分钟，再炒10分钟"])
def test_warnings_never_count_as_heat(warning):
    d=recipe("木耳洗净，"+warning+"。",optional=False)
    v=review(d,{"b":"已泡发"})
    assert v["holds"] and not v["issues"] and not v["ear_evidence"]["b"], v


@pytest.mark.parametrize("bad",[
    "切勿生食，但将生木耳直接拌匀。","禁止生吃。木耳洗净后直接凉拌。",
    "切勿生食但可生吃","不要生吃，之后免煮","切勿直接凉拌；将生木耳拌匀。",
    "切勿只焯2分钟，生木耳直接拌匀。","木耳焯水2分钟，再加入生木耳直接拌匀。",
    "木耳不要生吃，但木耳常温浸泡隔夜。","木耳洗净，不用煮，直接拌匀。",
    "切勿生食（木耳应焯2分钟，再炒10分钟），但可将生木耳直接拌匀。","不要忘记将生木耳直接拌匀。"])
def test_later_danger_wins(bad):
    d=recipe("木耳洗净",bad,optional=False)
    assert review(d,{"b":"已泡发"})["issues"]


def test_warning_plus_actual_heat():
    d=recipe("木耳切勿生食。","木耳沸水焯2分钟。","凉拌。",optional=False)
    v=review(d,{"b":"已泡发"})
    assert not v["issues"] and not v["holds"]
    assert [q["kind"] for q in v["questions"]]==["初态","熟透"]


def test_heat_not_retroactive():
    d=recipe("木耳直接凉拌。","木耳沸水焯2分钟。","木耳再炒10分钟。",optional=False)
    assert review(d,{"b":"已泡发"})["issues"]
    d=recipe("木耳洗净。","沸水焯（提示：2分钟）","木耳再炒10分钟。",optional=False)
    assert review(d,{"b":"已泡发"})["holds"]


def test_optional_separate_branch():
    d=recipe("黄瓜切片。","若选用木耳，将生木耳直接拌匀。")
    v=review(d,{})
    assert v["issues"] and v["issues"][0]["steps"]==[5]
    q,=v["questions"]
    assert q["kind"]=="选用" and q["options"]==[USE,OMIT]
    for state in ("干","已泡发","鲜木耳"):
        assert review(d,{q["id"]:USE,"b":state})["issues"]
    safe=review(d,{q["id"]:OMIT})
    assert not safe["issues"] and not safe["holds"] and safe["omitted"]==["b"]
    assert review(d,{q["id"]:None})["issues"]


@pytest.mark.parametrize("step",["木耳洗净，将生木耳直接拌匀。",
                                  "若选用木耳，将生木耳和黄瓜直接拌匀。",
                                  "若选用木耳，将生木耳直接拌匀。再处理黄瓜。"])
def test_cannot_skip_shared_step(step):
    v=review(recipe("黄瓜切片",step),{})
    assert v["issues"] and all(OMIT not in q["options"] for q in v["questions"])


def test_nonterminal_cannot_be_dropped():
    v=review(recipe("若选用木耳，将生木耳直接拌匀。","黄瓜切片"),{})
    assert v["issues"] and OMIT not in v["questions"][0]["options"]


def test_optional_with_safe_proof():
    d=recipe("黄瓜切片","若选用木耳，木耳沸水焯2分钟后凉拌。")
    pending=review(d,{})
    assert not pending["issues"]
    q,=pending["questions"]
    v=review(d,{q["id"]:USE,"b":"已泡发"})
    assert not v["issues"] and v["questions"][-1]["kind"]=="熟透"


@pytest.mark.parametrize("text",["本次不放木耳。","不选用木耳。","这次不用木耳。",
                                 "本次不放木耳，黄瓜切片。","木耳本次不选用。"])
def test_excluded_in_source(text):
    v=review(recipe("黄瓜切片直接凉拌。",text),{})
    assert not v["questions"] and not v["holds"] and not v["issues"]


def test_unmentioned_and_unrelated():
    d=recipe("黄瓜切片直接凉拌。")
    v=review(d,{})
    assert not v["issues"]
    q,=v["questions"]
    assert q["answer"] is None
    assert not review(d,{q["id"]:OMIT})["issues"]
    v=review(recipe("黄瓜切片直接凉拌。",name="葱"),{})
    assert not v["questions"] and not v["issues"] and not v["holds"]


def test_missing_usage_and_warning():
    d=recipe("黄瓜切片","将生木耳直接拌匀")
    d["uses"]=d["uses"][:1]
    assert review(d,{})["issues"]
    d["steps"][-1]["text"]="木耳切勿生食。"
    assert not review(d,{})["issues"]
