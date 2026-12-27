"""Real Chrome, independent throw-away notebook, two ephemeral loopback servers."""
from datetime import date
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from playwright.sync_api import expect, sync_playwright
from rdflib import Graph

from v13.build import Builder
from v13.catalog import Catalog
from v13.contract import offline
from v13.store import Entry, UserKB, Kitchen
from v14.planner import Change, weekly
from v13.library import Library
from v14.verify_dashboard import serve, shot, new_page, go, act
from .demo import SAMPLE, START, URL, seed

MEAL = f'[data-slot="{SAMPLE}"]'


def picture(p, out, name, anchor=None):
    if anchor:
        anchor.evaluate("e=>e.scrollIntoView({block:'start'})")
    shot(p, out, name)
    assert not p.locator('#prepPanel, #prepScroll, .prepBar, .prepCard').evaluate_all(
        "els=>els.filter(e=>e.scrollWidth>e.clientWidth+1).map(e=>e.className)")


def post(p, target, touch=False):
    with p.expect_response(lambda r:r.url.endswith('/api/prep') and r.request.method=='POST') as response:
        target.tap() if touch else target.click()
    result=response.value
    assert result.ok, result.text()
    expect(p.locator('#prepPanel')).not_to_have_attribute("inert", "")
    return result.json()


def phase(p, n):
    p.click(f'.prepTabs [data-phase="{n}"]')


def open_dinner(p):
    go(p, START)
    p.click(MEAL+" .mealPrep")
    expect(p.locator("#prepConfig")).to_be_visible()


def desktop(browser, base, errors, out):
    p=new_page(browser,base,errors)
    p.goto(base+URL)
    expect(p.locator('#prepConfig')).to_be_visible()
    expect(p.locator('#prepPanel')).to_contain_text('待核 2 道')
    p.click('#prepConfig summary')
    p.fill('[name=arrival]', '18:50')
    p.fill('[name=serve]', '19:30')
    p.fill('[name=active_minutes]', '1')
    v=post(p,p.locator('#prepForm button'))
    assert v["time"]["active_conflict"] and v["time"]["conflict"]
    expect(p.locator("#prepScroll")).to_contain_text('45 分钟')
    expect(p.locator("#prepScroll")).to_contain_text('动手时间不足')
    picture(p,out,"desktop")
    p.click("#prepConfig summary")
    p.fill('[name=active_minutes]', '20')
    p.select_option('[name=burners]', '1')
    one=post(p,p.locator('#prepForm button'))
    assert len(one['opportunities']) < len(v['opportunities'])
    phase(p,2)
    expect(p.locator('#prepScroll')).to_contain_text('本次1灶')
    expect(p.locator('#prepScroll')).to_contain_text('制作蘸料')
    phase(p,4)
    expect(p.locator('#prepScroll')).to_contain_text('时长未知')
    assert p.locator('#prepScroll .prepCard').count()==len(v["order"])
    phase(p,0)
    p.click('#prepConfig summary')
    p.select_option('[name=burners]', '2')
    two=post(p,p.locator('#prepForm button'))
    assert two["time"]["hands_lower_seconds"]==120
    phase(p,2)
    picture(p,out,"parallel")
    phase(p,0)
    p.click('[data-origin=R42]')
    p.click('#returnPrep')
    p.click('#prepTips summary')
    expect(p.locator('#prepTips a').first).to_be_visible()
    p.keyboard.press('Escape')
    other=p.locator('[data-slot="2026-12-28/晚餐"] .mealPrep')
    other.click()
    expect(p.locator('#prepScroll')).to_contain_text('山药南瓜炖鸡汤')
    frozen=post(p,p.get_by_role('button',name="冷冻",exact=True))
    assert frozen["time"]["window_minutes"] is None and frozen["time"]["unknown"]
    expect(p.locator('#prepScroll')).to_contain_text('提前按包装冷藏解冻')
    post(p,p.get_by_text("撤回回答"))
    p.keyboard.press("Escape")
    expect(other).to_be_focused()
    print("12 月 28 日晚餐未设时间，鸡肉冷冻提示及撤回，焦点回到入口")
    p.wait_for_load_state("networkidle")
    p.close()
    print("双灶 / 单灶机会",len(v['opportunities']),len(one['opportunities']),"总窗与动手分开预警，回原菜、技巧和总序通过")


