import sys,pytest
from pathlib import Path
sys.path[:0]=[str(Path('scripts').absolute()),str(Path('tests/fixtures').absolute())]
from build import *
from queries import query,params,compare
java=pytest.mark.skipif(not shutil.which('java'),reason='Java missing')
def fail(g,x,component,path=None,msg=None):
 ok,sg,summary=raw_validate(g)
 assert not ok
 assert any((v,SH.focusNode,x) in sg and (v,SH.sourceConstraintComponent,SH[component+'ConstraintComponent']) in sg and (not path or (v,SH.resultPath,path) in sg) and (not msg or (v,SH.resultMessage,L(msg)) in sg) for v in sg.subjects(T,SH.ValidationResult)),summary
def setv(g,x,p,v):g.set((x,p,v if isinstance(v,URIRef) else L(v)))
def test_annotations():
 g=graph().parse(ONT/'recipe_full.ttl')+graph().parse(ONT/'recipe_nutrition_psv.ttl')
 names=set()
 for t in [OWL.Class,OWL.ObjectProperty,OWL.DatatypeProperty,OWL.NamedIndividual]:
  for x in g.subjects(T,t):
   if not isinstance(x,URIRef):continue
   assert str(x).startswith(str(R)) and x not in names
   names.add(x)
   assert {'zh','en'}<={v.language for v in g.objects(x,RDFS.label)}
   if t!=OWL.NamedIndividual:
    assert any(v.language=='zh' for v in g.objects(x,RDFS.comment))
    assert re.fullmatch('[A-Z][A-Za-z0-9]*' if t==OWL.Class else '[a-z][A-Za-z0-9]*',short(x))
 for k,z,parent,group,d in spec('classes'):
  if parent!='-':assert (R[k],RDFS.subClassOf,R[parent]) in g
 assert not list(g.triples((R.CompoundIngredient,RDFS.subClassOf,R.AtomicIngredient)))
 assert list(g.objects(None,OWL.imports))==[IRI]
 assert not any('fixture' in str(x) for x in names)
 assert set(g.subjects(T,R.Recipe))=={R[r['id']] for r,ls in rows()}
 assert not any(list(g.subjects(T,R[c])) for c in CLASSES)
 closures(g)
@java
def test_baseline():
 for k in ['core','extension','full']:
  j=load(OUT/(k+'.reasoning.json'));assert j['consistent'] and j['isomorphic'] and not j['unsatisfiable']
 g=graph().parse(ONT/'recipe_inferred.ttl')
 j=load(OUT/'full.reasoning.json')
 for c in CLASSES:assert sorted(map(short,g.subjects(T,R[c])))==j['classes'][c]
 for rec in g.subjects(T,R.Recipe):
  for y in explicit(g,rec,R.usesIngredient):assert (rec,R.usesIngredient,y) in g and (y,R.usedInRecipe,rec) in g
def test_fixture_valid():
 ok,_,msg=raw_validate(fixture_graph());assert ok,msg
@pytest.mark.parametrize('case',['steps','stars','negative','range','mixed','noUsage','noRef','self','two','three','cross','duplicate','unproved','conflict'])
def test_reject(case):
 g=fixture_graph()
 if case=='steps':
  g.remove((F.r,R.hasStep,None));fail(g,F.r,'MinCount',R.hasStep)
 elif case=='stars':
  setv(g,F.r,R.difficultyLevel,9);fail(g,F.r,'MaxInclusive',R.difficultyLevel)
 elif case=='negative':
  setv(g,F.q1,R.amount,Decimal(-1));fail(g,F.q1,'MinExclusive',R.amount)
 elif case=='range':
  g.remove((F.q1,R.amount,None));setv(g,F.q1,R.quantityKind,'Range')
  add(g,F.q1,lower=Decimal(2),upper=Decimal(1));fail(g,F.q1,'LessThanOrEquals',R['lower'])
 elif case=='mixed':
  add(g,F.q1,description='适量');fail(g,F.q1,'Xone')
 elif case in ('noUsage','noRef'):
  x,p=(F.r,R.hasIngredientUsage) if case=='noUsage' else (F.u1,R.refersToIngredient)
  g.remove((x,p,None))
  with pytest.raises(ValueError,match=short(p)):closures(g,True)
  fail(g,x,'MinCount',p)
 elif case in ('self','two','three'):
  edge(g,dict(self=F.A,two=F.B,three=F.C)[case],F.A);fail(g,F.A,'SPARQL',msg='cycle')
 elif case=='cross':
  add(g,F.other,hasStep=F.X);edge(g,F.A,F.X);fail(g,F.A,'SPARQL',msg='crossRecipe')
 elif case=='duplicate':
  setv(g,F.D,R.stepIndex,1);fail(g,F.D,'SPARQL',msg='duplicateIndex')
 elif case=='unproved':
  g.remove((F.A,R.edgeEvidence,None));fail(g,F.A,'SPARQL',msg='missingEdgeProof')
 else:
  add(g,F.base,hasAssessment=F.bad);add(g,F.bad,a=R.Assessment,target='peanut',status='present',basis='另一证据')
  fail(g,F.base,'SPARQL',msg='conflictingEvidence')
