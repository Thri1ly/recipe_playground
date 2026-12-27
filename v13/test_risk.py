from .catalog import Catalog, R, RDF, Literal
from .risk import assess
from .store import Kitchen, UserKB


def test_profile_risk(tmp_path):
    c = Catalog()
    g = c.base
    before = len(g)
    claims = {"料酒": ["花生"], "酱油": ["花生"]}
    db = UserKB(tmp_path)
    k = Kitchen(avoid=["花生"], absent=claims)
    db.save_kitchen(k)
    assert UserKB(tmp_path).kitchen() == k
    check = assess(g, R.R09, k)
    assert check["public_conservative"]["status"] == "未知"
    assert check["personal_override"]["status"] == "通过"
    for recipe, target in [(R.R07,"贝类"), (R.R11,"虾"), (R.R24,"花生"), (R.R09,"小麦"), (R.R46,"鸡蛋")]:
        p = Kitchen(avoid=[target], absent={"酱油":[target], "蚝油":[target]})
        assert assess(g, recipe, p)["personal_override"]["status"] == "冲突"
    assert assess(g, R.R09, Kitchen(allergens=["花生"], absent=claims))["personal_override"]["status"] == "未知"
    assert assess(g, R.R09, Kitchen(avoid=["花生"], contains=claims))["personal_override"]["status"] == "冲突"
    onion = assess(g, R.R16, Kitchen(avoid=["洋葱"]))["public_conservative"]
    assert any("原料评估命中" in hit for hit in onion["hits"])
    assert len(g) == before and not db.snapshot().entries