def phone(browser,base,db,errors,out):
    context=browser.new_context(viewport={"width":390,"height":844},is_mobile=True,has_touch=True)
    p=context.new_page()
    context.on("response",lambda r:errors.append((r.status,r.url)) if r.status>=400 else None)
    context.on("console",lambda m:errors.append(m.text) if m.type=="error" else None)
    # Pin the feed only, so the Sunday -> Monday exercise works on any day.
    context.route("**/api/prep/attention",lambda route:route.continue_(url=route.request.url+"?today=2026-12-27"))
    p.on("pageerror",lambda e:errors.append(str(e)))
    p.goto(base+"/#week")
    expect(p.locator('#attention')).to_contain_text('明天',timeout=20000)
    p.locator('#attention button').filter(has_text="明天").first.tap()
    expect(p.locator('#caption')).to_contain_text('2026-12-28')
    p.tap('#close')
    go(p,START)
    p.locator(MEAL).evaluate("e=>e.scrollIntoView({block:'center'})")
    picture(p,out,"week")
    p.tap(MEAL+' .mealPrep')
    expect(p.locator('#prepConfig')).to_be_visible()
    picture(p,out,"phone")
    p.tap('#stockJump')
    expect(p.locator('#pantryCard')).to_be_in_viewport()
    phase(p,0)
    phase(p,1)
    expect(p.locator('#prepScroll')).to_contain_text('仅有合并机会')
    expect(p.locator('#prepScroll')).to_contain_text('大葱 · 段')
    expect(p.locator('#prepScroll')).to_contain_text('葱 · 葱花')
    assert not p.locator('.inactive input').count()
    garlic=p.locator('.prepCard').filter(has_text='蒜 · 碎')
    picture(p,out,"opportunity",garlic)
    before=p.locator('#prepScroll').evaluate("e=>e.scrollTop")
    p.tap('#prepShop')
    expect(p.locator('#mealShopping')).to_contain_text('白灼虾')
    p.tap('#toPrep')
    expect(garlic).to_be_visible()
    assert abs(p.locator('#prepScroll').evaluate("e=>e.scrollTop")-before)<=1
    phase(p,0)
    q=p.locator('.prepCard').filter(has_text='熟透待核')
    picture(p,out,'safety',q)
    p.once("dialog",lambda d:d.dismiss())
    q.locator('button').tap()
    expect(q).to_be_visible()
    p.once("dialog",lambda d:d.accept())
    v=post(p,q.locator('button'),True)
    assert v["time"]["conflict"] and any(g['merged'] for g in v["preparation"])
    phase(p,1)
    expect(garlic).to_contain_text('可合并 · 分菜装好')
    picture(p,out,'merged',garlic)
    post(p,garlic.locator('label'),True)
    expect(garlic.locator('input')).to_be_checked()
    phase(p,0)
    post(p,p.get_by_text("撤回回答"),True)
    phase(p,1)
    expect(garlic).to_contain_text('暂不可合并')
    expect(garlic.locator('input')).to_be_checked()
    post(p,garlic.locator('label'),True)
    expect(garlic.locator('input')).not_to_be_checked()
    ginger=p.locator('.prepCard').filter(has_text='姜 · 片')
    peer=p.context.new_page()
    peer.on("pageerror",lambda e:errors.append(str(e)))
    peer.goto(base+URL)
    expect(peer.locator('#prepConfig')).to_be_visible(timeout=20000)
    phase(peer,1)
    post(p,ginger.locator('label'),True)
    expect(ginger.locator('input')).to_be_checked()
    expect(peer.locator('#prepStatus')).to_contain_text("其他页面已更新",timeout=15000)
    phase(peer,1)
    expect(peer.locator('.prepTick input:checked')).to_have_count(1)
    peer.wait_for_load_state('networkidle')
    peer.close()
    print("同源第二标签页已自动复核进度")
    p.tap('#prepEdit')
    act(p,MEAL+' [data-key=C949bd05cd61f] [data-do=swap]')
    open_dinner(p)
    phase(p,1)
    expect(ginger.locator('input').first).to_be_checked()
    p.tap('#prepShop')
    p.locator('.purchaseRow label').filter(has_text='姜').first.tap()
    act(p,'#addStock')
    expect(ginger.locator('input').first).to_be_checked()
    phase(p,0)
    expect(p.locator('#prepScroll')).to_contain_text('已有待核余量')
    assert db.kitchen().ingredients
    p.wait_for_load_state('networkidle')
    context.close()
    print("跨周、撤回、风险分组、分装、换菜和采购返回通过，厨房",db.kitchen().ingredients)