@java
@pytest.mark.parametrize('case,expected,status',[
 ('unknown','Q','U'),('chicken','QM','N'),('peanut','QVTX','N'),('whole','QVTX','Y'),('egg','QT','N'),('mushroom','QVTX','Y'),('nested','Q','U'),('nestedMeat','QM','N'),('partialPeanut','Q','N'),('unverified','QVTX','U'),('pending','Q','U'),('open','Q','U')])
def test_diet(case,expected,status):
 g=fixture_graph(case)
 if case=='open':
  g.remove((F.r,T,next(x for x in g.objects(F.r,T) if isinstance(x,BNode))))
  with pytest.raises(ValueError,match='enumeration'):closures(g)
 if case.startswith('nested'):assert not closures(g)['sauce']
 if case=='pending':assert not closures(g)['r']
 h=infer(g);v,_=view(g,h)
 got={k for k,c in zip('QVTMX',CLASSES) if (F.r,T,R[c]) in v}
 assert got==set(expected)
 assert query(v,'cq1a',['peanut'])[0][1]==status
 assert len(query(v,'cq2',[20,2]))==1
 if case=='egg':assert (F.r,T,R.NonVeganRecipe) in h
def test_wrong_enum():
 g=fixture_graph();a=next(o for o in g.objects(F.r,T) if isinstance(o,BNode));head=g.value(g.value(a,OWL.allValuesFrom),OWL.oneOf)
 setv(g,head,RDF.first,F.wrong)
 with pytest.raises(ValueError,match='r enumeration'):closures(g)
@java
def test_inconsistency_and_recovery():
 g=fixture_graph('egg');g.add((F.r,T,R.VeganRecipe))
 with pytest.raises(ow.OwlReadyInconsistentOntologyError):infer(g)
 g.remove((F.r,T,R.VeganRecipe));assert (F.r,T,R.VegetarianRecipe) in infer(g)
@java
def test_time():
 g=fixture_graph()
 for i,(n,d) in enumerate([(19,2),(20,2),(21,2),(20,3),(None,2),(None,2)]):
  x=F['time'+str(i)];add(g,x,a=R.Recipe,difficultyLevel=d,timeSource='fx')
  if n:add(g,x,totalTimeMinutes=Decimal(n))
  if i==4:add(g,x,estimatedTimeMinutes=Decimal(18))
 h=infer(g)
 assert {short(x) for x in h.subjects(T,R.QuickRecipe)}=={'time0','time1','time3','r'}
 assert {r[0] for r in query(h,'cq2',[20,2])}=={'time0','time1','r'}
@pytest.mark.parametrize('case,expected',[('knife','Y'),('and','N'),('or','Y'),('unknown','U')])
def test_equipment(case,expected):
 g=fixture_graph()
 if case=='or':
  add(g,F.r,hasEquipmentPlan=F.alt);add(g,F.alt,a=R.EquipmentPlan,compatible=True,planComplete=True,requiresEquipment=F.Oven);add(g,F.Oven,a=R.HeatCookware)
 else:
  add(g,F.plan,requiresEquipment=F.other);add(g,F.other,a=dict(knife=R.PrepTool,unknown=R.Equipment).get(case,R.HeatCookware))
 assert [r[2] for r in query(g,'cq3',F.Wok)]==[expected]
