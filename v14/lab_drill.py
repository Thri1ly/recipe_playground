"""Run with a seeded, dedicated notebook.ps1 -Demo. Never use the default store."""
import argparse
import json
from pathlib import Path
import httpx
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / ".tools/lab-evidence"
WEEK = "/api/weeks/2027-01-04"


def shot(p, name):
    assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
    p.screenshot(path=OUT/(name+".png"), animations="disabled")


def page(browser, mobile=False):
    p = browser.new_page(viewport={"width":390,"height":844} if mobile else {"width":1440,"height":980},
                         has_touch=mobile, is_mobile=mobile)
    p.on("pageerror",lambda e: print("PAGE ERROR",e,flush=True))
    p.goto(base+"/#lab")
    expect(p.locator(".pairCard")).to_have_count(2, timeout=15000)
    return p


def before(browser):
    rows = client.get("/api/recipes").json()["rows"]
    assert len(rows)==55
    key, = [r["key"] for r in rows if r["private"]]
    original = client.get("/api/recipes/"+key).json()
    assert original["source"]["url"].endswith("recipe-150393.html")
    (OUT/"original.json").write_text(json.dumps(original),"utf8")
    q = dict(base=key, goal="增甜")
    opt = client.post("/api/lab/options",json=q).json()
    assert [x["name"] for x in opt["options"]]==["胡萝卜","白萝卜"]
    data = dict(**q,context=opt["context"],title="胡萝卜清炖牛肉汤",amount="70g",before=2,pair="P01")
    assert client.post("/api/lab/draft",json=data).is_success
    for bad in ({"pair":"P06"},{"before":100},{"amount":"70g 花生"},{"steps":["加花生"]}):
        assert client.post("/api/lab/draft",json={**data,**bad}).status_code==422
    for x in ({"minutes":90},{"tools_ready":True},{"base":"R04"}):
        assert not client.post("/api/lab/options",json={**q,**x}).json()["options"]
    p=page(browser)
    p.locator("#goal").select_option("去腥")
    expect(p.locator('[data-pair="P07"]')).to_be_visible()
    shot(p,"wings")
    p.locator("#goal").select_option("增甜")
    p.locator("#base").select_option(key)
    expect(p.locator('[data-pair="P01"]')).to_be_visible()
    p.locator("#base").blur()
    shot(p,"beef")
    p.locator("#kitchen").click()
    p.locator("#kavoid").fill("胡萝卜")
    p.locator("#saveKitchen").click()
    expect(p.locator("#labResults")).to_contain_text("已排除 · 胡萝卜")
    assert not p.locator("[data-pair]").count()
    assert client.post("/api/lab/draft",json=data).status_code==422
    p.locator("#labResults details").first.locator("summary").click()
    expect(p.locator("#toast")).to_be_hidden(timeout=7000)
    shot(p,"blocked")
    p.locator("#kitchen").click()
    p.locator("#kavoid").fill("")
    p.locator("#saveKitchen").click()
    p.locator('[data-pair="P01"]').click()
    p.locator("#trialTitle").fill(data["title"])
    p.locator("#trialAmount").fill(data["amount"])
    p.locator("#trialAmount").blur()
    expect(p.locator("#trialText")).to_contain_text("用户编辑 · 胡萝卜 70g")
    shot(p,"edit")
    print("API draft / source / unsupported / restrictions / browser edit OK", flush=True)
    with p.expect_response(lambda r:r.url.endswith("/lab/preview"),timeout=500000) as wait:
        p.locator("#trialCheck").click()
    preview=wait.value.json()
    assert wait.value.ok, preview
    print("preview",preview["checks"],flush=True)
    expect(p.locator("#trialSave")).to_be_visible()
    p.locator("#trialSave").scroll_into_view_if_needed()
    shot(p,"preview")
    assert client.post("/api/kitchen",json={"allergens":["胡萝卜"]}).is_success
    bad={**data,"token":preview["token"],"confirmed":True,"accept_new":True}
    assert client.post("/api/lab/confirm",json=bad).status_code==422
    assert len(client.get("/api/recipes").json()["rows"])==55
    assert client.post("/api/kitchen",json={}).is_success
    assert client.post("/api/lab/confirm",json={**bad,"amount":"8g"}).status_code==422
    if p.locator("#trialAccept").count():
        p.locator("#trialAccept").check()
    with p.expect_response(lambda r:r.url.endswith("/lab/confirm"),timeout=500000) as wait:
        p.locator("#trialSave").click()
    result=wait.value.json()
    assert wait.value.ok, result
    print("confirm",result,flush=True)
    expect(p.locator("#caption")).to_have_text(data["title"])
    derived=client.get("/api/recipes/"+result["saved"]).json()
    assert derived["lineage"]["base"]==key and derived["nutrition"] is None and derived["minutes"] is None
    assert client.post("/api/lab/confirm",json=bad).status_code==422
    (OUT/"derived.json").write_text(json.dumps(derived),"utf8")
    shot(p,"saved")
    print("Profile change after preview / changed amount / replay all refused OK",flush=True)


