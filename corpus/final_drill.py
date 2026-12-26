"""Chrome drill limited to the local 18751/18752 disposable notebook."""
from pathlib import Path
import json
import os
import sys
import time
import httpx
from playwright.sync_api import sync_playwright,expect
from v13.catalog import ROOT

PORT=int(os.environ.get("P2_DRILL_PORT","18751"))
if PORT not in (18751,18752):
    raise ValueError("Only disposable P2 notebooks are allowed")
BASE=f"http://127.0.0.1:{PORT}"
OUT=ROOT/f".tools/final-{PORT}"
OUT.mkdir(parents=True,exist_ok=True)
WEEK="2027-01-04"
PATH="/api/weeks/"+WEEK
problems=[]


def shot(p,name):
    p.wait_for_load_state("networkidle")
    size=p.evaluate("""() => [innerWidth,document.documentElement.scrollWidth,document.documentElement.scrollHeight,
        ...[...document.querySelectorAll('dialog[open],#choices,.groceries,#labQuery,.pairCard,.meal')].filter(el=>el.clientWidth>0&&el.scrollWidth>el.clientWidth+1).map(el=>el.id||el.className)]""")
    print(name,size)
    assert size[0]==size[1] and len(size)==3
    p.screenshot(path=OUT/(name+".png"),animations="disabled")


def page(browser,route,mobile=False):
    p=browser.new_page(viewport={"width":390,"height":844} if mobile else {"width":1440,"height":970},
                        is_mobile=mobile,has_touch=mobile,accept_downloads=True)
    p.set_default_timeout(30000)
    p.on("pageerror",lambda exc:problems.append(str(exc)))
    p.on("console",lambda msg:problems.append(msg.text) if msg.type=="error" else None)
    p.on("response",lambda r:problems.append([r.status,r.url]) if r.status>=400 else None)
    p.goto(BASE+"/#"+route)
    p.wait_for_load_state("networkidle")
    return p


def timed(p,trigger,url):
    start=time.perf_counter()
    with p.expect_response(lambda r:r.url.endswith("/api/"+url),timeout=260000) as wait:
        p.click(trigger)
        if url.endswith("preview"):
            expect(p.locator(trigger)).to_be_disabled()
            expect(p.locator("#elapsed")).to_contain_text("已用 1 秒")
            shot(p,("phone-" if p.viewport_size["width"]==390 else "")+url.replace("/","-")+"-wait")
    response=wait.value
    print(url,round(time.perf_counter()-start,2),response.status,response.json().get("checks"))
    assert response.ok
    return response.json()


def enter(browser,client):
    assert len(client.get("/api/recipes").json()["rows"])==168
    p=page(browser,"book")
    p.click("#add")
    p.fill("#raw",(ROOT/"v14/beef.txt").read_text(encoding="utf8"))
    p.click("#parse")
    p.wait_for_selector("#check")
    result=timed(p,"#check","preview")
    assert len(result["draft"]["steps"])==3 and "来源说明" in result["draft"]["source"]["text"]
    if p.locator("#accept").count():
        p.check("#accept")
    saved=timed(p,"#save","confirm")
    expect(p.locator("#caption")).to_have_text("清炖牛肉汤")
    print("saved",saved["saved"])
    shot(p,"entered")
    p.close()


def trial(browser,client):
    p=page(browser,"lab")
    expect(p.locator("#baseCount")).to_contain_text("可试搭配",timeout=20000)
    print("goal", p.inner_text("#baseCount"))
    assert p.locator("#base option").count()==169
    for goal in ["去腥","解腻","增甜"]:
        with p.expect_response(lambda r:r.url.endswith("/lab/availability")):
            p.select_option("#goal",goal)
        expect(p.locator("#base")).to_be_enabled()
        print(goal,p.inner_text("#baseCount"))
    p.fill("#baseTerm","无此虚构菜")
    expect(p.locator("#base")).to_be_disabled()
    p.fill("#baseTerm","清炖牛肉汤")
    expect(p.locator(".baseCard h2")).to_have_text("清炖牛肉汤")
    shot(p,"lab")
    p.get_by_role("button",name="试用胡萝卜").click()
    p.wait_for_selector("#trialCheck")
    expect(p.locator("#trialText")).to_contain_text("实验建议")
    timed(p,"#trialCheck","lab/preview")
    if p.locator("#trialAccept").count():
        p.check("#trialAccept")
    saved=timed(p,"#trialSave","lab/confirm")
    expect(p.locator("#caption")).to_have_text("胡萝卜·清炖牛肉汤")
    expect(p.locator("#sheet")).to_contain_text("逐行核对改良稿")
    assert "逐行核对原文" not in p.inner_text("#sheet")
    print("derived",saved["saved"])
    shot(p,"derived")
    p.click("#close")
    p.click("#bookLink")
    p.fill("#search","胡萝卜·清炖牛肉汤")
    expect(p.locator(".card h3").first).to_have_text("胡萝卜·清炖牛肉汤")
    assert len(client.get("/api/recipes").json()["rows"])==170
    p.close()


