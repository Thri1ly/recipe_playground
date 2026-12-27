"""Regressions for this edition without changing previous acceptance thresholds."""
import pytest
from datetime import date
from fractions import Fraction
from rdflib import Graph, RDF, URIRef

from v13 import checks
from v13.catalog import Catalog, R, T, ROOT, label
from v13.library import Library
from v13.store import Kitchen, Snapshot
from v14.prep.extract import actions
from v14.prep.safety import review
from v14.planner import Planner, Settings, Change
from v14.shopping import converted, purchase

from .verify_family import VOLUME, inspect


@pytest.fixture(scope="module")
def library():
    return Library(Catalog(), Snapshot())


def test_weighted_public_items_only(library):
    titles = {v["title"]:k for k,v in library.rows.items()}
    for title, name, mass in [("椒麻西葫芦片", "西葫芦", "453.59237"),
                              ("中式咖喱鸡片", "鸡胸肉", "340.1942775")]:
        u, = [u for u in library.batches[titles[title]][0] if u.name == name]
        assert purchase(library.graph, u.usage, 1)[2:] == ("g", Fraction(mass))
        assert purchase(library.graph, u.usage, None)[3] is None
        assert converted(u.quantity, 1, True, weighed=True)[3] is None
        assert converted(u.quantity, 1, False)[3] is None
        assert purchase(Graph(), URIRef("urn:unreviewed"), 1, u.quantity)[3] is None


def test_current_week_and_short_soups(library):
    for options in [{}, {"meals":["早餐", "午餐", "晚餐"]}, {"minutes":10}]:
        planner = Planner(library, Kitchen(), date(2026,12,28), {}, Settings(**options))
        planner.change(Change(action="generate", revision="x"*64))
        w = planner.render()
        assert w["coverage"] == {"reliable":274, "total":400}
        assert len(w["options"]) == 400 and w["soup_pool"]["total"] == 29
        if "minutes" in options:
            timed = [d for s in w["slots"][:10] for d in s["dishes"]]
            assert timed and any(d["role"] == "汤" for d in timed)
            assert all(0 < library.rows[d["key"]]["minutes"] <= 10 for d in timed)
        else:
            assert len(w["slots"]) == (21 if "meals" in options else 14)
            assert not w["repeated_soups"]
            for s in w["slots"]:
                assert s["valid"] and s["complete"] and len(s["dishes"]) == 4
                assert sum(d["role"] == "汤" for d in s["dishes"]) == 1
    assert sum(bool(r["nutrition"]) for r in library.rows.values() if r["supplement"]) == 346


def test_all_new_evidence(library):
    inspect(library)
    prior = library.catalog.base + library.catalog.taxonomy + library.catalog.directory
    prior += Graph().parse(VOLUME.parent / "recipes.ttl")
    subjects = set(prior.subjects())
    for triple in Graph().parse(VOLUME / "recipes.ttl"):
        if triple[0] in subjects:
            assert triple in prior


def test_method_and_ingredient_homographs(library):
    graph = library.graph
    names = {r["title"]: k for k, r in library.rows.items()}
    for title, wrong in [("橄榄油杂菌蔬菜意面", "卷"), ("韩式泡菜土豆饼", "泡"),
                         ("咸蛋黄烩嫩豆腐", "冻")]:
        methods = {label(graph, m) for s in library.steps(R[names[title]])
                   for m in graph.objects(s, R.usesMethod)}
        assert methods and wrong not in methods
        if wrong == "冻":
            assert "解冻" in methods
    rec = R[names["菠菜黄豆芽炒虾"]]
    assert any((i, RDF.type, T.Shrimp) in graph for u in graph.objects(rec, R.hasIngredientUsage)
               for i in graph.objects(u, R.refersToIngredient))


