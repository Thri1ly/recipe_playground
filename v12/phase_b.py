"""Audit sealed B, the evidence register, and every nutrient vector offline."""
from decimal import Decimal as D
from phase_a import A, V, OUT, SEAL, B_INPUTS, read, write, sha, csv

B_SEAL = {
    'phase_b_review.json':'3fb51e3ad83bfbb9f0af771c93f4d6b779166e73b4fb84e6492d5f1a54719065',
    'phase_b_review.md':'0401f4fff0f419d15febc74399fff9618e5c4c51624425d242425e53158e46a4',
    'phase_b_meta.json':'ba7af31e5705baa39034b777a837e421d5681d3fc8cf5ef273a4627fc602808e'}
PIN = {
    'sources.tsv':'471a9069201950584b986f95e37f1ef1e1e75e8e28a39be4962111d254cd7b8c',
    'evidence_review.tsv':'d8320191faae94106bf180a0da5467f949188d612f13e0f7603e41e70dc5edf3',
    'standards.tsv':'8112aa7ae355199a3204196728eada5a535804f3758c9f31c0152e6e23caac98',
    'sr.json':B_INPUTS['sr.json'],
    'out/ai_metrics.tsv':'383c22b1aea62ff19163d01ec0f3f0df09c44aadad55a4f7d069b36851dc2231',
    'out/ai_errors.tsv':'f4a64eb56e7bc1e826e003b54c69484c3d9daf74aa0bcb72d76b86fdc21e9931'}

def rows(p):
    with (V/p).open(encoding='utf8') as f:
        return list(csv.DictReader(f,delimiter='\t'))

def check_register(directory=A):
    for name,h in (SEAL|B_SEAL).items():
        assert sha(directory/name)==h,name
    for name,h in PIN.items():
        assert sha(V/name)==h,name
    for name,h in B_INPUTS.items():
        assert sha(V/'original_8ce79fa'/name)==h,name
    b=read(directory/'phase_b_review.json')
    assert b['baseline_commit'].startswith('8ce79fa') and not b['strict_human_blind']
    g={x['id']:x for x in b['external_sources_audit']['items']}
    old=rows('original_8ce79fa/evidence_review.tsv')
    now=rows('evidence_review.tsv')
    keys=lambda a:[(x['source'],x['entry']) for x in a]
    assert keys(old)==keys(now) and len(set(keys(now)))==59
    assert all(all(r.values()) for r in now)
    assert {x['id'] for x in rows('sources.tsv')}==set(g)|{'K11'}
    assert all(x['url'].startswith('https://') for x in rows('sources.tsv')+rows('standards.tsv'))
    for x in now[:23]:
        ref=g[x['source']]
        assert x['g_method']==ref['verification_method'] and x['g_result']==ref['audit_result']
    db=read(V/'sr.json')
    expected={'FDC '+k+suffix for k,r in db['foods'].items()
              for suffix in ['']+[' portion '+pid for pid in r['portions']]}
    assert len(expected)==36 and expected=={r['entry'] for r in now[23:]}
    assert sum(x['g_method'].startswith('联网抽检') for x in now)==5
    todo=[x['id'] for group in b['prioritized_revision_list'].values() for x in group]
    assert todo==[x['id'] for x in rows('decisions.tsv')]
    return dict(baseline=b['baseline_commit'],sealed=read(directory/'phase_b_meta.json')['sealed_at'],
                checksums=SEAL|B_SEAL,pins=PIN,original=B_INPUTS,auditRows=len(now),issues=todo)

def recount(data):
    db=read(V/'sr.json')['foods']
    metrics={'kcal':'1008','proteinG':'1003','fatG':'1004','carbG':'1005'}
    covered=0
    assert len(data)==54
    for i,b in data.items():
        items=[x for x in b['contributions'] if 'missing' not in x]
        assert len(items)==b['covered'] and len(b['contributions'])==b['total']
        assert b['status']==('none' if not items else 'complete' if len(items)==b['total'] else 'partial')
        assert b['water_salt_only_partial']==(b['status']=='partial' and all(x['ingredient'] in ('水','盐') for x in items))
        if not items:
            assert b['subtotal'] is None
            continue
        covered+=len(items)
        for side in (0,1):
            sums=dict.fromkeys(metrics,D(0))
            for x in items:
                food=db[x['fdc']]
                assert food['food']==x['food']
                factor=D(1)
                if x['via'].startswith('N01 portion '):
                    pid=x['via'].split()[-1].split(',')[0 if not side else -1]
                    portion=food['portions'][pid]
                    factor=D(portion['gram_weight'])/D(portion['amount'])
                elif x['usage']=='R04_U23':factor=D(100)
                else:assert x['unit']=='g' or x['usage'] in ('R45_U33','R45_U34')
                mass=factor*D(x['quantity'][side])
                assert mass==D(x['massG'][side])
                for field,code in metrics.items():
                    amount=D(food['nutrients'][code])*mass/D(100)
                    assert amount==D(x['values'][field][side]),x['usage']
                    sums[field]+=amount
            assert sums=={k:D(v[side]) for k,v in b['subtotal'].items()},i
    return covered

def run():
    audit=check_register()
    audit['recomputed']=recount(read(OUT/'contributions.json'))
    before=read(V/'before_A.json')['queries']['cq3b']
    after=read(OUT/'extended.json')['cq3b']
    def keyed(data):return {(i,c):(state,why) for i,c,state,why in data}
    l,r=keyed(before),keyed(after)
    assert len(l)==len(r)==216 and l.keys()==r.keys()
    audit['thermalChanges']=[dict(id=i,config=c,old=l[i,c],new=r[i,c]) for i,c in sorted(l) if l[i,c]!=r[i,c]]
    write(OUT/'audit_b.json',audit)
if __name__=='__main__':run()
