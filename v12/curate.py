"""Delta edits on frozen predictions. The original snapshot is never overwritten."""
import copy,re
from collections import Counter
from score import ROOT,LOCK,PACK,read,write,sha,sets
V=ROOT/'v12'
OUT=V/'out'
sample=read(LOCK/'sample.json')['records']
lines={}
for row in sample:
    i=row['id']
    path=ROOT/'data/selected_recipes'/row['source_path'] if row['group']=='old' else PACK/'source'/(i+'.md')
    assert sha(path)==row['sha256']
    lines[i]={n:l for n,l in enumerate(path.read_text('utf-8-sig').splitlines(),1)}
assert {i:{str(n):s for n,s in ls.items()} for i,ls in lines.items() if i>'R24'}==read(PACK/'lines.json')

def tokens(s):return [] if s=='-' else s.split()
def split(tok):
    a,b=re.fullmatch(r'(\d+)(.+)',tok).groups()
    return int(a),b

def curate():
    raw=read(LOCK/'dev.json')|read(LOCK/'hold.json')
    final=copy.deepcopy(raw); ledger={}
    for line in (V/'edits.txt').read_text('utf8').splitlines():
        num,drop,add,tools,skip,edges,note=line.split('|')
        i='R'+num
        r=final[i];ls=lines[i]
        for token in tokens(drop):
            n,z=split(token)
            old,=[e for e in r['events'] if e[0]==n and e[2]==z]
            r['events'].remove(old)
        for token in tokens(add):
            n,item=split(token)
            name,q=re.fullmatch(r'([^=\d~]+)(.*)',item).groups()
            u=''
            if q and (not q.startswith('~') or re.fullmatch(r'~[\d.]+(?:g|只)',q)):
                q,u=re.fullmatch(r'(.+?)(茶匙|ml|g|倍|颗|瓣|粒|片|个|只|根)',q).groups()
            r['events'].append([n,0,name,q,u])
        counts=Counter()
        r['events'].sort(key=lambda e:e[0])
        for e in r['events']:
            counts[e[0]]+=1;e[1]=counts[e[0]]
        if tools!='-':r['equipment']=[list(split(t)) for t in tokens(tools)]
        for n in tokens(skip):
            if [int(n)] in r['steps']:r['steps'].remove([int(n)])
        pairs=[]
        for chain in tokens(edges):
            ns=list(map(int,chain.split('>')))
            for a,b in zip(ns,ns[1:]):
                assert [a] in r['steps'] and [b] in r['steps'] and a<b,(i,a,b)
                pairs.append([a,b])
        dn,=[n for n,s in ls.items() if '预估烹饪难度' in s]
        tn=next(n for n,s in ls.items() if n<dn and '分钟' in s or n<dn and '小时' in s)
        m=re.search(r'(?:仅需|只需(?:要)?)\s*(\d+)\s*分钟',ls[tn])
        minutes=int(m[1]) if m and not re.search('约|预计|大概',ls[tn]) and i not in ('R29','R36') else None
        if re.search('全程仅需半小时',ls[tn]):minutes=30
        estimate=re.search(r'(?:大?约|预计)(?:只需|需要|需)?\s*(\d+)\s*分钟',ls[tn])
        declarations=[]
        if i=='R46':
            assert '主要成分鸡蛋和牛奶' in ls[5]
            declarations=[[5,'鸡蛋'],[5,'牛奶']]
        serving=next(([n,int(m[1])] for n,s in ls.items() if (m:=re.search(r'(?:正好够|按照)\s*(\d+)\s*个?人',s))),None)
        refs={n for n,*_ in r['events']+r['steps']+r['equipment']}|{dn,tn}
        if serving:refs.add(serving[0])
        assert all(ls[n] for n in refs)
        ledger[i]=dict(before=raw[i],after=r,basis=note,edges=pairs,stars=[dn,ls[dn].count('★')],minutes=[tn,minutes],
                       peoplePerBatch=serving,declared=declarations,
                       estimate=int(estimate[1]) if estimate and not minutes else None,evidence={n:ls[n] for n in sorted(refs)})
    assert set(ledger)==set(raw)
    sets(final,final)
    write(OUT/'corrections.json',ledger)
    return ledger
if __name__=='__main__':curate()
