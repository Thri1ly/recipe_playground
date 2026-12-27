from rdflib import OWL, RDF, Graph
import pytest

from .catalog import Catalog, ROOT, CORE, R, T, TAXONOMY, form_for_title
from .store import Kitchen, UserKB


def test_classification(edition):
    c = Catalog()
    assert list(Graph().parse(TAXONOMY).objects(None, OWL.imports)) == [CORE]
    assert not list(Graph().parse(ROOT / "ontology/recipe_core.ttl").objects(None, OWL.imports))
    assert not list(c.base.triples((None, RDF.type, T.Fish)))
    all_rows = list(c.audit())
    assert len(all_rows) == len(c.records) == edition.total
    assert {i["title"] for i in all_rows if i["fish"] and i["soup"]} == edition.fish_soups
    assert sum(i["fish"] for i in all_rows) == (11 if edition.legacy else 28)
    assert sum(i["soup"] for i in all_rows) == (19 if edition.legacy else 45)
    rows = [r for r in all_rows if r["id"].startswith("R")]
    assert len(rows) == 54
    assert [row["id"] for row in rows if row["fish"]] == ["R19"]
    assert [row["id"] for row in rows if row["soup"]] == ["R14", "R16", "R17"]
    assert [e["quote"] for e in rows[18]["evidence"] if e["category"] == "鱼类"] == ["- 三文鱼 300g / 人"]
    assert (R.I50, RDF.type, T.Fish) in c.overlay
    assert c.forms["R24"] == (T.SoupNoodles, [3])
    assert c.forms["R30"][0] == T.Custard
    assert c.forms["R13"][0] == T.Congee
    assert c.terms["牛肉"] == T.Beef and c.terms["蛤蜊"] == T.Shellfish
    assert c.terms["虾皮"] == T.Shrimp and c.terms["鸡翅"] == T.Poultry
    assert c.terms["猪肉"] == T.Pork and c.terms["白菜"] == T.Vegetable
    assert not set(("鱼香肉丝", "鱼露", "鱿鱼", "鲍鱼", "鱼香酱")) & {
        name for name, cls in c.terms.items() if cls == T.Fish}
    assert form_for_title("鱼片汤面") == T.SoupNoodles
    assert form_for_title("鱼片粥") == T.Congee
    assert form_for_title("汤圆") is None


def test_kitchen(tmp_path):
    db = UserKB(tmp_path)
    assert db.kitchen() == Kitchen() and not db.file.exists()
    profile = Kitchen(ingredients=["豆腐"], equipment=["锅"], avoid=["虾"])
    db.save_kitchen(profile)
    assert UserKB(tmp_path).kitchen() == profile
    assert not db.snapshot().entries and not len(db.snapshot().graph())
    with pytest.raises(ValueError):
        Kitchen(avoid=[" "])
