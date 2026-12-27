"""Focused acceptance and negative controls. Never use AI files for engineering checks."""
import pytest
from summary import *
from nutrition import calculate,D
from equipment import fit,configs
from score import sets,measure,PACK,score
from knowledge import common,conditional

@pytest.fixture(scope='module')
def results():return read(OUT/'extended.json')

def test_preserve():
    d=summary()
    assert d['old']['size']==24 and d['new']['size']==30 and d['hold']['size']==10
    for k in ['cq1a','cq1b']:
        for row in read(OUT/'transitions.json'):
            if row['cq']==k and row['base'][1]=='U':
                assert row['extended'][1]!='Y'

def test_grouped_and_no_product_leak(results):
    assert len(set(r['source_path'] for r in sample))==len(set(r['sha256'] for r in sample))==54
    assert {r[0] for r in results['dishes']}=={'蒸米饭','鸡蛋羹','蛋挞'}
    for dish in {r['dish'] for r in sample}:assert len({r['group'] for r in sample if r['dish']==dish})==1
    assert '老干妈' not in common and '老干妈' in conditional
    assert next(r[1] for r in results['cq1a'] if r[0]=='R22')=='U'
    assert next(r[1] for r in results['cq1a'] if r[0]=='R12')=='N'
    assert all(not r['complete'] for r in read(OUT/'compounds.json'))
    assert all(r[0]!='R37' for r in results['cq2'])

def test_scores():
    assert score()['scores'] is None
    assert measure(set(),set())['F1'] is None
    assert measure({1,2},{1,3})['F1']==0.5
    assert measure({1},set())['R'] is None
    ex={'R25':dict(events=[[26,1,'白菜','300','g']],equipment=[],steps=[[36]])}
    assert len(sets(ex,ex)['joint'])==1
    ex['R25']['events']*=2
    with pytest.raises(AssertionError):sets(ex,ex)
    with pytest.raises(AssertionError):score(PACK/'annotations.json')

@pytest.mark.parametrize('cfg,job,state',[
    ('oven','热风烤220','U'),('oven','热风烤250','N'),('wok','热风烤180','N'),
    ('steamKit','蒸:盘28','N'),('steamKit','蒸','U'),('pot','焖','U'),('pot','焖+热油','N'),
    ('pot','煮:500','Y'),('pot','煮:5500','N'),('wok','煮:500','U')])
def test_fit(cfg,job,state):
    assert fit(configs[cfg],job)[0]==state

def test_missing_parts():
    assert fit(dict(configs['oven'],attachments=[]),'热风烤220')[0]=='U'
    assert fit(dict(configs['pot'],source=None),'煮:500')[0]=='U'
    assert fit(dict(configs['pot'],attachments=[]),'焖')[0]=='U'

@pytest.mark.parametrize('name,unit',[('盐','勺'),('牛奶','ml'),('蒜','个'),('香油','g'),('食用油','ml')])
def test_no_guess(name,unit):
    assert 'missing' in calculate('other',name,D(1),D(1),unit)

def test_recompute(results):
    r=read(OUT/'contributions.json')
    assert len(results['cq7'])==54
    assert sum(v['status']=='complete' for v in r.values())>=5
    assert calculate('R45_U33','牛奶',D(200),D(200),'ml')['massG']==[200,200]
    assert calculate('xx','鸡蛋',D(1),D(2),'个')['massG']==[38,126]
    assert calculate('xx','蒜',D(2),D(3),'瓣')['massG']==[6,9]
    with pytest.raises(AssertionError):calculate('xx','水',D(4),D(3),'g')
    # Independent arithmetic from SR fields. Raw egg range and two other foods in R48.
    assert list(map(D,r['R48']['subtotal']['kcal']))==[D('1.14')*143+D('.1')*61+D('.05')*717,D('1.89')*143+D('.1')*61+D('.05')*717]
    assert list(map(D,r['R13']['subtotal']['kcal']))==[378,378]
    assert list(map(D,r['R33']['subtotal']['carbG']))==[D('99.98')]*2
    assert list(map(D,r['R17']['subtotal']['kcal']))==[148,185]
    assert r['R17']['status']=='partial'
    for i,status,n,total,*values in results['cq7']:
        assert status==r[i]['status'] and int(n)==r[i]['covered'] and int(total)==len(r[i]['contributions'])
        if not int(n):assert not any(values) and r[i]['subtotal'] is None
        else:assert list(map(D,values))==[D(v) for pair in r[i]['subtotal'].values() for v in pair]

