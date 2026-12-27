"""Read the release without importing the build scripts (which write reports)."""
import hashlib
import json
import os
from collections import defaultdict
from functools import cached_property, lru_cache
from pathlib import Path
from types import MappingProxyType

from rdflib import Graph, Namespace, OWL, RDF, RDFS, URIRef, Literal
from rdflib.graph import ReadOnlyGraphAggregate
from rdflib.paths import Path as RDFPath
import pantry

ROOT = Path(__file__).resolve().parents[1]
CORE = URIRef("http://example.org/ontology/recipe")
R = Namespace(f"{CORE}#")
T = Namespace(f"{CORE}/taxonomy#")
P = Namespace(f"{CORE}/personal#")
FULL = ROOT / "v12/out/full.ttl"
TAXONOMY = ROOT / "ontology/recipe_taxonomy_psv.ttl"
SAMPLE = ROOT / "v12/lock/sample.json"
FULL_SHA = "667cdf33cf6af2fe0b9438fd961cd5c3094ab86670df2b2e1110dba0e68ac934"


def fast_enabled():
    value = os.environ.get("RECIPE_INFERENCE_FAST", "1")
    if value not in ("0", "1"):
        raise ValueError("RECIPE_INFERENCE_FAST 必须是 0 或 1")
    return value == "1"


def digest(data: bytes | str):
    return hashlib.sha256(data.encode() if isinstance(data, str) else data).hexdigest()


def label(graph, entity):
    return next((str(v) for v in graph.objects(entity, RDFS.label) if v.language == "zh"), "")


def extension():
    graph = Graph().parse(TAXONOMY)
    header = URIRef(f"{CORE}/taxonomy")
    if list(graph.subject_objects(OWL.imports)) != [(header, CORE)]:
        raise ValueError("分类模块只能导入本地核心")
    graph.remove((header, None, None))
    return graph


# Positive, mutually exclusive decisions only. Leave other forms open.
FORMS = {
    T.SoupDish: (14, 16, 17),
    T.Congee: (13, 15, 18, 39),
    T.SoupNoodles: (24,),
    T.DryNoodles: (22, 29),
    T.Custard: (30, 31, 32),
    T.RiceDish: (19, 20, 21),
    T.Drink: (37, 38),
    T.ColdDish: (4, 25, 26, 50),
    T.StirFry: (2, 5, 6, 8, 28, 48),
    T.Pastry: (45, 46),
}


def form_for_title(name):
    # Only form, never ingredients. A soup base or 汤圆 does not imply soup.
    if name.endswith(("蛋羹", "蒸水蛋")):
        return T.Custard
    if name.endswith(("汤面", "汤粉", "汤米线")):
        return T.SoupNoodles
    if name.endswith("粥"):
        return T.Congee
    if name.endswith(("汤", "羹")):
        return T.SoupDish
    if name.endswith("饭"):
        return T.RiceDish
    if name.endswith("拌面"):
        return T.DryNoodles
    if name.startswith("凉拌"):
        return T.ColdDish
    return None


class Union(ReadOnlyGraphAggregate):
    """Set union, not bag concatenation. Resolve paths against the entire view."""
    def __init__(self, first, *others):
        # Graph.__add__ needs a TypeError on zero arguments to select a writable Graph.
        super().__init__([g for part in (first, *others) for g in (
            part.graphs if isinstance(part, ReadOnlyGraphAggregate) else [part])])

        # This index belongs to a single immutable view. Writes create a new view.
        self._lookup = lru_cache(8192)(self._subject)

    def _subject(self, subject):
        fields = defaultdict(dict)
        for triple in super().triples((subject, None, None)):
            fields[triple[1]][triple] = None
        return fields

    def triples(self, triple):
        s, p, o = triple
        if isinstance(p, RDFPath):
            yield from ((a, p, b) for a, b in p.eval(self, s, o))
            return
        if s is not None and p is not None and o is None:
            yield from self._lookup(s).get(p, ())
            return
        seen = set()
        for item in super().triples(triple):
            if item not in seen:
                seen.add(item)
                yield item

    def __len__(self):
        return sum(1 for _ in self)


