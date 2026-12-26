"""Read-only checks against the disposable revision demo."""
from playwright.sync_api import sync_playwright, expect
import httpx
from . import HERE

url="http://127.0.0.1:8746"
with sync_playwright() as pw, httpx.Client(base_url=url,trust_env=False,timeout=60) as client:
    client.headers["X-Notebook"]=client.get("/api/session").json()["token"]
    rows=client.get("/api/recipes").json()["rows"]
    assert len(rows)==168
    browser=pw.chromium.launch(channel="chrome",headless=True)
    p=browser.new_page(viewport={"width":1350,"height":950})
    p.set_default_timeout(30000)
    p.goto(url)
    p.locator('#findLink').click()
    for q in ["花生过敏","对花生和牛奶过敏","想吃鱼但花生过敏","对麻油过敏","鱼汤","肉","禽肉","鱼"]:
        p.locator("#wish").fill(q)
        with p.expect_response(lambda r:r.url.endswith("/api/recommend") and r.request.post_data_json["text"]==q) as wait:
            p.locator("#wish").press("Enter")
        d=wait.value.json()
        expect(p.locator("#criteria")).to_contain_text(str(len(d["results"]))+" 道符合")
        print(q,d['intent'],len(d['results']))
        if "花生" in q:
            expect(p.locator("#criteria")).to_contain_text("过敏排除 花生")
            assert "花生" not in d["intent"]["require"]
            assert all(i['personal_override']['status']=='通过' for i in d['results'])
        if "麻油" in q:
            expect(p.locator("#criteria")).to_contain_text("请确认过敏原")
            assert not d['results']
        if q=="对花生和牛奶过敏":
            p.screenshot(path=HERE/"revision"/"allergy.png")
        if q=="鱼汤":assert len(d["results"])==4
    p.locator("#bookLink").click()
    for term,n in [("鱼",11),("禽肉",8),("肉",50)]:
        p.locator("#search").fill(term)
        if p.locator("#pageBar").count():
            expect(p.locator("#count")).to_contain_text(str(n)+" 篇")
            expect(p.locator("#grid .card")).to_have_count(min(n,12))
        else:
            expect(p.locator("#grid .card")).to_have_count(n)
        if term=="鱼":
            expect(p.locator("#grid")).not_to_contain_text("鱼香肉丝")
        print("book",term,n)
    for name in ["奶白鱼汤","昂刺鱼豆腐汤"]:
        p.locator("#search").fill(name)
        p.locator("#grid .card").first.click()
        expect(p.locator("#caption")).to_have_text(name)
        expect(p.locator("#sheet")).to_contain_text("附注")
        print(name,p.locator("#sheet ol li").first.inner_text())
        p.locator("#close").click()
    p.set_viewport_size({"width":390,"height":844})
    p.locator("#findLink").click()
    p.locator("#wish").fill("想吃鱼但花生过敏")
    p.locator("#wish").press("Enter")
    expect(p.locator("#criteria")).to_contain_text("过敏排除 花生")
    expect(p.locator("#criteria")).to_contain_text("0 道符合")
    p.screenshot(path=HERE/"revision"/"mobile.png",full_page=True)
    browser.close()
