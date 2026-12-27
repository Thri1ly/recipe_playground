"""Current public edition. Run with assertions enabled in a clean checkout."""
from collections import Counter, defaultdict
import csv
from fractions import Fraction
import json
from pathlib import Path
import tempfile

from rdflib import Graph, OWL, RDF
from rdflib.compare import to_canonical_graph
from rdflib.plugins.serializers.nt import _nt_row

from v13 import checks
from v13.catalog import Catalog, R, T, ROOT, label, digest
from v13.extension_guard import STATIC_PINS, directory
from v13.library import Library, Request, line
from v13.store import Kitchen, Snapshot
from v13.risk import assess
from v14.prep.safety import review
from v14.prep.extract import actions
from . import C, HERE

VOLUME = HERE / "family"


def table(name):
    with (VOLUME / name).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def inspect(lib):
    records = json.loads((VOLUME / "records.json").read_bytes())
    sources = json.loads((VOLUME / "sources.json").read_bytes())
    bindings = defaultdict(list)
    counts = Counter()
    for item in table("bindings.csv"):
        bindings[item["食谱"]].append(item)
    graph = lib.graph
    assert len(lib.rows) == len(set(graph.subjects(RDF.type, R.Recipe))) == 400
    assert len(set(graph.objects(None, R.realizesDish))) == 396
    assert len({r["source_path"] for r in lib.catalog.records.values()}) == 400
    assert len(sources) == len(records) == len(bindings) == 232
    assert set(records) == {i["编号"] for i in table("index.csv")} == set(bindings)
    volume = Graph().parse(VOLUME / "recipes.ttl")
    assert len(volume) == 56625 and not list(volume.triples((None, OWL.sameAs, None)))
    assert len(set(volume.subjects(RDF.type, R.IngredientUsage))) == 1978
    for key, entry in records.items():
        rec = R[key]
        row = lib.detail(key, Kitchen())
        title = row["title"]
        assert not row["photo"] and not row["private"] and not row["complete"]
        assert row["kind"] and row["plans"] and row["preparation"] == entry["category"]
        assert set(row["plans"][0]["names"]) == set(entry["tools"])
        assert (rec, RDF.type, C.Publication) in volume
        dish = graph.value(rec, R.realizesDish, any=False)
        assert list(graph.subjects(R.realizesDish, dish)) == [rec]
        assert (dish, RDF.type, R.Dish) in graph and label(graph, dish) == title
        for prop in "author url license accessed locator sha256 version category cuisine code".split():
            assert str(graph.value(rec, C[prop], any=False)) == sources[title][prop] == entry[prop]
        assert entry["url"].startswith("https://") and entry["version"] and entry["category"]
        size = entry["servings"].split("-")
        props = [R.servingSize] if len(size) == 1 else [R.servingMin, R.servingMax]
        assert [int(graph.value(rec, p, any=False)) for p in props] == list(map(int, size))
        steps, uses = [], []
        nodes = lib.steps(rec)
        assert len(nodes) >= 2
        assert len(bindings[key]) == len(row["ingredients"]) == len(list(graph.objects(rec, R.hasIngredientUsage)))
        for index, (item, ing) in enumerate(zip(bindings[key], row["ingredients"]), 1):
            u = C[f"{key}u{index}"]
            q = graph.value(u, R.hasQuantity, any=False)
            node = graph.value(u, R.refersToIngredient, any=False)
            assert (rec, R.hasIngredientUsage, u) in graph
            assert str(node) == item["实体"] and (node, RDF.type, R.Ingredient) in graph
            assert str(graph.value(u, C.raw)) == item["原词"]
            ln = line(graph, u, R.usageEvidence)
            evidence = entry["lines"][ln - 1]
            assert ln == index + 1 == int(item["证据行"]) == ing["line"]
            assert evidence.endswith(item["原词"] + " " + item["用量"])
            assert str(graph.value(q, R.rawQuantityText, any=False)) == item["用量"]
            assert str(graph.value(q, R.quantityKind)) == item["类型"]
            if item["单位"]:
                assert graph.value(q, R.hasUnit, any=False)
                values = item["用量"].removesuffix(item["单位"]).split("-")
                attrs = [R.amount] if len(values) == 1 else [R["lower"], R["upper"]]
                assert [Fraction(str(graph.value(q, p, any=False))) for p in attrs] == list(map(Fraction, values))
            else:
                assert str(graph.value(q, R.description)) == item["用量"]
            assert bool(graph.value(u, R.isOptional)) == ing["optional"] == (item["可选或替代"] == "True")
            uses.append(dict(ing, ingredient=str(node), evidence=evidence, usage=str(u), binding=str(u),
                             key=key, title=title))
            counts["optional"] += int(ing["optional"])
        for index, node in enumerate(nodes):
            ln = line(graph, node, R.stepEvidence)
            assert int(graph.value(node, R.stepIndex)) == index + 1
            assert ln == len(uses) + index + 2
            assert row["steps"][index]["text"] == entry["lines"][ln - 1] == str(graph.value(node, R.stepText))
            assert list(graph.objects(node, R.directlyPrecedes)) == nodes[index+1:index+2]
            assert set(graph.subjects(R.directlyPrecedes, node)) == set(nodes[max(index-1, 0):index])
            steps.append(dict(row["steps"][index], id=str(node), index=index, parallel=[],
                              after=[str(nodes[index-1])] if index else []))
        assert len(entry["lines"]) == 1 + len(uses) + len(steps)
        projection = dict(row, steps=steps, uses=uses)
        audit = review(projection, {})
        assert not audit["issues"] and not audit["holds"], (title, audit["issues"], audit["holds"])
        assert not audit["overrides"], (title, audit["overrides"])
        assert not audit["skipped"] and not audit["omitted"] and not audit["excerpts"], title
        counts.update(steps=len(steps), uses=len(uses), questions=len(audit["questions"]),
                      profiles=len(audit["profiles"]), movable=sum(a["movable"] for a in actions(projection)))
        risk = assess(graph, rec, Kitchen(allergens=["花生", "鱼", "虾", "鸡蛋", "大豆", "小麦", "牛奶", "贝类"]))
        for verdict in risk.values():
            assert verdict["status"] in {"未知", "冲突"} and verdict["unknown"]
        counts[risk["public_conservative"]["status"]] += 1
    print("400 recipes / 396 dishes / 232 additions", counts, flush=True)
    assert counts["uses"] == 1978 and counts["optional"] == 13 and counts["steps"] == 750
    print(Counter(lib.rows[k]["kind"] for k in records), flush=True)


