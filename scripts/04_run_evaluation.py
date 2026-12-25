from engine import *
from queries import execute,params,suffix
import ai_review
import platform,traceback,zipfile
import importlib.metadata as meta
ai={};start=time.monotonic();st={};diff={};error='';counts={}
def version(*args):
 if shutil.which(args[0]):
  v=subprocess.run([shutil.which(args[0]),*args[1:]],capture_output=True)
  return (v.stdout+v.stderr).decode('utf8','replace').strip()
 return 'missing'
try:
 j=Path(ow.__file__).parent/'hermit/HermiT.jar'
 manifest=zipfile.ZipFile(j).read('META-INF/MANIFEST.MF').decode()
 env=dict(os=platform.platform(),python=sys.version,executable=sys.executable,dependencies={x.metadata['Name']:x.version for x in meta.distributions()},java=version('java','-version'),robot=version('robot','--version'),hermit=re.search('Implementation-Version: (.*)',manifest)[1].strip(),jar=digest(j),commit=load(MF)['commit_sha'],argv=sys.argv,parameters=params,mode='pilot' if pilot else 'full',created=time.strftime('%Y-%m-%d %H:%M:%S %z'),files={str(p):digest(p) for pattern in ['scripts/*.py','tests/queries/*.rq','tests/*.py','tests/fixtures/*.py','docs/0[1-5]*','data/annotations.txt','data/ingredients.tsv','data/corpus_manifest.json','requirements.txt','.tools/robot.jar','PLAN.md','rebuild.ps1'] for p in Path().glob(pattern)})
 save(OUT/'environment.json',env)
 if shutil.which('robot') and shutil.which('java'):
  assert command([shutil.which('robot'),'validate-profile','--help'],OUT/'robot-preflight')['exit']==0
 review=load(GOLD/'review.json')
 for k,h in (review.get('frozen') or review['draft_sha256']).items():
  if k!='checklist.csv':assert digest(GOLD/k)==h,k
 st['独立人工审校']='PASS' if review['state']=='frozen' and review['reviewer'] and review['frozen'] else 'PENDING'
 v=checks(st)
 if v is not None:
  diff=execute(v,st['独立人工审校']=='PASS')
  ai=ai_review.run(diff,v)
  st['CQ 比对']=next(x for x in ['FAIL','PENDING','DRAFT_MATCH','PASS'] if any(d['status']==x for d in diff.values()))
  os.environ['PILOT']=str(int(pilot))
  run=command([sys.executable,'-m','pytest','-v','tests/test_ontology.py'],OUT/'pytest')
  out=read(OUT/'pytest.stdout')
  counts={k:sum(1 for l in out.splitlines() if l.startswith('tests/') and ' '+k in l) for k in ['PASSED','FAILED','SKIPPED','ERROR']}
  st['pytest']='FAIL' if run['exit'] else 'SKIP' if counts['SKIPPED'] else 'PASS'
 else:st['pytest']='SKIP'
except Exception:
 error=traceback.format_exc();print(error);st['执行异常']='FAIL'
result=state(st.values());code=dict(PASS=0,FAIL=1,PARTIAL=2)[result]
summary=dict(ai_review=ai,result=result,exit=code,checks=st,seconds=round(time.monotonic()-start,2),pytest=counts,error=error)
save(OUT/'evaluation.exit',str(code));save(OUT/'summary.json',summary);print(summary,flush=True)
save(OUT/'evaluation_report.md','# '+result+'\n\n'+json.dumps(summary,ensure_ascii=False,indent=2))
from report import render
render(summary,diff)
sys.exit(code)
