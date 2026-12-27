"""Reuse only a previously validated snapshot, never an OWL consistency verdict."""
from collections import defaultdict, deque
from dataclasses import dataclass
from types import MappingProxyType

from rdflib import BNode, Graph, Literal, OWL, RDF, RDFS, SH, URIRef
from rdflib.plugins.serializers.nt import _nt_row

from .extension_guard import D, metadata, partition
from .catalog import ROOT, P, R, digest

# Shapes reviewed for reads along forward paths and the three inverse paths below.
# Unknown versions get unmodified full validation, even following a clean restart.
PROFILE = {
    "v12/shapes.ttl": "aa4258b13073a0acb60aceaf65354d41de4160fb46b7a85770d40402edd1f7b5",
    "ontology/recipe_shapes.shacl.ttl": "2a45ae477c6687c254d378d2ad59f00ed687329838f2ef62e2640ebb19e0aacb",
    "v13/personal.shacl.ttl": "e5c6401aa85ac3417e7a75451ccb05dd89ab7ffc063337b91514508bdfe56561",
    "corpus/shapes.ttl": "a5b39d0ab7d972d4299ad0d5c1415b07e658dee4b9f8a62cb3f85e63a7eb03eb",
}
INVERSE = {R.hasStep, R.hasIngredientUsage, URIRef(str(R).rstrip('#')+'/v12#usage')}


@dataclass(frozen=True)
class Audit:
    rows: object
    shapes: frozenset
    version: tuple
    public: frozenset


def impacted(old, current):
    # A deletion can remove the only path to an affected node. Walk BOTH snapshots.
    changed = old.keys() ^ current
    if not changed:
        return set()
    dirty = set()
    for s,p,o in changed:
        # After partition(), only reviewed directory metadata can change on
        # existing public nodes. No path or target in PROFILE reads it.
        if metadata(p,o):
            continue
        if not isinstance(s,URIRef) or not str(s).startswith((str(P),str(D))) or isinstance(o,BNode):
            return None
        # Exclude schema changes, predicate punning and implicit meta-class targets.
        if p == RDF.type:
            if not isinstance(o,URIRef) or not (o == OWL.NamedIndividual or
                    str(o).startswith((str(P),str(R),str(R).rstrip('#')+'/taxonomy#'))):
                return None
        elif p != RDFS.label and not str(p).startswith((str(P),str(R),str(R).rstrip('#')+'/pantry#')):
            return None
        dirty.add(s)
        if p in INVERSE:
            dirty.add(o)
    back = defaultdict(set)
    for s,p,o in old.keys() | current:
        if not isinstance(o,Literal):
            back[o].add(s)
        if p in INVERSE:
            back[s].add(o)
    queue = deque(dirty)
    while queue:
        for focus in back.get(queue.popleft(),()):
            if focus not in dirty:
                dirty.add(focus)
                queue.append(focus)
    if not all(isinstance(x,URIRef) and str(x).startswith((str(P),str(D))) for x in dirty):
        return None
    return dirty


def restrict(graph, rules, previous, version):
    graph.initial = frozenset(rules)
    if not version:
        return rules
    if previous and previous.version != version:
        previous = graph.previous = None
    graph.static, graph.guarded = partition(graph,previous.public if previous else None)
    if not graph.guarded or previous.shapes != graph.initial:
        return rules
    if any(digest((ROOT/path).read_bytes())!=expected for path,expected in PROFILE.items()):
        return rules
    nodes = impacted(previous.rows, frozenset(graph))
    if nodes is None:
        return rules
    # Restrict only top-level targets. Nested shapes and SPARQL see the full graph.
    scoped = Graph()
    for prefix, namespace in rules.namespaces():
        scoped.bind(prefix,namespace)
    classes = {}
    for node in nodes:
        classes[node] = {c for t in graph.objects(node,RDF.type)
                         for c in graph.transitive_objects(t,RDFS.subClassOf)}
    for s,p,o in rules:
        if p == SH.targetClass:
            for node in nodes:
                if o in classes[node]:
                    scoped.add((s,SH.targetNode,node))
        elif p == SH.targetSubjectsOf:
            for node in nodes:
                if (node,o,None) in graph:
                    scoped.add((s,SH.targetNode,node))
        elif p != SH.targetNode or o in nodes:
            scoped.add((s,p,o))
    graph.focus_count = len(nodes)
    graph.reused_shapes = True
    return scoped


def encode(graph,path,verify):
    # Every reused row was parsed and proved equal to precisely one ground triple.
    # Blanks retain their identifiers. A change to the blank-node portion forces a full pass.
    previous = graph.previous
    rows = {}
    added = Graph()
    for triple in graph:
        line = previous.rows.get(triple) if previous else None
        if line is None:
            line = _nt_row(triple).encode('utf-8')
            if previous:
                added.add(triple)
        rows[triple] = line
    data = b''.join(rows.values())
    path.write_bytes(data)
    if path.read_bytes() != data:
        raise ValueError('暂存字节发生变化')
    if previous and graph.reused_shapes:
        patch = path.with_suffix('.delta.nt')
        patch.write_bytes(b''.join(rows[t] for t in added))
        ok = verify(patch,added)
    else:
        ok = verify(path,graph)
    if not ok:
        raise ValueError("暂存图序列化不一致")
    if graph.static is not None:
        graph.audit = Audit(MappingProxyType(rows),graph.initial,graph.version,graph.static)