def test_bad_line():
    g=facts()
    g.set((R.R25_U26,R.usageEvidence,L('R26:26')))
    with pytest.raises(AssertionError):audit(g)

def test_knowledge_isolation():
    base=graph().parse(OUT/'base.ttl')
    extra=graph().parse(OUT/'knowledge.ttl')
    assert isomorphic(base+extra,graph().parse(OUT/'full.ttl'))
    assert not any(extra.triples((None,R.componentListComplete,None)))
    assert all(str(v)=='unknown' for v in extra.objects(None,R.status))
    assert all(str(v).startswith('K') and str(v) in sources for v in extra.objects(None,X.citation))
    assert len(set(base.subjects(T,R.Recipe)))==54
    assert all(str(k) in sources for k in base.objects(None,X.citation))

def test_blank_integrity():
    m=read(PACK/'manifest.json')
    assert m['records']==[r for r in sample if r['group']!='old']
    assert m['commit']==read(LOCK/'sample.json')['commit']
    assert set(read(PACK/'annotations.json'))=={r['id'] for r in m['records']}
    assert all(not any(r.values()) for r in read(PACK/'annotations.json').values())
    assert read(PACK/'parameters.json')==params

def test_scenario_separation(results):
    scenario_rows=read(OUT/'scenarios.json')
    assert any(r['id']=='R22' and r['assume']=='B01' and r['base']=='U' and r['status']=='N' for r in scenario_rows)
    assert all(r['status']==r['base'] or r['status']=='N' for r in scenario_rows)
    assert len(results['cq3b'])==len({tuple(r[:2]) for r in results['cq3b']})==216

def test_time_and_mass_limits():
    r=read(OUT/'contributions.json')
    assert list(map(D,r['R04']['subtotal']['kcal']))==[D('113.4')]*2
    assert r['R53']['subtotal'] is None
    assert all(row['quantity'] for x in r.values() for row in x['contributions'] if row['kind']=='Range')
    assert all(row.get('approx') or row.get('missing') for x in r.values() for row in x['contributions'])
    assert all(c['minutes'][1] is None for i,c in read(OUT/'corrections.json').items() if i in ['R29','R36','R37','R53'])

@pytest.mark.parametrize('error',['hash','line','configuration','vector','subtotal'])
def test_shapes(error):
    g=graph()
    if error=='hash':
        x=R.Demo;g.add((x,T,R.Recipe));put(g,x,X.sha256,'bad')
    elif error=='line':
        x=R.Input;g.add((x,T,R.IngredientUsage));put(g,x,R.usageEvidence,'R01:0')
    elif error=='configuration':
        x=X.Bad;g.add((x,T,X.Configuration));put(g,x,X.slots,0)
    elif error=='vector':
        x=X.Food;g.add((x,T,X.Contribution));put(g,x,X.omitted,'缺');put(g,x,X.kcalLow,D(0))
    else:
        x=X.BatchX;g.add((x,T,X.Batch));put(g,x,X.total,1);put(g,x,X.covered,2)
    ok,sg,txt=validate(g,shacl_graph=graph().parse(V/'shapes.ttl'))
    assert not ok and x in sg.objects(None,SH.focusNode)
    if error in ['hash','line','configuration','subtotal']:
        assert dict(hash=X.sha256,line=R.usageEvidence,configuration=X.slots,subtotal=X.covered)[error] in sg.objects(None,SH.resultPath)
    else:assert SH.XoneConstraintComponent in sg.objects(None,SH.sourceConstraintComponent)

@pytest.mark.parametrize("i,strict,vegan,a,b", [
    ("R25",True,False,"U","U"),("R26",True,False,"U","N"),
    ("R37",False,True,"Y","Y"),("R49",False,False,"U","U"),
    ("R33",False,True,"Y","Y"),("R35",False,True,"Y","Y")])
def test_candidate_boundaries(results,i,strict,vegan,a,b):
    assert any(row[0]==i for row in results["cq2"])==strict
    assert ([i,"VeganRecipe"] in results["cq6"])==vegan
    assert [i,"QuickVeganRecipe"] not in results["cq6"]
    for k,expected in [("cq1a",a),("cq1b",b)]:
        assert next(r[1] for r in results[k] if r[0]==i)==expected