@java
def test_paths_reverse_empty():
 g=fixture_graph('twice');h,_=view(g,infer(g))
 assert query(h,'cq4',[F.r,F.C])==[['r','A','indirect'],['r','B','direct'],['r','D','direct']]
 assert (F.D,R.precedes,F.B) not in h
 assert [(r[1],r[4],r[7]) for r in query(h,'cq5',F.base)]==[('u1','1','克'),('u3','3','克')]
 assert query(h,'cq5',F.absent)==[]
 assert not compare('cq5',[],[])['changed']
def test_missing_robot(tmp_path):
 assert robot('none',tmp_path/'out','absent-robot-for-fixture')=='SKIP'
 assert state(['SKIP','PASS'])=='PARTIAL' and state(['SKIP','FAIL'])=='FAIL'
@pytest.mark.skipif(not shutil.which('robot'),reason='no ROBOT')
def test_dl_negative(tmp_path):
 g=graph().parse(ONT/'recipe_core.ttl');g.add((R.precedes,T,OWL.IrreflexiveProperty))
 file=tmp_path/'invalid.ttl';ttl(g,file);out=OUT/'invalid-dl.txt'
 assert robot(file,out)=='FAIL'
 assert 'precedes' in read(out) and 'Irreflexive' in read(out)
@java
def test_queries():
 d=load(OUT/'cq_diff.json')
 assert d.keys()==params.keys()
 for k,r in d.items():
  assert not any(r[x] for x in ['duplicates','gold_duplicates'])
  if load(GOLD/'review.json')['state']=='frozen':assert not any(r[x] for x in ['missing','extra','changed'])
  if k in ('cq1a','cq1b','cq3'):assert len(r['actual'])==len(list(rows()))
 assert compare('cq5',[['a','b'],['a','b']],[])['duplicates']
 assert compare('cq3',[['a','b','U']],[['a','b','Y']])['changed']

def test_source_coverage():
 lines={r['source_path']:ls for r,ls in rows()}
 for e in load(DATA/'evidence.json'):
  assert e['raw_text']=='\n'.join(lines[e['source_path']][e['line_start']-1:e['line_end']])
 with (DATA/'target_coverage.csv').open(encoding='utf-8-sig') as f:
  targets=list(csv.DictReader(f))
 assert len(targets)==len(lines)*5
 for x in targets:
  assert x['assessments']
  assert x['status']==('present' if x['hits'] else 'unknown' if x['gaps'] else 'verifiedAbsent')
def test_range_pass():
 g=fixture_graph()
 g.remove((F.q1,R.amount,None));setv(g,F.q1,R.quantityKind,'Range')
 add(g,F.q1,lower=Decimal(1),upper=Decimal(2))
 assert raw_validate(g)[0]
def test_missing_quantity_path():
 g=fixture_graph()
 g.remove((F.u1,R.hasQuantity,None))
 fail(g,F.u1,'MinCount',R.hasQuantity)
del XSD

@pytest.mark.parametrize('case', ['pair','equal','withReason','onlyMin','onlyMax','reverse','zeroMin','zeroMax','negativeMin','negativeMax','andSize'])
def test_serving_bounds(case):
 g=fixture_graph()
 if case!='andSize':g.remove((F.r,R.servingSize,None))
 if case!='onlyMax':add(g,F.r,servingMin={'zeroMin':0,'negativeMin':-1,'reverse':4,'equal':3}.get(case,2))
 if case!='onlyMin':add(g,F.r,servingMax={'zeroMax':0,'negativeMax':-1}.get(case,3))
 if case=='withReason':add(g,F.r,servingUnknown='仅有区间')
 if case in ('pair','equal','withReason'):
  ok,_,msg=raw_validate(g);assert ok,msg
 elif case=='reverse':fail(g,F.r,'LessThanOrEquals',R.servingMin)
 elif case.startswith(('zero','negative')):fail(g,F.r,'MinExclusive',R.servingMin if case.endswith('Min') else R.servingMax)
 else:fail(g,F.r,'Xone')

