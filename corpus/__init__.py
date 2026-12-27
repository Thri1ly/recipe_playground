"""Pinned public ABox. The locked v1.2 graph is never extended in place."""
import json
from pathlib import Path
from rdflib import Graph, RDF, Namespace, OWL

from v13.catalog import CORE, R, T, label, digest

HERE = Path(__file__).resolve().parent
C = Namespace(f"{CORE}/corpus#")
FILES = ('recipes.txt', 'sources.json', 'recipes.ttl', 'records.json')


def attach(catalog):
    lock = json.loads((HERE/'lock.json').read_bytes())
    data = {p:(HERE/p).read_bytes() for p in FILES}
    if lock != {p:digest(raw) for p,raw in data.items()}:
        raise ValueError("增补食谱或来源摘要不符")
    g = Graph().parse(data=data['recipes.ttl'], format='turtle')
    records = json.loads(data['records.json'])
    if (list(g.subject_objects(OWL.imports)) or set(g.subjects(RDF.type,R.Recipe)) != {R[k] for k in records}
            or set(records) & set(catalog.records)):
        raise ValueError("增补图边界或清单不符")
    for k,row in records.items():
        dish = g.value(R[k],R.realizesDish,any=False)
        if label(g,R[k]) != row['title'] or label(g,dish) != row['dish'] or str(g.value(R[k],C.sha256)) != row['sha256']:
            raise ValueError("增补来源不符")
        if row['form']:
            kind = T[row['form']]
            if (dish,RDF.type,kind) not in g:
                raise ValueError("增补形态不符")
            catalog.forms[k] = kind,[1]
        catalog.sources[k] = row.pop('lines')
        catalog.records[k] = row
        catalog.versions[k] = lock['recipes.ttl']
    catalog.corpus = g