def lookup(client):
    return {r["title"]:r["key"] for r in client.get("/api/recipes").json()["rows"]}


def act(p,sel,path):
    with p.expect_response(lambda r:r.url.endswith(path)) as waiting:
        p.locator(sel).first.click()
    resp=waiting.value
    assert resp.ok,resp.text()
    expect(p.locator("#week")).to_have_attribute("aria-busy","false")
    return resp.json()


def go_week(p,start):
    path="/api/weeks/"+start
    p.wait_for_selector(".meal")
    if p.input_value("#monday")!=start:
        with p.expect_response(lambda r:r.url.endswith(path)):
            p.fill("#monday",start)
        expect(p.locator("#weekCount")).to_contain_text(start)
    p.locator("#monday").blur()
    return path


def export(p,w,name):
    if p.viewport_size["width"]<950:
        p.click("#showList")
    expect(p.locator(".occurrence")).to_have_count(len(w["pending"]))
    with p.expect_download() as wait:
        p.click("#export")
    data=wait.value.path().read_text(encoding="utf-8-sig")
    assert data.count("□ ")==len(w["items"])+len(w["pending"])
    for row in w["pending"]:
        src=row["source"]
        assert src["key"] in data and (src["original"] or src["raw"]) in data and "L"+str(src["line"])+" · " in data
    (OUT/(name+".txt")).write_text(data,encoding="utf8",newline="\n")
    print(name,"exact",len(w["items"]),"pending",len(w["pending"]),"groups",len(w["pending_groups"]),"dishes",sum(x['valid_dishes'] for x in w['days'].values()))
    p.locator(".pendingGroup summary").first.click()
    p.locator("#pendingTitle").scroll_into_view_if_needed()
    shot(p,name)


def meals(browser,client):
    keys=lookup(client)
    variant=keys["胡萝卜·清炖牛肉汤"]
    for mobile in [False,True]:
        label="phone" if mobile else "desktop"
        p=page(browser,"week",mobile)
        path=go_week(p,"2027-01-11" if mobile else WEEK)
        slot=p.locator(".meal").first
        slot.locator(".addDish").click()
        p.fill("#filterChoice","不匹配词")
        expect(p.locator("#choices")).to_contain_text("没有符合")
        p.fill("#filterChoice","清炖牛肉汤")
        p.select_option("#choiceKind","汤")
        p.click('[data-pick="'+variant+'"]')
        p.select_option("#choiceKind","蔬菜")
        p.fill("#filterChoice","菜心")
        p.click('[data-pick="'+keys['清炒菜心']+'"]')
        p.fill("#filterChoice","西兰花")
        p.locator("[data-pick]").first.click()
        p.locator("[data-drop]").last.click()
        expect(p.locator("#addBatch")).to_contain_text("已选 2")
        shot(p,label+"-batch")
        w=act(p,"#addBatch",path)
        assert [i["key"] for i in w["slots"][0]["dishes"]]==[variant,keys["清炒菜心"]]
        assert w["days"][w["start"]]["valid_dishes"]==2
        carrots=[x for x in w["pending"] if x["name"]=="胡萝卜"]
        print("carrot",carrots)
        assert len(carrots)==1 and carrots[0]["source"]["derived"]
        slot.locator(".addDish").click()
        p.fill("#filterChoice","清炒菜心")
        expect(p.locator('[data-pick="'+keys['清炒菜心']+'"]')).to_be_disabled()
        p.click("#cancelPick")
        w=act(p,'[data-do="lock"]',path)
        assert w["slots"][0]["locked"]
        expect(slot.locator(".addDish")).to_have_count(0)
        p.reload()
        expect(p.locator(".meal").first).to_be_visible()
        go_week(p,w["start"])
        expect(slot.locator(".dish")).to_have_count(2)
        shot(p,label+"-meal")
        export(p,w,label+"-shopping")
        p.close()
    p=page(browser,"week",False)
    path=go_week(p,"2027-01-18")
    w=act(p,"#generate",path)
    assert len(w["slots"])==14 and all(slot["valid"] for slot in w["slots"])
    export(p,w,"fourteen")
    p.close()


