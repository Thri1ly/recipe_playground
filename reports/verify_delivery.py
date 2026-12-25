"""P3 交付快照核验。在根目录运行，不参与本体构建或验收判定。"""
from pathlib import Path
roots=[Path("reports/pilot"),Path("reports")]
import sys
sys.path.insert(0,'scripts')
from common import *
from html.parser import HTMLParser
import zipfile
class Check(HTMLParser):
 def __init__(self):
  super().__init__();self.ids=[];self.refs=[];self.ct=0
 def handle_starttag(self,t,attrs):
  a=dict(attrs)
  assert t not in ('script','link','iframe','img','object') and 'src' not in a and not any(k.startswith('on') for k in a), (t,a)
  if 'id' in a:self.ids.append(a['id'])
  if 'href' in a:
   assert a['href'].startswith('#'),a
   self.refs.append(a['href'][1:])
  if t=='details':self.ct+=1
guard=load('reports/iterations/pre_p3/guard.json')
for x,v in guard.items():assert digest(x)==v,x
print('protected inputs',len(guard))
summary={}
for d in roots:
 env=load(d/'environment.json');changed=[k for k,v in env['files'].items() if digest(k)!=v]
 assert not changed,changed
 p=d/'evaluation_report.html';h=read(p);md=read(d/'evaluation_report.md')
 a=Check();a.feed(h);a.close()
 print(d,p.stat().st_size,len(a.ids),len(a.refs),a.ct,digest(p))
 assert p.stat().st_size<512*1024 and set(a.ids)==set(a.refs) and len(a.ids)==len(set(a.ids))
 assert a.ct==sum(line.startswith('| --- |') for line in md.splitlines())
 assert all(s in md and s in h for s in ['PARTIAL','AI_REFERENCE_COMPARED','3e','R06×5','0/11','0/12','0/0' if d.name=='pilot' else '0/47','0/48' if d.name!='pilot' else '25/25','65','test_restatement_and_equal_doses'])
 st=load(d/'summary.json')
 assert st['exit']==int(read(d/'evaluation.exit'))==2 and st['pytest']=={'PASSED':65,'FAILED':0,'SKIPPED':0,'ERROR':0}
 t=load(d/'three_way.json')
 assert sorted(t['auxiliary']['ai'])==sorted(t['auxiliary']['system'])
 s={}
 for stage in ['pre','current']:
  s[stage]={k:sum(x['pairs'][k]['equal'] for x in t[stage].values()) for k in ['system_vs_g','system_vs_draft','draft_vs_g']}
 for k,v in t['current'].items():
  assert sorted(row['system'] for row in v['rows'] if row['system'])==sorted(load(d/'cq_diff.json')[k]['actual'])
  assert sorted(row['draft'] for row in v['rows'] if row['draft'])==sorted(load('tests/gold/expected'+('_pilot' if d.name=='pilot' else '')+'.json')[k])
  assert sorted(row['g'] for row in v['rows'] if row['g'])==sorted(load('review/g/expected'+('_pilot' if d.name=='pilot' else '')+'_g.json')[k])
 print(s)
 summary[str(d)]=dict(html_sha256=digest(p),html_bytes=p.stat().st_size,md_sha256=digest(d/'evaluation_report.md'),tables=a.ct,anchors=len(a.ids),local_links=len(a.refs),external_assets=0,environment_hashes_verified=len(env['files']),protected_hashes_verified=len(guard),counts=s,assessment=st)
if len(roots)==2:
 assert int(read('reports/rebuild.exit'))==2
 assert load('reports/pilot/ai_metrics.json')['pilot_4']==load('reports/ai_metrics.json')['pilot_4']
 save('reports/p3_verification.json',summary)
