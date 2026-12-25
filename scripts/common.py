import sys,os,subprocess,json,hashlib,re,csv,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
os.chdir(ROOT)
os.environ['PATH']=str(ROOT/'.tools')+os.pathsep+os.environ['PATH']
pilot='--pilot' in sys.argv or os.getenv('PILOT')=='1'
OUT=Path('reports/pilot' if pilot else 'reports')
ONT=OUT/'ontology' if pilot else Path('ontology')
DATA=OUT/'data' if pilot else Path('data')
for d in OUT,ONT,DATA:d.mkdir(parents=True,exist_ok=True)
SEL=Path('data/selected_recipes')
MF=Path('data/corpus_manifest.json')
GOLD=Path('tests/gold')
def read(p):return Path(p).read_text('utf8')
def load(p):return json.loads(read(p))
def save(p,s):
 Path(p).write_text(s if isinstance(s,str) else json.dumps(s,ensure_ascii=False,indent=2),encoding='utf8',newline='\n')
def sha(b):return hashlib.sha256(b).hexdigest()
def digest(p):return sha(Path(p).read_bytes())
def rows():
 for r in load(MF)['records']:
  if pilot and not r['pilot']:continue
  p=SEL/r['source_path']
  assert digest(p)==r['sha256'],p
  yield r,read(p).splitlines()
def table(p,head,items):
 with open(p,'w',encoding='utf-8-sig',newline='') as f:
  w=csv.writer(f);w.writerow(head.split());w.writerows(items)
def stage(name,start,**kw):
 save(OUT/(name+'.json'),dict(argv=sys.argv,elapsed=round(time.monotonic()-start,3),manifest=digest(MF),script=digest(sys.argv[0]),exit=0,**kw))
