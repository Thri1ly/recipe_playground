from model import *
suffix='_pilot' if pilot else ''
params=load(GOLD/('parameters'+suffix+'.json'))
cols=dict(cq1a='id status reason hits evidence',cq1b='id status reason hits evidence',cq2='id minutes stars source',cq3='id plan status heat',cq4='id step kind',cq5='id usage role kind value lo hi unit raw',cq6='id class')
keys={k:(1 if k in ['cq1a','cq1b','cq2'] else 2) for k in cols}
def val(v):
 if v is None:return ''
 if isinstance(v,URIRef):return short(v)
 if isinstance(v.value,Decimal):return format(v.value.normalize(),'f')
 return str(v)
def ref(x):return x if isinstance(x,URIRef) else R[x]
def query(g,k,p,log=False):
 s=read(next(Path('tests/queries').glob(k[:3]+'_*.rq')))
 bind={}
 if k.startswith('cq1'):s=s.replace('"peanut" "shrimp"',' '.join(L(x).n3() for x in p))
 if k=='cq2':bind=dict(limitTime=L(p[0]),limitStars=L(p[1]))
 if k=='cq3':bind=dict(wok=ref(p))
 if k=='cq4':bind=dict(id=ref(p[0]),critical=ref(p[1]))
 if k=='cq5':bind=dict(ingredient=ref(p))
 if k=='cq6':s=re.sub(r'VALUES \?class \{.*?\}', 'VALUES ?class { '+' '.join('rec:'+x for x in p)+' }',s)
 raw=list(g.query(s,initBindings=bind))
 if log:save(OUT/(k+'.rows.json'),[[val(v) for v in row] for row in raw])
 if k.startswith('cq1'):
  groups=defaultdict(list)
  for row in raw:groups[val(row.id)].append(row)
  out=[]
  for id,rs in groups.items():
   hits=sorted(set(str(r.ingredient) for r in rs if r.animal or str(r.status)=='present'))
   good=all(r.vegan and str(r.status)=='verifiedAbsent' for r in rs)
   st='N' if hits else 'Y' if good else 'U'
   out.append([id,st,dict(N='冲突',Y='证据完整',U='证据不足')[st],','.join(hits),str(rs[0].evidence)])
  return sorted(out)
 if k=='cq3':
  groups=defaultdict(list);allplans=defaultdict(list)
  for row in raw:groups[val(row.id),val(row.plan)].append(row)
  for (id,plan),rs in groups.items():
   heat=sorted(set(val(r.tool) for r in rs if r.heat))
   ok=rs[0].complete and all(not r.tool or r.heat or r.prep for r in rs)
   st='N' if not rs[0].compatible else 'U' if not ok else 'Y' if len(heat)==1 and any(r.wanted and r.heat for r in rs) else 'N'
   allplans[id].append([id,plan,st,','.join(heat),bool(rs[0].verified)])
  out=[]
  for id,a in allplans.items():
   yes=[v for v in a if v[2]=='Y']
   if not yes and any(v[2]=='U' or not v[4] for v in a):
    for v in a:v[2]='U'
   out.extend(v[:4] for v in yes or a)
  return sorted(out)
 return sorted([[val(v) for v in row] for row in raw])
def compare(k,a,e):
 def key(row):return tuple(row[:keys[k]])
 ac={key(v):v for v in a};ec={key(v):v for v in e}
 return dict(actual=a,expected=e,count=[len(a),len(e)],duplicates=[x for x,n in Counter(map(key,a)).items() if n>1],gold_duplicates=[x for x,n in Counter(map(key,e)).items() if n>1],missing=[ec[x] for x in ec.keys()-ac.keys()],extra=[ac[x] for x in ac.keys()-ec.keys()],changed=[[ec[x],ac[x]] for x in ac.keys()&ec.keys() if ec[x]!=ac[x]])
def comparison_status(result,frozen):
 mismatch=any(result[k] for k in ['changed','extra','missing','duplicates','gold_duplicates'])
 if frozen:return 'FAIL' if mismatch else 'PASS'
 return 'PENDING' if mismatch else 'DRAFT_MATCH'
def execute(g,frozen=False):
 gold=load(GOLD/('expected'+suffix+'.json'))
 results={k:compare(k,query(g,k,p,True),gold[k]) for k,p in params.items()}
 for d in results.values():d['status']=comparison_status(d,frozen)
 save(OUT/'cq_diff.json',results)
 by={c:{x for x,k in results['cq6']['actual'] if k==c} for c in params['cq6']}
 assert by['QuickRecipe'] & by['VeganRecipe']==by['QuickVeganRecipe']
 return results
if __name__=='__main__':
 for k,d in execute(graph().parse(ONT/'recipe_inferred.ttl')).items():print(k,d['actual'][:6],d['missing'],d['changed'])
