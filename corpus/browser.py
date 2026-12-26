"""Read only on 8745. Write drills require a separate owned disposable instance."""
import sys
import json
import httpx
from playwright.sync_api import sync_playwright, expect
from v14.browser_drill import choose, load, PATH, START
from . import HERE

PORT={'show':8745, 'before':18747, 'after':18747}
BASE=''
OUT=HERE/'evidence'


def shot(p,name):
    p.wait_for_load_state("networkidle")
    assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
    p.screenshot(path=OUT/(name+'.png'),animations="disabled")


def run(browser,api,phase):
    data=api.get('/api/recipes').json()['rows']
    ids={r['title']:r['key'] for r in data}
    assert sum(r['supplement'] for r in data)==114
    beef=ids['番茄牛肉蛋花汤']
    green=ids['清炒菜心']
    print('Chrome',browser.version,phase,len(data),flush=True)
    if phase=='after':
        w=api.get(PATH).json()
        assert w['saved'] and len(w['slots'][0]['dishes'])==2 and len(data)==169
        derived=api.get('/api/recipes/'+ids['胡萝卜·番茄牛肉蛋花汤']).json()
        assert derived['lineage']['state']=='底菜版本一致'
        assert '胡萝卜' not in str(api.get('/api/recipes/'+beef).json()['ingredients'])
        print('persistent variant and multi-dish slot after restart')
        for choices in ({'allergens':['花生']},{'avoid':['未知香料']}):
            api.post('/api/kitchen',json=choices).raise_for_status()
            blocked=api.get(PATH).json()
            assert not blocked['items'] and not blocked['pending']
            print(choices,blocked['slots'][0]['errors'])
            assert not api.post('/api/recommend',json={'text':'鱼汤'}).json()['results']
        return
    assert len(data)==168 and not api.get(PATH).json()['saved']
    for mobile in (False, True):
        size=(390,844) if mobile else (1440,980)
        p=browser.new_page(viewport=dict(zip(('width','height'),size)),is_mobile=mobile,has_touch=mobile)
        p.set_default_timeout(20000)
        p.on('pageerror',lambda e:print('PAGE ERROR',e,flush=True))
        p.goto(BASE)
        expect(p.locator('#count')).to_contain_text('168')
        p.get_by_role('button',name='新增食谱').click()
        expect(p.locator('#count')).to_contain_text('114')
        p.locator('#search').fill('牛肉汤')
        expect(p.locator('#grid')).to_contain_text('番茄牛肉蛋花汤')
        print('牛肉汤',p.locator('#grid h3').all_text_contents(),flush=True)
        p.locator('#search').fill('鱼汤')
        expect(p.locator('#grid .card')).to_have_count(4)
        p.locator('#grid .card').filter(has_text='鲫鱼豆腐汤').click()
        expect(p.locator('#sheet')).to_contain_text('香菇')
        shot(p,'phone-detail' if mobile else 'detail')
        p.locator('#close').click()
        p.locator('#findLink').click()
        p.locator('#wish').fill('想吃鱼且要喝汤')
        p.locator('#wish').press('Enter')
        expect(p.locator('#criteria')).to_contain_text('4 道符合')
        p.locator('#criteria').evaluate("e=>e.scrollIntoView()")
        shot(p,'phone' if mobile else 'desktop')
        print(size,p.locator('#grid h3').all_text_contents(),flush=True)
        p.close()
    if phase=='show':
        print('verified 168 total, 114 new, 4 fish soups in both viewports')
        return
    p=load(browser,BASE)
    choose(p,0,green)
    w=choose(p,0,beef)
    print('week',w['coverage'],[(i['name'],i['amount'],i['unit']) for i in w['items']],len(w['pending']),flush=True)
    assert any(i['name']=='菜心' and i['amount']=='225' for i in w['items'])
    assert any(i['name']=='牛肉' and i['amount']=='300' for i in w['items'])
    assert all(w['options'][k]['weekday']==[] for k in (green,beef))
    shot(p,'week')
    p.locator('#labLink').click()
    p.locator('#base').select_option(beef)
    p.get_by_role('button',name='试用胡萝卜').click()
    expect(p.locator('#trialText')).to_contain_text('实验建议')
    shot(p,'lab')
    with p.expect_response(lambda r:r.url.endswith('/lab/preview'),timeout=600000) as wait:
        p.locator('#trialCheck').click()
    response=wait.value
    assert response.ok,response.text()[:400]
    print('trial',response.json()['checks'],flush=True)
    if p.locator('#trialAccept').count():
        p.locator('#trialAccept').check()
    with p.expect_response(lambda r:r.url.endswith('/lab/confirm'),timeout=600000) as wait:
        p.locator('#trialSave').click()
    assert wait.value.ok,wait.value.text()[:400]
    expect(p.locator('#caption')).to_have_text('胡萝卜·番茄牛肉蛋花汤')
    shot(p,'derived')
    print('saved',wait.value.json()['saved'])


if __name__=='__main__':
    mode=sys.argv[1]
    port=PORT[mode]
    BASE=f'http://127.0.0.1:{port}'
    with httpx.Client(base_url=BASE,trust_env=False,timeout=90) as client,sync_playwright() as pw:
        marker=json.loads((HERE.parent/f'.tools/demo-{port}/server-{port}.json').read_bytes())
        session=client.get('/api/session').json()
        assert marker['pid']==session['pid']
        client.headers['X-Notebook']=session['token']
        run(pw.chromium.launch(channel='chrome',headless=True),client,mode)
