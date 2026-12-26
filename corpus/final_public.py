"""Read-only acceptance drill on the release demo."""
import httpx
from playwright.sync_api import sync_playwright,expect
from . import final_drill as drill
from .final_drill import shot,page,problems


def book(p,rows,prefix):
    expect(p.locator("#grid .card")).to_have_count(12)
    expect(p.locator("#count")).to_contain_text("168 篇")
    p.locator("#pageBar").scroll_into_view_if_needed()
    shot(p,prefix+"-pages")
    p.click("#nextPage")
    assert p.input_value("#pageNumber")=="2"
    p.select_option("#pageNumber","14")
    p.locator(".card").nth(4).scroll_into_view_if_needed()
    pos=p.evaluate("window.scrollY")
    p.locator(".card").nth(4).click()
    p.wait_for_selector("#sheet[open]")
    p.click("#close")
    assert p.input_value("#pageNumber")=="14" and abs(pos-p.evaluate("window.scrollY"))<=3
    p.click("#toTop")
    assert p.evaluate("window.scrollY")==0
    p.locator("#tabs").get_by_text("新增食谱").click()
    assert p.input_value("#pageNumber")=="1" and "114" in p.inner_text("#count")
    p.click("#nextPage")
    p.fill("#search","凉粉")
    expect(p.locator(".card h3").first).to_have_text("凉粉")
    assert p.input_value("#pageNumber")=="1"
    p.locator(".card").first.click()
    expect(p.locator("#content")).to_contain_text("5 g")
    p.click("#close")
    p.fill("#search","")
    for label,flag in [("蔬菜","vegetable"),("鱼虾海鲜","seafood")]:
        p.locator("#tabs").get_by_text(label).click()
        count=sum(r[flag] for r in rows)
        assert p.inner_text("#count").startswith(str(count)+" 篇")
        print(prefix,label,count)
    p.locator("#tabs").get_by_text("全部").click()
    p.fill("#search","无此菜名")
    expect(p.locator(".empty")).to_be_visible()
    p.click("#clear")
    p.fill("#search","鱼汤")
    expect(p.locator(".card")).to_have_count(4)
    p.locator("#bookTop").scroll_into_view_if_needed()
    shot(p,prefix+"-fish")


def find(p,prefix):
    p.click("#findLink")
    expect(p.locator("#criteria")).to_contain_text("168 道符合")
    for term in ["鱼汤","花生过敏 想吃鱼","花生过敏","对麻油过敏","素菜","荤菜","快手","快手素菜"]:
        p.fill("#wish",term)
        with p.expect_response(lambda r:r.url.endswith("/recommend") and r.request.post_data_json["text"]==term) as resp:
            p.locator("#wish").press("Enter")
        result=resp.value.json()
        expect(p.locator("#criteria")).to_contain_text(str(len(result["results"]))+" 道符合")
        print(prefix,term,len(result["results"]),"incomplete",result["incomplete"])
        if term=="鱼汤":assert len(result["results"])==4
        if term=="花生过敏 想吃鱼":
            i=result["intent"]
            assert i["require"]==["鱼"] and i["allergens"]==["花生"] and i["unknown"]==[]
            expect(p.locator("#criteria")).to_contain_text("过敏排除 花生")
            shot(p,prefix+"-mixed")
        if term=="对麻油过敏":
            assert not result["results"]
            expect(p.locator("#criteria")).to_contain_text("请确认过敏原")
        if term=="快手素菜":
            expect(p.locator("#criteria")).to_contain_text("蛋奶素")
            expect(p.locator("#criteria")).to_contain_text("20 分钟")
            shot(p,prefix+"-criteria")
    p.click("#weekLink")
    expect(p.locator(".meal")).to_have_count(14)
    p.click("#labLink")
    expect(p.locator("#baseCount")).to_contain_text("168 / 168")
    expect(p.locator("#base option")).to_have_count(168)
    expect(p.locator("[data-pair]").first).to_be_visible()
    print("public lab",p.inner_text("#baseCount"))
    shot(p,prefix+"-bases")


def run():
    drill.BASE="http://127.0.0.1:8747"
    with httpx.Client(base_url=drill.BASE,trust_env=False) as c:
        rows=c.get("/api/recipes").json()["rows"]
        assert len(rows)==168 and sum(r["supplement"] for r in rows)==114 and not any(r["private"] for r in rows)
        assert c.get("/favicon.ico").is_success and c.get("/static/bowl.svg").is_success
        print("release",len(rows),"public recipes; supplemental 114; both icon paths OK")
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel="chrome",headless=True)
        print(browser.version)
        for mobile in [False,True]:
            prefix="mobile" if mobile else "desktop"
            p=page(browser,"book",mobile)
            book(p,rows,prefix)
            find(p,prefix)
            p.close()
        browser.close()
    print("console, HTTP or page failures",problems)
    assert not problems


if __name__=="__main__":
    run()
