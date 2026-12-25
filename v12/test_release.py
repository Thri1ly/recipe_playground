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
