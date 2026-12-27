"""Compare the old published rows and both measured runs by key."""
from run import *
from collections import Counter
from score import LOCK
def tally(rows,k=1):
    return {s:sum(r[k]==s for r in rows) for s in (['Y','N','U','N/A_NO_HEAT'] if any(r[k]=='N/A_NO_HEAT' for r in rows) else 'YNU')}
def summary():
    old=read(ROOT/'reports/cq_diff.json')
    before=read(OUT/'base.json');after=read(OUT/'extended.json')
    compounds=read(OUT/'compounds.json');nut=read(OUT/'contributions.json')
    assert all(before[k]==after[k] for k in before if k not in ('cq1a','cq1b','cq6'))
    rows={};overall={}
    for name,groups in dict(old=['old'],dev=['dev'],hold=['hold'],new=['dev','hold'],all=['old','dev','hold']).items():
        ids=sorted(r['id'] for r in sample if r['group'] in groups)
        n=len(ids)
        sub=lambda seq:[r for r in seq if r[0] in ids]
        cs=[r for r in compounds if r['id'] in ids]
        s=overall[name]=dict(size=n,compounds=len(cs),knownBase=sum(bool(r['base']) for r in cs),
                              knownExt=sum(bool(r['base'] or r['added']) for r in cs),complete=sum(r['complete'] for r in cs),
                              scenarios=sum(bool(r['scenario']) for r in cs))
        s['delta']={}
        for k in params:
            b,a=sub(before[k]),sub(after[k])
            diff=compare(k,a,b)
            assert not diff['duplicates'] and not diff['gold_duplicates']
            s['delta'][k]={f:diff[f] for f in ['missing','extra','changed']}
            s['delta'][k].update(base=len(b),extended=len(a))
            if name=='old':
                assert b==old[k]['actual'],(k,compare(k,b,old[k]['actual']))
            if k.startswith('cq1'):
                bt,at=tally(b),tally(a)
                assert len(a)==len(b)==n
                s[k]=dict(base=bt,extended=at,net=bt['U']-at['U'],netPP=(bt['U']-at['U'])*100/n,
                          decidedBase=(n-bt['U'])/n,decidedExt=(n-at['U'])/n)
                for l,r in zip(b,a):
                    i=l[0]
                    assert i==r[0] and (l[1]==r[1] or r[1]=='N'),(l,r)
                    rows[i,k]=dict(id=i,cq=k,base=l,extended=r,source=[(c['node'],c['source']) for c in cs if c['id']==i and c['source']])
        s['cq3a']=tally(sub(after['cq3']),2)
        s['cq3b']={cfg:tally([r for r in sub(after['cq3b']) if r[1]==cfg],2) for cfg in sorted(set(r[1] for r in after['cq3b']))}
        s['cq6']=dict(Counter(r[1] for r in sub(after['cq6'])))
        s['nutrition']=dict(Counter(nut[i]['status'] for i in ids))
        s['events']=sum(nut[i]['total'] for i in ids);s['mapped']=sum(nut[i]['covered'] for i in ids)
    write(OUT/'transitions.json',list(rows.values()))
    write(OUT/'summary.json',overall)
    return overall
if __name__=='__main__':
    for k,s in summary().items():print(k,{x:v for x,v in s.items() if x!='delta'})