def test_compound_and_name_evidence(library):
    graph = library.catalog.staging_overlay(Graph())
    for item in library.catalog.corpus.objects(None, R.hasComponent):
        assert (item, RDF.type, R.Ingredient) in graph and graph.value(item, R.hasAssessment)
    names = {r["title"]: k for k, r in library.rows.items()}
    for title, food in [("芝麻金枪鱼拌胡萝卜", "鱼"), ("中式咖喱鸡片", "鸡肉"),
                        ("干烧虾仁炒滑蛋", "虾"), ("咸蛋黄烩嫩豆腐", "大豆")]:
        d = library.detail(names[title], Kitchen(allergens=[food], absent={"油浸金枪鱼":[food]}))
        assert d["public_conservative"]["status"] == d["personal_override"]["status"] == "冲突"
    d = library.detail(names["咸蛋黄烩嫩豆腐"], Kitchen(allergens=["蟹柳"]))
    assert any("可选" in h for h in d["public_conservative"]["hits"])
    d = library.detail(names["洋葱焖带骨猪排"], Kitchen())
    assert any(i["name"] == "蒜蓉" and "汤匙" in i["amount"] for i in d["ingredients"])


@pytest.mark.parametrize("text", ["姜切片和丝。", "姜切片，姜切丝。", "姜切片。姜切末。"])
def test_cut_is_not_moved_when_shape_changes(text):
    steps = [dict(id=i, line=i+3, index=i, text=s, after=[], parallel=[])
             for i, s in enumerate(text.rstrip("。").split("。"))]
    dish = dict(steps=steps, uses=[dict(name="姜", ingredient="urn:ginger", optional=False)], form="炒菜")
    candidates = list(actions(dish))
    assert candidates and not any(i["movable"] for i in candidates)


@pytest.mark.parametrize("text,cut", [("蒜拍碎。", "拍碎"), ("姜切片蒜剁碎。", "碎"), ("蒜拍碎切末。", "末")])
def test_overlapping_expressions_are_one_cut(text, cut):
    step = dict(id="one", line=2, index=0, text=text, after=[], parallel=[])
    dish = dict(steps=[step], uses=[dict(name="蒜", ingredient="urn:garlic", optional=False)], form="炒菜")
    action, = actions(dish)
    assert action["movable"] and action["cut"] == cut


@pytest.mark.parametrize("name", ["去皮鸡柳", "鸡肉丸", "猪肩肉片", "扇贝柱", "鱿鱼筒"])
def test_uncooked_meat_is_blocked(name):
    use = dict(key="test", title="检查", binding="one", usage="urn:test", name=name,
               evidence=name, optional=False, ingredient="urn:food", line=2)
    d = dict(key="test", title="检查", uses=[use], steps=[dict(line=3, id="one", text="生吃。")])
    assert review(d, {})["issues"]


@pytest.mark.parametrize("entry", ["Classify", "Realize"])
def test_search_order_cannot_discard_positive_or_inconsistency(tmp_path, entry):
    # A boolean value forces one branch. An asserted disjoint type then forces
    # inconsistency. Run both entry points in full mode, with actual HermiT.
    g = Graph().parse(data="""
        @prefix : <urn:test:> .
        @prefix owl: <http://www.w3.org/2002/07/owl#> .
        :item a owl:NamedIndividual ; :closed true .
        :other a owl:NamedIndividual ; :closed false .
        :closed a owl:DatatypeProperty .
        :Open a owl:Class ; owl:disjointWith :Listed .
        :Listed a owl:Class ; owl:equivalentClass [ a owl:Restriction ;
             owl:onProperty :closed ; owl:hasValue true ] .
    """, format="turtle")
    path = tmp_path / "boolean.nt"
    args = ("-cp", checks.CLASSPATH, str(ROOT / "v13" / (entry+".java")), path.as_uri(), "urn:test:Listed")
    g.serialize(path, format="nt", encoding="utf-8")
    assert checks.run(*args).splitlines() == ["urn:test:Listed\turn:test:item", "CONSISTENT CLASSIFIED REALIZED"]
    g.add((URIRef("urn:test:item"), RDF.type, URIRef("urn:test:Open")))
    g.serialize(path, format="nt", encoding="utf-8")
    with pytest.raises(ValueError, match="Inconsistent full ontology"):
        checks.run(*args)
