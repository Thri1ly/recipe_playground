"""Post-query comparisons only. A is never an extraction or inference input."""
import csv
import json
import subprocess
import sys
from score import ROOT, LOCK, PACK, read, write, sha

V = ROOT/'v12'
OUT = V/'out'
A = ROOT/'review/g_v1.2'
SEAL = {
    'annotations.json': 'ce93f7b94b2d148f205e3b96da2b01608800eafa29c7b6222a036baabc18c0e5',
    'evidence_and_disputes.json': 'fe7c00fffcfeeecefb53c548de196690f8d873a4f398ee613d76d3b104496c13',
    'disputes.md': '7872b24cca45ab32a31bec17e68eaaf52e6a5c8ac978969ba27be91e1f748ed9',
    'meta.json': 'eb0d69912330e97023ceca3345d9e6319a485caaa85997037eae1013e994cbde',
}
B_INPUTS = {
    'sources.tsv': '0c3bc5541f112b269e44a6ac6ea211165e3c254b3dc4ad302c3839ffdd52671e',
    'sr.json': 'b8b011488bf20de95e0a8565661bff1b6ad2100acec04a81e379dd95d6fabb28',
    'evidence_review.tsv': '4fb1f8b63aa200e6c9871863a013e39ef2c3646ed32529910354eb95db877809'
}
FIELDS = {'event':(), 'name':(2,), 'quantity':(3,), 'unit':(4,), 'joint':(2,3,4),
          'equipment':(), 'steps':()}
def check_files(directory, manifest):
    for name,digest in manifest.items():
        assert sha(directory/name)==digest, name

def rows(path):
    with (V/path).open(encoding="utf8") as f:
        return list(csv.DictReader(f,delimiter="\t"))

def verify(directory=A):
    check_files(directory,SEAL)
    meta=read(directory/'meta.json')
    assert meta['phase']=='A' and meta['reviewer_kind']=='ai' and not meta['strict_human_blind']
    for rec in meta['blank_package_audit']['top_level_hashes']:
        assert sha(PACK/rec['path'])==rec['sha256']
    evidence=read(directory/'evidence_and_disputes.json')['recipes']
    labels=read(directory/'annotations.json')
    lines=read(PACK/'lines.json')
    n=0
    for rec in read(PACK/'manifest.json')['records']:
        i=rec['id']
        r=evidence[i]
        assert r['source_sha256']==sha(PACK/'source'/(i+'.md'))==rec['sha256']
        assert all(r[k]==rec[k] for k in ['id','group','dish','category'])
        assert r['source_file']==f'review/blank_v1.2/source/{i}.md'
        for k,col in [('events','event'),('equipment','equipment'),('steps','step')]:
            facts=r['evidence'][k]
            assert [f[col] for f in facts]==labels[i][k]
            for f in facts:
                assert f['file']==r['source_file']
                assert f['line']==f[col][0] and f['excerpt']==lines[i][str(f['line'])]
                n+=1
        assert r['claimed_time']['excerpt']==lines[i][str(r['claimed_time']['line'])]
    assert set(evidence)==set(labels)==set(lines)
    return meta,evidence,labels,n

def index(records,ids,field):
    # One value per key. Rows with different values produce a false positive
    # and a false negative, even when their event key is identical.
    rows={}
    for i in ids:
        table=field if field in ('equipment','steps') else 'events'
        for row in records[i][table]:
            key=(i,*row[:2])
            value=tuple(row[k] for k in FIELDS[field])
            if field in ('quantity','unit') and not value[0]:
                continue
            assert key not in rows
            rows[key]=value
    return rows

def check_counts(pred,ref,ids,field,official):
    left,right=[index(r,ids,field) for r in (pred,ref)]
    tp=sum(k in right and v==right[k] for k,v in left.items())
    p,r=len(left),len(right)
    stats=dict(predicted=p,reference=r,tp=tp,fp=p-tp,fn=r-tp,
               P=tp/p if p else None,R=tp/r if r else None,F1=2*tp/(p+r) if p+r else None)
    assert all(official[k]==v for k,v in stats.items()),(field,stats)
    for a,b,key in [(left,right,'extra'),(right,left,'missing')]:
        assert sorted([*k,*v] for k,v in a.items() if b.get(k)!=v)==official[key]
    return stats

def changes_between(old,new):
    return dict(removed=[r for r in old if r not in new],added=[r for r in new if r not in old])

def revisions(current,base,ledger):
    assert sha(V/'before_A.json')=='0af528209530aed691e18be44cba67cfc52c9ef45c74a13e36876e400584c350'
    prev=read(V/'before_A.json')
    changes={'commit':prev['commit'],'raw_changed':False,'curation':{},'queries':{}}
    for i,d in ledger.items():
        before=prev['curated'][i]
        diff={k:changes_between(before[k],v) for k,v in d['after'].items() if before[k]!=v}
        if diff or d['declared'] or d['estimate'] or i=='R41':
            changes['curation'][i]=dict(group='hold' if i>='R45' else 'dev',delta=diff,basis=d['basis'],
                declarations=d['declared'],estimate=d['estimate'],strictTime=d['minutes'])
    for name,data in [('base',base),('queries',current)]:
        changes['queries'][name]={k:changes_between(prev[name].get(k,[]),v) for k,v in data.items()}
    write(OUT/'post_A_changes.json',changes)