class Catalog:
    def __init__(self, *, extended=True):
        raw = FULL.read_bytes()
        if digest(raw) != FULL_SHA:
            raise ValueError("v1.2 发布图摘要不符")
        self.base = Graph().parse(data=raw, format="turtle")
        self.overlay = extension()
        self.terms = {str(word): cls for cls, word in self.overlay.subject_objects(T["term"])}
        self.sources = {}
        self.records = {}
        self.forms = {}
        for row in json.loads(SAMPLE.read_bytes())["records"]:
            key = row["id"]
            path = (ROOT / "data/selected_recipes" / row["source_path"] if row["group"] == "old"
                    else ROOT / "review/blank_v1.2/source" / (key + ".md"))
            data = path.read_bytes()
            if digest(data) != row["sha256"]:
                raise ValueError(f"{key} 原文摘要不符")
            lines = data.decode("utf-8-sig").splitlines()
            self.sources[key] = lines
            self.records[key] = row
            recipe = R[key]
            dish = self.base.value(recipe, R.realizesDish)
            if not dish or row["dish"] != label(self.base, dish):
                raise ValueError(f"{key} 菜品标识不符")
            for cls, nums in FORMS.items():
                if int(key[1:]) in nums:
                    title = next(n for n, s in enumerate(lines, 1) if row["dish"] in s)
                    refs = {24: [3], 30: [5], 31: [4], 32: [3]}.get(int(key[1:]), [title])
                    self.forms[key] = (cls, refs)
                    self.overlay.add((dish, RDF.type, cls))
                    for n in refs:
                        self.overlay.add((dish, P.formEvidence, Literal(f"{key}:{n}")))
            for event in self.base.objects(recipe, R.hasIngredientUsage):
                item = self.base.value(event, R.refersToIngredient)
                cls = self.terms.get(label(self.base, item))
                if cls and (item, RDF.type, R.CompoundIngredient) not in self.base:
                    self.overlay.add((item, RDF.type, cls))
        if set(self.base.subjects(RDF.type, R.Recipe)) != {R[k] for k in self.records} or len(self.records) != 54:
            raise ValueError("发布集不完整")
        self.overlay.add((P.formEvidence, RDF.type, OWL.DatatypeProperty))
        self.taxonomy = self.overlay
        self.directory = pantry.graph()
        for node, cls in self.directory.subject_objects(RDF.type):
            if str(cls).startswith(str(T)):
                self.terms.setdefault(label(self.directory, node), cls)
        self.corpus = Graph()
        self.versions = {}
        if extended:
            from corpus import attach
            attach(self)
        if fast_enabled():
            self.overlay = Union(self.taxonomy, self.directory, self.corpus)
            for name in ("base", "taxonomy", "directory", "corpus"):
                setattr(self, name, ReadOnlyGraphAggregate([getattr(self, name)]))

        else:
            self.overlay = self.taxonomy + self.directory + self.corpus

    def build_index(self):
        index = defaultdict(list)
        for cls in (R.Dish, R.Equipment, R.Ingredient, R.Unit):
            for node in sorted(self.base.subjects(RDF.type, cls)):
                index[cls, label(self.base, node)].append(node)
        for row in self.records.values():
            if row["id"] in self.versions:
                continue
            index[R.Dish, row["title"]] = index[R.Dish, row["dish"]]
        return MappingProxyType({key: tuple(nodes) for key, nodes in index.items()})

    def private_only(self, graph):
        # No new outgoing assertions on public resources, including new types.
        return all((isinstance(s, URIRef) and str(s).startswith(str(P))
                    and (s, None, None) not in self.base and (s, None, None) not in self.overlay)
                   or (s, p, o) in self.base or (s, p, o) in self.overlay for s, p, o in graph)

    @cached_property
    def entity_index(self):
        return self.build_index()

    def staging_overlay(self, personal, into=None):
        """Reason over referenced entries only, retaining their schema and evidence."""
        graph = Graph() if into is None else into
        graph += self.taxonomy
        graph += self.corpus
        directory = self.directory
        nodes = {node for source in (personal, self.corpus)
                 for field in (R.refersToIngredient, pantry.NS.alignedIngredient)
                 for node in source.objects(None, field)}
        for node in list(nodes):
            nodes.update(directory.objects(node, R.hasAssessment))
            nodes.update(directory.objects(node, pantry.NS.source))
            for group in directory.objects(node, pantry.NS.inGroup):
                nodes.add(group)
                nodes.update(directory.objects(group, pantry.NS.broader))
        for kind in (OWL.Class, OWL.AnnotationProperty, OWL.ObjectProperty, OWL.DatatypeProperty):
            nodes.update(directory.subjects(RDF.type, kind))
        for node in nodes:
            for triple in directory.triples((node, None, None)):
                graph.add(triple)
        return graph

    def audit(self):
        for key, row in self.records.items():
            cls, refs = self.forms.get(key, (None, []))
            evidence = []
            data = self.overlay if key in self.versions else self.base
            for event in data.objects(R[key], R.hasIngredientUsage):
                item = data.value(event, R.refersToIngredient)
                ref = str(data.value(event, R.usageEvidence))
                n = int(ref.split(":")[1])
                for kind in {kind for part in self.overlay.transitive_objects(item,R.hasComponent)
                             for kind in self.overlay.objects(part,RDF.type)}:
                    if not str(kind).startswith(str(T)):
                        continue
                    evidence.append(dict(ingredient=label(data, item) or label(self.base,item), iri=str(item),
                                         category=label(self.overlay, kind), ref=ref,
                                         quote=self.sources[key][n-1]))
            yield dict(id=key, title=row["title"], form=label(self.overlay, cls) if cls else None,
                       form_lines=refs, evidence=sorted(evidence, key=lambda x: x["ref"]),
                       fish=any(e["category"] == "鱼类" for e in evidence), soup=cls == T.SoupDish)
