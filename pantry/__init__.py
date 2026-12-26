"""Read-only culinary directory shared by the CLI, notebook and planner."""
import csv
import unicodedata
from functools import lru_cache
from pathlib import Path

from rdflib import Graph, Namespace, URIRef, RDF, RDFS, OWL

HERE = Path(__file__).resolve().parent
NS = Namespace("http://example.org/ontology/recipe/pantry#")
HEADER = URIRef(str(NS)[:-1])
TTL = HERE / "ingredients.ttl"
DATA = HERE / "ingredients.csv"


def norm(word):
    return " ".join(unicodedata.normalize("NFKC", word).casefold().split())


def words(row):
    return [row["简中名"], row["英文名"], *filter(None, row["别名"].split("|"))]


@lru_cache(maxsize=1)
def ambiguous():
    with (HERE / "review.tsv").open(encoding="utf8") as f:
        return {norm(r["词"]): r for r in csv.DictReader(f, delimiter="\t")}


def index(rows):
    result = {}
    for row in rows:
        for word in words(row):
            key = norm(word)
            if not key or key in ambiguous() or result.setdefault(key, row) is not row:
                raise ValueError(f"目录词冲突 {word}")
    return result


@lru_cache(maxsize=1)
def lexicon():
    with DATA.open(encoding="utf-8-sig", newline="") as f:
        return index(csv.DictReader(f))


def lookup(word):
    return lexicon().get(norm(word))


def preferred(word):
    row = lookup(word)
    return row["简中名"] if row else word


def search(q, limit=30):
    key = norm(q)
    review = ambiguous().get(key)
    if review:
        hits = [row for candidate in review["候选"].split("|") if (row := lookup(candidate))]
    else:
        rows = {r["IRI"]: r for w, r in lexicon().items() if key in w or key in r["分类"]}
        exact = lookup(q)
        hits = sorted(rows.values(), key=lambda r: (r is not exact, r["简中名"]))
    return dict(count=len(hits), items=hits[:limit], review=review)


@lru_cache(maxsize=1)
def graph():
    """No network imports. Keep the ontology header only in standalone Turtle."""
    g = Graph().parse(TTL)
    if any(g.subject_objects(OWL.imports)):
        raise ValueError("食材目录不允许远程导入")
    g.remove((HEADER, None, None))
    entries = set(g.subjects(RDF.type, NS.Entry))
    for row in {r["IRI"]: r for r in lexicon().values()}.values():
        node = URIRef(row["IRI"])
        entries.remove(node)
        if row["简中名"] not in map(str, g.objects(node, RDFS.label)):
            raise ValueError("目录标签不符")
    if entries:
        raise ValueError("目录清单不完整")
    return g