def test_unverified_alternatives():
 g=fixture_graph()
 setv(g,F.plan,R.requiresEquipment,F.Oven);add(g,F.Oven,a=R.HeatCookware)
 assert query(g,'cq3',F.Wok)==[['r','plan','N','Oven']]
 setv(g,F.r,R.plansComplete,False)
 assert query(g,'cq3',F.Wok)==[['r','plan','U','Oven']]

@java
def test_only_animal_superclass():
 g=fixture_graph()
 g.remove((F.salt,T,R.MineralOrWaterIngredient))
 add(g,F.salt,a=R.AnimalIngredient)
 assert raw_validate(g)[0]
 h=infer(g)
 assert (F.r,T,R.NonVeganRecipe) in h
 for c in (R.MeatRecipe,R.VeganRecipe,R.VegetarianRecipe):assert (F.r,T,c) not in h
 for c in (R.AnimalFleshIngredient,R.OtherAnimalIngredient,R.EggOrDairyIngredient):assert (F.salt,T,c) not in h
 v,_=view(g,h)
 assert query(v,'cq1a',['peanut'])[0][1]=='N'

def test_draft_status():
 from queries import comparison_status
 for frozen,same,changed in [(False,'DRAFT_MATCH','PENDING'),(True,'PASS','FAIL')]:
  assert comparison_status(compare('cq2',[],[]),frozen)==same
  assert comparison_status(compare('cq2',[['a']],[]),frozen)==changed
 assert state(['DRAFT_MATCH','PASS'])=='PARTIAL'

def test_diagnostics():
 from diagnostics import calculate
 g=graph().parse(ONT/'recipe_full.ttl')
 diff=load(OUT/'cq_diff.json')
 data=calculate(g,diff,params,load(OUT/'full.reasoning.json')['classes'])
 assert len(data['quantities'])==len(list(g.subjects(T,R.IngredientUsage)))
 assert set().union(*map(set,data['equipment'].values()))==set(data['screening']['cq3']['U'])
 assert all(a['rate']=='N/A' for a in data['formal'].values())
 for k,v in data['screening'].items():
  assert len(v['Y'])+len(v['N'])+len(v['U'])==len(list(rows()))
  if v['evidence_gaps']:
   i=v['evidence_gaps'][0]
   diff[k]['actual'].append([i,'x','Y'] if k=='cq3' else [i,'Y'])
   rerun=calculate(g,diff,params,load(OUT/'full.reasoning.json')['classes'])
   assert i in rerun['screening'][k]['released_with_gaps']

@java
@pytest.mark.parametrize('choice,want',[('added','N'),('pending','U'),('omitted','U')])
def test_optional_alliums(choice,want):
 g=fixture_graph('unknown')
 # 保留成分未知的酱，替换香菇为明确蒜或保留为单独候选，不混合方案。
 if choice=='added':
  g.remove((F.base,RDFS.label,None));lab(g,F.base,'蒜','Garlic')
  g.remove((F.base,T,R.FungiIngredient));add(g,F.base,a=R.PlantIngredient)
  setv(g,F.u1,R.isOptional,True)
  add(g,F.base,hasAssessment=F.hit);add(g,F.hit,a=R.Assessment,target='garlic',status='present',basis='明确加入')
 if choice=='pending':
  add(g,F.r,candidate='蒜')
  setv(g,F.r,R.ingredientListComplete,False)
  for t in list(g.objects(F.r,T)):
   if (t,OWL.onProperty,R.usesIngredient) in g:g.remove((F.r,T,t))
 closures(g)
 assert raw_validate(g)[0]
 h,_=view(g,infer(g))
 assert query(h,'cq1a',params['cq1a'])[0][1]=='U'
 assert query(h,'cq1b',params['cq1b'])[0][1]==want
 if choice=='added':assert query(h,'cq1b',params['cq1b'])[0][3]=='蒜'