def restart(browser,base,db,errors):
    p=new_page(browser,base,errors)
    open_dinner(p)
    phase(p,1)
    expect(p.locator('.prepTick input:checked')).to_have_count(1)
    # A change outside this browser context cannot send a BroadcastChannel event.
    db.save_kitchen(Kitchen(allergens=["虾"]))
    with p.expect_response(lambda r:r.url.endswith('/api/prep') and r.request.method=='POST') as reply:
        p.locator('.prepTick input:checked').click()
    assert reply.value.status==422
    expect(p.locator('#prepStatus')).to_contain_text('未保存')
    expect(p.locator('#prepScroll')).to_contain_text('未计入 · 白灼虾')
    phase(p,1)
    assert not p.locator('.prepTick input:checked').count()
    p.wait_for_load_state('networkidle')
    p.close()
    print("重启保留一项，过敏变更拦截旧标签页 422，失效菜不再显示可执行任务")


def private_case(path):
    db=UserKB(path)
    db.save_kitchen(Kitchen())
    key="U"+"7"*20
    draft=offline("家常新拌菜\n食材：木耳 100克、蒜 2瓣\n步骤：\n1. 蒜切碎。\n2. 木耳洗净直接凉拌。")
    cat=Catalog()
    b=Builder(cat,key,Graph())
    b.build(draft)
    db._append(Entry(key,key,key,draft.model_dump_json(),b.graph.serialize(format="nt")),db.snapshot().revision)
    lib=Library(cat,db.snapshot())
    def save(**args):
        return weekly(db,lambda s:lib,"2027-01-04",Change(revision=weekly(db,lambda s:lib,"2027-01-04")['revision'],**args))
    save(action='apply',settings=dict(modes={"午餐":"single"}))
    save(action='pick',key=key,slot="2027-01-04/午餐")


def main(out):
    out.mkdir(parents=True,exist_ok=False)
    errors=[]
    with TemporaryDirectory(prefix="prep-ui-") as temp, sync_playwright() as pw:
        directory=Path(temp)
        seed(directory,date(2026,12,27))
        db=UserKB(directory)
        browser=pw.chromium.launch(channel='chrome',headless=True)
        print("Chrome",browser.version,flush=True)
        with serve(directory) as base:
            desktop(browser,base,errors,out)
            phone(browser,base,db,errors,out)
        assert not errors,errors
        with serve(directory) as base:
            stale=[]
            restart(browser,base,db,stale)
            assert [e[0] for e in stale if isinstance(e,tuple)]==[422],stale
            assert not [e for e in stale if isinstance(e,str) and '422' not in e],stale
            private_case(directory)
            p=new_page(browser,base,errors,True)
            go(p,'2027-01-04')
            expect(p.locator('.mealPrep').nth(1)).to_be_disabled()
            p.locator('.mealPrep').first.tap()
            v=post(p,p.get_by_role('button',name="已泡发",exact=True),True)
            assert v["blocked"] and not any(s["task"] for s in v["order"])
            expect(p.locator('#prepPanel')).to_contain_text("安全阻断")
            expect(p.locator('#prepBlock')).to_be_in_viewport()
            expect(p.locator('#prepBlock')).to_be_focused()
            picture(p,out,'blocked')
            phase(p,1)
            expect(p.locator('#prepPanel input')).to_have_count(0)
            p.close()
        browser.close()
    assert not errors,errors
    print('个人单菜直接拌食被阻断，空餐入口禁用。无非预期控制台和 HTTP 错误。')


if __name__=="__main__":
    main(Path(sys.argv[1]))