def verify():
    catalog = Catalog()
    lib = Library(catalog, Snapshot())
    inspect(lib)
    personal = Graph().parse(ROOT / "v13/personal.ttl")
    seed = catalog.base + catalog.staging_overlay(Graph()) + personal
    checksum = digest("".join(sorted(map(_nt_row, to_canonical_graph(seed)))))
    print("S", len(seed), checksum, flush=True)
    assert STATIC_PINS[len(seed)] == checksum and directory()
    for item in catalog.corpus.objects(None, R.hasComponent):
        assert (item, RDF.type, R.Ingredient) in seed and seed.value(item, R.hasAssessment)
    del seed
    full = catalog.base + catalog.overlay + personal
    assert len(full) == 153529
    result = checks.check(full, catalog.base, realize=True)
    checks.require_complete(result, len(full), True)
    audits = list(catalog.audit())
    fish = {str(R[a["id"]]) for a in audits if a["fish"]}
    soup = {str(R[a["id"]]) for a in audits if a["soup"]}
    both = fish & soup
    results = lib.recommend(Request(text="鱼汤"), Kitchen())["results"]
    assert {str(R[r["key"]]) for r in results} == both
    assert (len(fish), len(soup), len(both)) == (28, 45, 5)
    kinds = {"FishRecipe":fish-both, "SoupRecipe":soup-both, "FishSoupRecipe":both}
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp) / "full.nt"
        full.serialize(path, format="nt", encoding="utf-8")
        oracle = checks.run("-cp", checks.CLASSPATH, str(ROOT / "v13/Realize.java"),
                            path.as_uri(), *(str(T[k]) for k in kinds)).splitlines()
        for i, (key, ids) in enumerate(kinds.items()):
            assert result[key] == sorted(ids), (key, sorted(ids ^ set(result[key])))
            assert oracle[i].split("\t") == [str(T[key]), *sorted(ids)]
        assert oracle[3:] == ["CONSISTENT CLASSIFIED REALIZED"]
    print(json.dumps(result, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("必须启用断言")
    verify()