def after(browser):
    old=json.loads((OUT/"original.json").read_text("utf8"))
    new=json.loads((OUT/"derived.json").read_text("utf8"))
    base_record=client.get("/api/recipes/"+old["key"]).json()
    assert base_record.pop("revision")!=old.pop("revision") and base_record==old
    assert client.get("/api/recipes/"+new["key"]).json()==new
    p=page(browser,True)
    p.locator("#base").select_option(old["key"])
    expect(p.locator('[data-pair="P01"]')).to_be_visible()
    shot(p,"phone")
    p.locator(".pairGrid").evaluate("el=>el.scrollIntoView()")
    shot(p,"phone-options")
    p.locator('[data-pair="P01"]').click()
    expect(p.locator("#trialText")).to_contain_text("实验建议")
    shot(p,"phone-edit")
    p.locator("#close").click()
    p.locator("#bookLink").click()
    p.locator("#search").fill(new["title"])
    expect(p.locator(".card")).to_have_count(1)
    p.locator(".card").first.click()
    expect(p.locator("#content")).to_contain_text("改良自")
    p.locator("#close").click()
    p.locator("#weekLink").click()
    p.locator(".meal").first.wait_for()
    p.locator("#monday").fill("2027-01-04")
    expect(p.locator("#weekCount")).to_contain_text("2027-01-04")
    p.locator('[data-do="pick"]').first.click()
    p.locator("#filterChoice").fill(new["title"])
    p.locator('[data-pick="'+new["key"]+'"]').click()
    expect(p.locator("#showList")).to_contain_text("合计 0 / 待核 8")
    p.locator("#showList").click()
    expect(p.locator("#list")).to_contain_text("15/54")
    ref=p.locator(".groceries details").filter(has_text="胡萝卜 · 份数")
    ref.locator("summary").click()
    expect(ref).to_contain_text("改良稿")
    expect(ref).to_contain_text("70 g")
    ref.evaluate("el=>el.scrollIntoView({block:'center'})")
    shot(p,"phone-shopping")
    w=client.get(WEEK).json()
    assert w["slots"][0]["valid"] and not w["items"] and len(w["pending"])==8
    print("Restart / unchanged parent / mobile search + plan + 8 pending / carrot 70g trace OK",flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("phase",choices=["before","after"])
    parser.add_argument("--port",type=int,required=True)
    args=parser.parse_args()
    if not 8800<=args.port<=65535:
        raise ValueError("Use a dedicated test port")
    marker=ROOT/f".tools/demo-{args.port}/server-{args.port}.json"
    mark=json.loads(marker.read_text("utf-8-sig"))
    OUT.mkdir(exist_ok=True)
    base=f"http://127.0.0.1:{args.port}"
    with httpx.Client(base_url=base,trust_env=False,timeout=500) as client,sync_playwright() as pw:
        session=client.get("/api/session").json()
        if session["pid"]!=mark["pid"] or session["port"]!=args.port:
            raise ValueError("Unmanaged instance")
        client.headers["X-Notebook"]=session["token"]
        browser=pw.chromium.launch(channel="chrome",headless=True)
        print("Chrome",browser.version,args.phase,flush=True)
        (before if args.phase=="before" else after)(browser)
        browser.close()