def test_ai_reference_integrity():
 from ai_review import percent
 d=load(OUT/'three_way.json')
 assert d['parameters']==params and d['identity'].startswith('g (AI')
 for k,section in d['current'].items():
  assert len(section['rows'])==len({tuple(v['key']) for v in section['rows']})
  assert sorted(v['system'] for v in section['rows'] if v['system'])==sorted(load(OUT/'cq_diff.json')[k]['actual'])
 assert percent(0,0)=='N/A' and percent(1,32)=='3.13%'
 assert load(OUT/'ai_evidence.json')['audit']['quotes_verified']==108
 for name,s in load(OUT/'ai_metrics.json').items():
  for key,r in s['self_report'].items():
   v=s['pre'][key] if key in s['pre'] else s['pre']['screening'][key]
   assert v['pct']==percent(v['n'],v['d']) and r['pct']==percent(r['n'],r['d'])
  assert len(s['current']['events'])==s['current']['accounted']['d']
  by_recipe=s['markdown_targets']['phase_A_by_recipe']
  assert sum(by_recipe.values())==s['current']['screening']['targets']['d']
  assert len(s['current']['target_cells'])==len(by_recipe)*5
  assert [(x,y,z) for x,y,z,_ in s['pre']['target_cells']]==[(x,y,z) for x,y,z,_ in s['current']['target_cells']]

@java
def test_source_specific_boundaries():
 g=graph().parse(ONT/'recipe_inferred.ttl')
 if pilot:
  assert (R.R08_S01,R.directlyPrecedes,R.R08_S04) in g and (R.R08_S03,R.directlyPrecedes,R.R08_S05) in g
  return
 raw={r['id']:ls for r,ls in rows()}
 oils={v[1]:v for v in query(g,'cq5',params['cq5'])}
 assert oils['R01_U28'][4:8]==['2','','','ml'] and oils['R02_U24'][4:8]==['15','','','ml']
 assert len([a for a in oils if a.startswith('R02_')])==1 and '15 ml 食用油' in raw['R02'][33]
 assert not list(g.objects(R.R12,R.totalTimeMinutes)) and (R.R12,T,R.QuickRecipe) not in g
 assert (R.R19,R.usesIngredient,R.I50) in g and (R.I50,T,R.AnimalFleshIngredient) in g and (R.R19,T,R.MeatRecipe) in g
 assert (R.I51_R19,T,R.CompoundIngredient) in g and (R.I51_R19,R.componentListComplete,L(False)) in g
 assert not any((R.I51_R19,T,t) in g for t in [R.AnimalFleshIngredient,R.EggOrDairyIngredient,R.AnimalIngredient])
 assert all((R['R23_U'+str(i)],R.usedAt,R.R23_S13) in g for i in (15,16,17))
 for x in [R.R04_S08,R.R05_S07,R.R20_S07,R.R22_S08,R.R23_S14]:assert (x,T,R.CookingStep) not in g


@java
@pytest.mark.parametrize('times',[1,2])
def test_restatement_and_equal_doses(times):
 g=fixture_graph('twice' if times==2 else 'mushroom')
 g.remove((F.base,RDFS.label,None));lab(g,F.base,'食用油','Cooking oil')
 g.remove((F.base,T,R.FungiIngredient));add(g,F.base,a=R.PlantIngredient)
 add(g,F.ml,a=R.Unit);lab(g,F.ml,'ml')
 for u,q,step in [(F.u1,F.q1,F.A),(F.u3,F.q3,F.B)][:times]:
  setv(g,u,R.role,'辅料')
  setv(g,u,R.usageEvidence,'清单及操作同一投放' if u==F.u1 else '后续另加')
  setv(g,u,R.usedAt,step)
  setv(g,q,R.amount,Decimal(15));setv(g,q,R.hasUnit,F.ml)
  setv(g,q,R.rawQuantityText,'食用油 15 ml')
  setv(g,step,R.stepText,'加入 15 ml 食用油' if u==F.u1 else '再加入 15 ml 食用油')
 assert raw_validate(g)[0]
 h,_=view(g,infer(g))
 assert [(r[1],r[4],r[7]) for r in query(h,'cq5',F.base)]==[('u1','15','ml'),('u3','15','ml')][:times]

