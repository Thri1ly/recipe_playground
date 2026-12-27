"""Release checks for the meal dialog and direct cold-mix policy."""
import pytest
from v13.store import Kitchen, UserKB

from .safety import review
from .test_hold import fixture
from .test_prep import connect, change, read, update, KEYS, MEAL


@pytest.mark.parametrize("steps,blocked", [
    (["生木耳直接凉拌"], True),
    (["生木耳切丝", "加入调味料拌匀"], True),
    (["黄瓜煮熟，生木耳直接凉拌"], True),
    (["无加热直接用生木耳凉拌"], True),
    (["木耳不加热直接拌匀"], True),
    (["木耳洗净，直接拌调料"], True),
    (["木耳泡发后凉拌"], True),
    (["木耳冷水泡45分钟", "捞出直接凉拌"], True),
    (["木耳洗净切丝"], False),
    (["熟木耳直接凉拌"], False),
    (["木耳已煮熟，直接凉拌"], False),
    (["木耳沸水煮2分钟", "直接凉拌"], False),
    (["木耳洗净，切勿直接凉拌"], False),
    (["木耳洗净，不建议直接凉拌"], False),
    (["木耳洗净，黄瓜直接凉拌"], False),
])
def test_direct_mix(steps, blocked):
    d = fixture(steps, name="木耳", cold=True)
    d["uses"].append(dict(d["uses"][0], name="黄瓜", binding="c", evidence="黄瓜"))
    assert not review(d, {})["issues"]
    r = review(d, {"b":"已泡发"})
    assert bool(r["issues"]) == blocked, r
    assert r["holds"] or r["questions"] or r["issues"]
    assert not any("10分钟" in h["message"] for h in r["holds"])
    if blocked:
        assert r["issues"][0]["steps"]
        assert not any(q["kind"]=="熟透" for q in r["questions"])


def test_known_cooked_input_and_omitted_subject():
    d = fixture(["洗净直接凉拌"], name="木耳", cold=True)
    assert review(d, {"b":"已泡发"})["issues"]
    d["uses"][0]["evidence"]="已煮熟的木耳 50 克"
    r = review(d, {"b":"已泡发"})
    assert not r["issues"] and r["holds"]


def test_budget(tmp_path):
    with connect(tmp_path) as c:
        change(c,"batch",slot=MEAL,keys=KEYS)
        v=read(c,active_minutes=1)
        assert v["time"]["active_conflict"] and not v["time"]["conflict"]
        update(c,v,422,settings={"active_minutes":0})
        v=update(c,v,settings={"active_minutes":2,"arrival":"18:50","serve":"19:30"})
        assert not v["time"]["active_conflict"] and v["time"]["conflict"]
        assert read(c)["settings"]["active_minutes"]==2
        update(c,v,settings={})
        assert read(c)["settings"]["active_minutes"] is None


def test_feed_rereads_only_after_context_change(tmp_path, monkeypatch):
    original = UserKB.prep
    reads = []
    def changed(self, *args):
        if not reads:
            self.save_kitchen(Kitchen(allergens=["虾"]))
        reads.append(args[1])
        return original(self, *args)
    with connect(tmp_path) as c:
        change(c,"batch",slot=MEAL,keys=KEYS)
        monkeypatch.setattr(UserKB,"prep",changed)
        result=c.get("/api/prep/attention?today=2026-12-29").raise_for_status().json()
        assert result["slots"][0]["excluded"][0]["title"]=="白灼虾"
        assert reads==[MEAL,MEAL]
