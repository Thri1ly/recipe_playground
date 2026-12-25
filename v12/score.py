"""A 阶段只读计分。只有显式提供参考文件才比较。"""
import json,sys,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
LOCK=ROOT/'v12/lock'
PACK=ROOT/'review/blank_v1.2'
def read(p):return json.loads(p.read_bytes())
def write(p,obj):p.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n','utf8',newline='\n')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def sets(rows,ids):
    lines=read(PACK/'lines.json')
    out={k:set() for k in 'event name quantity unit joint equipment steps'.split()}
    for i in ids:
        r=rows[i]
        assert set(r)=={'events','equipment','steps'}
        seen=set()
        for k,n in [('events',5),('equipment',2),('steps',1)]:
            for row in r[k]:
                assert len(row)==n and type(row[0])==int and lines[i][str(row[0])]
                assert all(type(v)==str and v==v.strip() for v in row[2 if k=='events' else 1:])
                key=(k,*row[:2])
                assert key not in seen,(i,key)
                seen.add(key)
                if k!='events':
                    out[k].add((i,*row))
                    continue
                a,b,z,q,u=row
                assert type(b)==int and b>=1 and z
                for field,vs in [('event',()),('name',(z,)),('quantity',(q,)),('unit',(u,)),('joint',(z,q,u))]:
                    if vs!=('',):out[field].add((i,a,b,*vs))
    return out

def measure(pred,ref):
    t=len(pred&ref)
    p,r=len(pred),len(ref)
    return dict(tp=t,fp=p-t,fn=r-t,predicted=p,reference=r,P=t/p if p else None,
                R=t/r if r else None,F1=2*t/(p+r) if p+r else None,
                extra=sorted(pred-ref),missing=sorted(ref-pred))

def score(ref=None):
    if ref is None:return dict(state='PENDING',scores=None)
    a=read(ref)
    raw=read(LOCK/'dev.json')|read(LOCK/'hold.json')
    assert set(a)==set(raw)==set(read(PACK/'annotations.json'))
    assert all(r['steps'] and r['events'] for r in a.values()),'incomplete A'
    out={}
    for group in ['hold','dev','all30']:
        ids=[x['id'] for x in read(PACK/'manifest.json')['records'] if group in (x['group'],'all30')]
        p,r=sets(raw,ids),sets(a,ids)
        out[group]={k:measure(p[k],r[k]) for k in p}
    return dict(state='AI comparison only',reference_sha256=sha(ref),scores=out)

if __name__=='__main__':
    print(json.dumps(score(Path(sys.argv[1]) if len(sys.argv)>1 else None),ensure_ascii=False,indent=2))