def test_declared_ingredients_not_additional_events(results):
    g=graph().parse(OUT/"base.ttl")
    assert sorted(results["declared"])==sorted([["R46","鸡蛋"],["R46","牛奶"]])
    assert set(g.objects(R.R46,X.declarationEvidence))=={L("R46:5:鸡蛋"),L("R46:5:牛奶")}
    assert len(list(g.objects(R.R46,R.hasIngredientUsage)))==2
    assert (R.R46,T,R.NonVeganRecipe) not in g
    assert "R46" in read(OUT/"checks.json")["full"]["classes"]["NonVeganRecipe"]
    assert not any(g.objects(R.R51,X.declaresIngredient))
    for k in ["cq1a","cq1b"]:
        assert next(r[1] for r in results[k] if r[0]=="R46")=="N"
        assert next(r[1] for r in results[k] if r[0]=="R51")=="U"

def test_time_estimate_not_substituted():
    g=graph().parse(OUT/"full.ttl")
    for x,n in [(R.R37,10),(R.R49,10),(R.R35,15)]:
        assert g.value(x,R.estimatedTimeMinutes).toPython()==n
        assert g.value(x,R.totalTimeMinutes) is None
    assert g.value(R.R33,R.estimatedTimeMinutes) is None
    assert g.value(R.R41,R.totalTimeMinutes).toPython()==30
    assert g.value(R.R26,R.ingredientListComplete)==L(False)
    assert g.value(R.R35,R.ingredientListComplete)==L(True)

def test_no_duplicate_batch_or_brine():
    raw=read(OUT/"corrections.json")
    assert not any(e[2]=="葱油酱汁" for e in raw["R29"]["after"]["events"])
    assert [e[0] for e in raw["R35"]["after"]["events"] if e[2]=="水"]==[20]
    assert read(OUT/"contributions.json")["R35"]["subtotal"] is None
    assert [27] not in raw["R51"]["after"]["steps"]
    assert [28] in raw["R51"]["after"]["steps"]

def test_dishes_by_population(results):
    pairs=results["dishes"]
    new=[r for r in pairs if r[1]>"R24" and r[2]>"R24"]
    assert (len(pairs),len(new))==(5,4)
    assert {r[0] for r in new}=={"鸡蛋羹","蛋挞"}
    assert [r for r in pairs if r not in new]==[["蒸米饭","R20","R21"]]

def test_scoring_negative_controls(tmp_path):
    from phase_a import index,verify
    ex={"R25":{"events":[[26,1,"大白菜","","g"],[27,1,"芝麻酱","30",""]]}}
    assert len(index(ex,ex,"joint"))==2
    assert len(index(ex,ex,"unit"))==len(index(ex,ex,"quantity"))==1
    (tmp_path/"annotations.json").write_text("{}")
    with pytest.raises(AssertionError,match="annotations.json"):verify(tmp_path)

def test_no_unknown_promotions_from_knowledge(results):
    old=read(V/"before_A.json")["queries"]
    for k in ("cq1a","cq1b"):
        changes={(a[0],a[1],b[1]) for a,b in zip(old[k],results[k],strict=True) if a[1]!=b[1]}
        assert changes=={("R35","U","Y"),("R46","U","N")}
    for k in ("cq2","cq3","cq4","cq5","dishes"):
        assert old[k]==results[k]

# Post-review regressions run against published CQ responses and independent evidence.
def thermal(results,i,cfg='oven'):
    row,=[r for r in results['cq3b'] if r[:2]==[i,cfg]]
    return row[2:]

@pytest.mark.parametrize('job',['热水','开水'])
def test_water_input(results,job):
    assert fit(configs['oven'],job)[0]=='U'
    assert fit(dict(configs['pot'],readyInputs=[job]),job)[0]=='Y'
    assert fit(configs['oven'],'煮')[0]=='N'
    for i in ['R30','R32','R51']:
        state,why=thermal(results,i)
        assert state=='U' and '水温' in why
    assert thermal(results,'R51','pot')[0]=='N'  # no microwave
    assert thermal(results,'R32','pot')[0]=='N'  # no steamer

def test_bake_options(results):
    state,why=thermal(results,'R46')
    assert state=='U' and 'L13' in why and '热风烤190' in why
    assert fit(configs['oven'],'上下火190')[0]=='N'
    assert thermal(results,'R46','pot')[0]=='N'
    old={(i,k):s for i,k,s,_ in read(V/'before_A.json')['queries']['cq3b']}
    changed={(i,k,old[i,k],s) for i,k,s,_ in results['cq3b'] if old[i,k]!=s}
    assert len(changed)==24
    assert {x for x in changed if x[-1]=='U'}=={(i,'oven','N','U') for i in ['R30','R32','R46','R51']}