def persistent(browser,client):
    ids=lookup(client)
    assert len(client.get("/api/recipes").json()["rows"])==170
    for start in [WEEK,"2027-01-11"]:
        w=client.get("/api/weeks/"+start).json()
        assert len(w["slots"][0]["dishes"])==2 and w["slots"][0]["locked"]
        assert len(w["pending"])==12 and len(w["pending_groups"])==11
        print("retained",start,"locked 2 dishes 12 pending")
    d=client.get("/api/recipes/"+ids["胡萝卜·清炖牛肉汤"]).json()
    original=client.get("/api/recipes/"+ids["清炖牛肉汤"]).json()
    assert d["lineage"]["state"]=="底菜版本一致" and "胡萝卜" not in str(original["ingredients"])
    assert len(original["steps"])==3
    print("lineage",d["lineage"]["state"])
    p=page(browser,"lab",True)
    p.fill("#baseTerm","清炖牛肉汤")
    expect(p.locator(".baseCard h2")).to_have_text("清炖牛肉汤")
    shot(p,"phone-lab")
    p.get_by_role("button",name="试用胡萝卜").click()
    expect(p.locator("#trialText")).to_contain_text("实验建议")
    shot(p,"phone-draft")
    p.click("#close")
    p.click("#findLink")
    p.click("#kitchen")
    p.fill("#kallergens","花生")
    p.click("#saveKitchen")
    try:
        expect(p.locator("#criteria")).to_contain_text("投料清单未核全")
        p.locator("#criteria").scroll_into_view_if_needed()
        shot(p,"phone-limits")
        p.click("#weekLink")
        go_week(p,WEEK)
        expect(p.locator("#weekCount")).to_contain_text("计入 0 道")
        w=client.get(PATH).json()
        assert not w["pending"] and not w["items"]
        p.click("#labLink")
        expect(p.locator("#baseCount")).to_contain_text("条件受限")
        expect(p.locator("[data-pair]")).to_have_count(0)
        print("allergy excludes both locked dishes, all derived suggestions")
    finally:
        client.post("/api/kitchen",json={}).raise_for_status()
    p.close()


def recovery(browser,client):
    p=page(browser,"book",True)
    snap=client.get("/api/recipes").json()["revision"]
    p.click("#add")
    p.fill("#raw",(ROOT/"v14/beef.txt").read_text(encoding="utf8"))
    p.click("#parse")
    with p.expect_response(lambda r:r.url.endswith("/api/preview")) as pending:
        p.click("#check")
    assert pending.value.status==422
    expect(p.locator("#error")).to_contain_text("重复")
    expect(p.locator("#check")).to_be_enabled()
    shot(p,"phone-recover")
    print("intentional duplicate rejection",problems)
    assert all(x==[422,BASE+"/api/preview"] or isinstance(x,str) and "422" in x for x in problems)
    problems.clear()
    p.click("#return")
    p.fill("#raw","鲜香番茄汤\n食材：番茄 150克、鸡蛋 2个、盐 2克\n步骤：\n1. 切块。\n2. 加水煮熟。")
    p.click("#parse")
    timed(p,"#check","preview")
    expect(p.locator("#save")).to_be_visible()
    p.click("#close")
    p.click("#labLink")
    p.fill("#baseTerm","清炖牛肉汤")
    expect(p.locator(".baseCard h2")).to_have_text("清炖牛肉汤")
    p.get_by_role("button",name="试用白萝卜").click()
    timed(p,"#trialCheck","lab/preview")
    expect(p.locator("#trialSave")).to_be_visible()
    p.click("#close")
    assert client.get("/api/recipes").json()["revision"]==snap
    print("error recovered and both previews discarded without writes")
    p.close()


def run():
    phases={"enter":enter,"trial":trial,"meals":meals,"persistent":persistent,"recovery":recovery}
    if not sys.argv[1:] or not set(sys.argv[1:]) <= phases.keys():
        raise ValueError("Choose a drill phase from " + ", ".join(phases))
    mark=json.loads((ROOT/f".tools/demo-{PORT}/server-{PORT}.json").read_bytes())
    with sync_playwright() as pw,httpx.Client(base_url=BASE,trust_env=False,timeout=100) as client:
        session=client.get("/api/session").json()
        assert mark["pid"]==session["pid"] and session["port"]==PORT
        client.headers["X-Notebook"]=session["token"]
        b=pw.chromium.launch(channel="chrome",headless=True)
        print("Chrome",b.version,sys.argv[1])
        for phase in sys.argv[1:]:
            phases[phase](b,client)
        b.close()
    print("console, HTTP or page failures",problems)
    assert not problems


if __name__=="__main__":
    run()
