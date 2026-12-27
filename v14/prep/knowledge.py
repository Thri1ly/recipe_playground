"""Only meal preparation calls this loader. No imports into the recipe graph."""
import csv
from functools import lru_cache
from pathlib import Path

from rdflib import Graph, Namespace, RDF, OWL

HERE = Path(__file__).parent
K = Namespace("http://example.org/ontology/recipe/prep#")


def records(name):
    with (HERE / name).open(encoding="utf8") as f:
        return list(csv.DictReader(f, delimiter="\t"))


@lru_cache(maxsize=1)
def knowledge():
    graph = Graph().parse(HERE / "handling.ttl")
    if any(graph.subject_objects(OWL.imports)):
        raise ValueError("备菜知识不允许外部导入")
    sources = {r["id"]: r for r in records("sources.tsv")}
    profiles, identities = {}, {}
    for node in graph.subjects(RDF.type, K.Handling):
        profile = {attr: str(graph.value(node, K[attr], any=False)) for attr in
                   ("name", "group", "initial", "target", "condition", "risk", "action")}
        profile["sources"] = sorted(str(s).split("#")[-1] for s in graph.objects(node, K.cites))
        profile["iri"] = str(node)
        assert profile["sources"] and all(s in sources for s in profile["sources"])
        profiles[profile["name"]] = profile
        for iri in graph.objects(node, K.ingredient):
            identities[str(iri)] = profile
    cuts = {str(graph.value(n, K.name)) for n in graph.subjects(RDF.type, K.Cut)}
    cards = {r["name"]: r for r in records("cards.tsv")}
    return profiles, identities, cuts, cards, sources


def lookup(row):
    profiles, identities, *_ = knowledge()
    candidate = identities.get(row["ingredient"])
    if candidate and candidate["name"] == row["name"]:
        return candidate
    # Novel personal IRIs: exact controlled names only, never equate the ingredients.
    return profiles.get({"红辣椒":"红椒"}.get(row["name"],row["name"]))
