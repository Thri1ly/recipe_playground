from rdflib import Graph, RDF

from .build import Builder
from .catalog import Catalog, ROOT, R, T, P
from .checks import check, check_extension
from .contract import offline


def test_disjoint_and_realized_negatives(edition):
    catalog = Catalog()
    print(check_extension())
    graph = catalog.base + catalog.overlay + Graph().parse(ROOT / "v13/personal.ttl")
    cases = [("煎鲫鱼", "鲫鱼"), ("鱼香肉丝", "猪肉"), ("鱼片粥", "鱼片"),
             ("鱼片汤面", "鱼片"), ("鲜虾汤", "虾仁"), ("贝壳汤", "扇贝"),
             ("麻辣减脂荞麦面", "鲈鱼"), ("西红柿鸡蛋汤", "西红柿、鸡蛋"), ("烤鱼", "鲈鱼")]
    for idx, (title, items) in enumerate(cases):
        key = f"U{idx:020x}"
        b = Builder(catalog, key, Graph())
        b.build(offline(f"{title}\n食材：{items}\n步骤：\n1. 处理食材。"))
        assert not set(b.graph.subjects()).intersection(catalog.base.subjects())
        if idx == 6:
            dish = b.graph.value(P[key], R.realizesDish)
            assert b.graph.value(dish, P.alignedDish) == graph.value(R.R24, R.realizesDish)
            assert (dish, RDF.type, T.SoupNoodles) not in graph + b.graph
        graph += b.graph
    report = check(graph, catalog.base, realize=True)
    print(report)
    assert set(report["FishSoupRecipe"]) == {str(R[k]) for k,row in catalog.records.items()
        if row["title"] in edition.fish_soups}
    assert len(report["FishSoupRecipe"]) == len(edition.fish_soups)
    assert not any(k.startswith(str(P)) for k in report["FishSoupRecipe"])
    assert str(P["U" + "0"*20]) in report["FishRecipe"]
    assert str(R.R19) in report["FishRecipe"]
    assert str(R.R16) in report["SoupRecipe"]
    assert str(P["U" + "0"*19+"1"]) not in report["FishRecipe"]
    grilled = str(P["U" + "0"*19+"8"])
    assert grilled in report["FishRecipe"] and grilled not in report["SoupRecipe"]


def test_compound_identity():
    c = Catalog()
    c.terms["豆腐"] = T.Fish
    b = Builder(c, "U" + "f"*20, Graph())
    b.build(offline("豆腐汤\n食材：豆腐\n步骤：\n1. 煮熟。"))
    assert not list(b.graph.subjects(RDF.type, T.Fish))
    compound, = b.graph.subjects(RDF.type, R.CompoundIngredient)
    assert str(b.graph.value(compound, R.originStatus)) == "unknown"