def run():
    check_files(V/"original_8ce79fa",B_INPUTS)
    current=read(OUT/'extended.json')
    base=read(OUT/'base.json')
    ledger=read(OUT/'corrections.json')
    revisions(current,base,ledger)
    if not any((A/n).exists() for n in SEAL):
        write(OUT/'ai.json',dict(state='PENDING',scores=None))
        return
    meta,ev,labels,n=verify()
    cli=['-B','v12/score.py','review/g_v1.2/annotations.json']
    scored=subprocess.run([sys.executable,*cli],cwd=ROOT,capture_output=True,check=True)
    official=json.loads(scored.stdout)
    assert official['reference_sha256']==SEAL['annotations.json']
    raw=read(LOCK/'dev.json')|read(LOCK/'hold.json')
    group={r['id']:r['group'] for r in read(LOCK/'sample.json')['records'] if r['group']!='old'}
    assert set(group)==set(labels)==set(raw)==set(ledger)
    assert all(ledger[i]['before']==raw[i] for i in raw)
    counts=[]
    for split in ['dev','hold','all30']:
        ids=[i for i in group if split in ('all30',group[i])]
        for field in FIELDS:
            m=check_counts(raw,labels,ids,field,official['scores'][split][field])
            counts.append([split,field,*m.values()])
    with (OUT/'ai_metrics.tsv').open('w',encoding='utf8',newline='') as f:
        w=csv.writer(f,delimiter='\t',lineterminator='\n')
        w.writerow(['group','field','predicted','reference','tp','fp','fn','P','R','F1'])
        w.writerows(counts)
    with (OUT/'ai_errors.tsv').open('w',encoding='utf8',newline='') as f:
        w=csv.writer(f,delimiter='\t',lineterminator='\n',quoting=csv.QUOTE_ALL)
        w.writerow(['group','id','field','key_after_id','raw','A','line_text'])
        lines=read(PACK/'lines.json')
        for field in FIELDS:
            left,right=[index(r,group,field) for r in (raw,labels)]
            for key in sorted(left.keys()|right.keys()):
                if left.get(key)==right.get(key):continue
                i=key[0]
                vals=[json.dumps(a.get(key),ensure_ascii=False) for a in [left,right]]
                w.writerow([group[i],i,field,json.dumps(key[1:],ensure_ascii=False),*vals,lines[i][str(key[1])]])
    classes=read(OUT/'checks.json')['full']['classes']
    compounds=read(OUT/'compounds.json')
    details={}
    for i,r in ev.items():
        d=ledger[i]
        assert r['difficulty']==d['stars'][1]
        details[i]=dict(group=group[i],dietA=r['dietary_status'],quickA=r['quick_status'],
            timeA=r['claimed_time']['text'],timeLine=d['minutes'][0],strictMinutes=d['minutes'][1],
            estimate=d['estimate'],stars=d['stars'][1],listComplete=not d['basis'].startswith('?'),
            openProducts=[c['term'] for c in compounds if c['id']==i and not c['complete']],
            classes=[k for k,ids in classes.items() if i in ids],
            cq1={k:next(row[1:4] for row in current[k] if row[0]==i) for k in ('cq1a','cq1b')},
            cq2=any(row[0]==i for row in current['cq2']),
            correctedVsA={k:dict(correctedOnly=[v for v in vs if v not in labels[i][k]],
                                  referenceOnly=[v for v in labels[i][k] if v not in vs])
                          for k,vs in d['after'].items()})
    write(OUT/'ai_recipes.json',details)
    # Keep the raw reference's yes/vague/conflict labels. These are descriptive
    # comparisons; no reinterpretation as a binary gold set for CQ2 or CQ6.
    with (OUT/'ai_candidates.tsv').open('w',encoding='utf8',newline='') as f:
        w=csv.writer(f,delimiter='\t',lineterminator='\n',quoting=csv.QUOTE_ALL)
        w.writerow(['id','group','title','time_line','A_time','A_quick','A_diet','strict_minutes','estimate',
                    'stars','closed_list','open_products','CQ1a','CQ1b','CQ2','OWL_classes','basis'])
        for i,d in details.items():
            w.writerow([i,d['group'],ev[i]['title'],d['timeLine'],d['timeA'],d['quickA'],d['dietA'],
                        d['strictMinutes'],d['estimate'],d['stars'],d['listComplete'],','.join(d['openProducts']),
                        d['cq1']['cq1a'][0],d['cq1']['cq1b'][0],d['cq2'],','.join(d['classes']),ledger[i]['basis']])

    official.update(phase='A',reviewer=meta['reviewer'],strict_human_blind=False,seal=SEAL,
                    sealed=meta['sealed_at'],verifiedExcerptCount=n,independentRecount=True,
                    command='python '+' '.join(cli),exit=scored.returncode,knowledgeB='AI_REVIEWED_8ce79fa')
    write(OUT/'ai.json',official)
    assert verify()[3]==n
if __name__=='__main__':run()