def test_evidence_register():
    from phase_b import check_register,recount
    info=check_register()
    assert len(info['issues'])==15 and info['auditRows']==59
    data=read(OUT/'contributions.json')
    assert recount(data)==93
    data['R48']['subtotal']['kcal'][0]='0'
    with pytest.raises(AssertionError):recount(data)

def test_milk(results):
    ref,=[x for x in read(OUT/'compounds.json') if x['term']=='加糖炼乳']
    assert ref['added']==['乳原料'] and ref['source']==['K11'] and not ref['complete']
    extra=graph().parse(OUT/'knowledge.ttl')
    milk,=extra.subjects(T,R.EggOrDairyIngredient)
    assert any(extra.subjects(R.hasComponent,milk))
    assert not any(graph().parse(OUT/'base.ttl').subjects(R.hasComponent,milk))
    for k in ['cq1a','cq1b']:
        assert next(r[1] for r in results[k] if r[0]=='R52')=='N'

def test_standard_dates():
    from phase_b import rows
    dates={r['standard'].split(' ')[1]:r['effective'] for r in rows('standards.tsv')}
    assert dates['21999-2008']=='2009-03-01' and dates['956-2006']=='2006-04-01'
    assert dates['843-2025']=='2026-05-01' and dates['2745-2025']=='2025-11-01'
    assert dates['13102-2022']=='2022-12-30'
    assert '料酒' not in common and '料酒' in conditional

def test_time_language():
    d=read(OUT/'corrections.json')
    assert [d[i]['minutes'][1] for i in ['R25','R26','R27']]==[10,10,15]
    for i in ['R37','R49']:
        assert d[i]['minutes'][1] is None and d[i]['estimate']==10

def test_no_heat(results):
    na=[(i,cfg) for i,cfg,s,_ in results['cq3b'] if s=='N/A_NO_HEAT']
    assert set(na)=={(i,cfg) for i in ['R25','R33','R37','R38','R50'] for cfg in configs}
    assert '冰箱' in thermal(results,'R33')[1] and '榨汁机' in thermal(results,'R37')[1]
    assert thermal(results,'R03')[0]!='N/A_NO_HEAT'

def test_single_portion():
    items=[x for r in read(OUT/'contributions.json').values() for x in r['contributions']]
    assert {r['ingredient']:r['portionSpecs'][0]['gram_weight'] for r in items if 'singlePortionProxy' in r}=={'蛋黄':'17','奇异果':'69','蒜':'3'}
    assert any(r['ingredient']=='鸡蛋' and len(r.get('portionSpecs',[]))==2 for r in items)

def test_thermal_consistency(results):
    status,why=thermal(results,'R20','pot')
    assert status=='U' and '排汽孔' in why
    assert all(x in thermal(results,'R35','pot')[1] for x in ('28煮','28焖'))
    assert not read(OUT/'ai_recipes.json')['R42']['listComplete']
    assert '蚝油' in lines['R42'][39] and '蚝油' not in lines['R42'][48]
    assert not any(x[2]=='蚝油' for x in read(OUT/'corrections.json')['R42']['after']['events'])

def test_water_totals():
    data=read(OUT/'contributions.json')
    assert {i for i,r in data.items() if r['water_salt_only_partial']}=={'R01','R12','R18','R24','R34','R41'}
    assert data['R35']['status']=='none' and not data['R35']['water_salt_only_partial']

def test_cream():
    rows=read(OUT/'contributions.json')['R52']['contributions']
    cream,=[r for r in rows if 'sourceAnomaly' in r]
    assert cream['usage']=='R52_U30' and list(map(D,cream['massG']))==[6,6]
    assert rows[-1]['fdc']=='171275' and list(map(D,rows[-1]['massG']))==[400,400]

def test_preparation():
    items={x['usage']:x for r in read(OUT/'contributions.json').values() for x in r['contributions']}
    assert all('processWater' in items[i] for i in ['R03_U21','R34_U28','R41_U21','R30_U47'])
    assert 'processWater' not in items['R30_U42']
    assert all('ediblePortion' in items[i] for i in ['R03_U20','R04_U23','R52_U23'])

def test_allergen_scope():
    assert set(common['酱油'][1].split())=={'大豆系','小麦系'}
    extra=graph().parse(OUT/'knowledge.ttl')
    assert not any(extra.triples((None,R.hasAllergen,None)))
