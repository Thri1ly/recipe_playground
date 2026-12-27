"""Structural replay, evidence coverage, reconciliation and full realization."""
from collections import Counter
from itertools import combinations
import csv
import json
from rdflib import Graph, RDF
from v13 import checks
from v13.catalog import Catalog, R, ROOT, P, digest
from v13.library import Library, Request, line
from v13.store import Kitchen, Snapshot
from v13.risk import canonical
from . import C,HERE


def validate(*, current=False):
    c=Catalog()
    lib=Library(c,Snapshot())
    graph=lib.graph
    pool=list(csv.DictReader((HERE/'candidates.csv').open(encoding='utf-8-sig')))
    items=list(csv.DictReader((HERE/'bindings.csv').open(encoding='utf-8-sig')))
    print('pool',Counter((r['来源'],r['结论']) for r in pool))
    print('bindings',Counter(r['对齐'] for r in items),Counter(r['类型'] for r in items))
    print('alignment by spellings',len({r['原词'] for r in items}),len({r['原词'] for r in items if '待核' not in r['对齐']}))
    print('recipes',len(lib.rows),'dishes',len(set(graph.objects(None,R.realizesDish))))
    assert len({r['source_path'] for r in c.records.values()})==len(c.records)
    details={}
    for k,row in lib.rows.items():
        d=lib.detail(k,Kitchen())
        details[k]=d
        if k not in c.versions:
            continue
        evidence=c.sources[k]
        assert len(d['steps'])>=2 and len(d['ingredients'])>=2
        if current:
            nut = row["nutrition"]
            assert not row["complete"] and nut["total"] == len(d["ingredients"])
            assert 0 <= nut["covered"] <= nut["total"] and bool(nut["covered"]) == bool(nut["subtotal"])
        else:
            assert not row['complete'] and not row['nutrition']
        assert len(evidence)==1+len(d['steps'])+len(d['ingredients'])
        for step in d['steps']:
            assert step['text']==evidence[step['line']-1] and step['text']!=row['title']
        for u in graph.objects(R[k],R.hasIngredientUsage):
            n=line(graph,u,R.usageEvidence)
            q=graph.value(u,R.hasQuantity,any=False)
            assert str(graph.value(u,C.raw)) in evidence[n-1]
            assert str(graph.value(q,R.rawQuantityText) or '') in evidence[n-1]
            assert (graph.value(u,R.refersToIngredient,any=False),RDF.type,R.Ingredient) in graph
        assert (R[k],RDF.type,R.Recipe) in c.corpus
        assert set(graph.objects(R[k],R.hasStep))==set(c.corpus.objects(R[k],R.hasStep))
    new=[details[k] for k in c.versions]
    print('new',len(new),'fixed',sum(d['source']['servings'].isdigit() for d in new),
          'range',sum('-' in d['source']['servings'][1:] for d in new),
          'total',sum(bool(d['minutes']) for d in new),'estimate',sum(bool(d['estimate']) for d in new),
          'steps',sum(len(d['steps']) for d in new),'tools',sum(bool(d['plans']) for d in new),
          'methods',len({r for r,s in c.corpus.subject_objects(R.hasStep) if c.corpus.value(s,R.usesMethod)}))
    print('forms',Counter(d['form'] for d in new))
    sets={}
    for k,d in details.items():
        text=''.join(s['text'] for s in d['steps'])
        sets[k]=({canonical(i['name']) for i in d['ingredients']},{text[i:i+2] for i in range(len(text)-1)})
    pairs=[]
    for a,b in combinations(details,2):
        if not ({a,b}&c.versions.keys()):
            continue
        x,y=[len(s&t)/max(1,len(s|t)) for s,t in zip(sets[a],sets[b])]
        pairs.append((x,y,details[a]['title'],details[b]['title']))
    print('pairs',len(pairs),'food',sorted(pairs,reverse=True)[:5],'steps',sorted(pairs,key=lambda p:-p[1])[:5])
    assert max(min(x,y) for x,y,*_ in pairs)<.8
    assert len(set(c.corpus.subjects(RDF.type,R.IngredientUsage)))==len(items)
    expected = {r['key'] for r in lib.recommend(Request(text='鱼汤'),Kitchen())['results']}
    assert {details[k]['title'] for k in expected}=={'昂刺鱼豆腐汤','鲫鱼豆腐汤','奶白鱼汤','宋嫂鱼羹'}
    print('fish soup',expected,flush=True)
    full = c.base + c.overlay + Graph().parse(ROOT/'v13/personal.ttl')
    print('full',len(full),'starting validation',flush=True)
    result=checks.check(full,c.base,realize=True)
    checks.require_complete(result,len(full),True)
    print(json.dumps(result,ensure_ascii=False),flush=True)
    assert set(result['FishSoupRecipe'])=={str(R[k]) for k in expected}


if __name__=='__main__':
    validate()
