"""Actual browser workflow, disposable notebook, local ephemeral sockets only."""
import argparse
from contextlib import contextmanager
import json
from pathlib import Path
import socket
from tempfile import TemporaryDirectory
from threading import Thread
from time import perf_counter, sleep

from playwright.sync_api import sync_playwright, expect
import uvicorn

from v13.catalog import FULL_SHA, ROOT
from v13.store import UserKB
from v13.web import create_app
from .verify_week import verify

START = "2026-12-28"
LEGACY = "2026-12-21"


@contextmanager
def serve(directory):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        config = uvicorn.Config(create_app(directory, port), log_level="warning", proxy_headers=False)
        server = uvicorn.Server(config)
        thread = Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            deadline = perf_counter()+60
            while not server.started:
                if not thread.is_alive() or perf_counter() > deadline:
                    raise RuntimeError("服务启动失败")
                sleep(.02)
            yield f"http://127.0.0.1:{port}"
        finally:
            server.should_exit = True
            thread.join(10)
            assert not thread.is_alive()


def shot(page, out, name):
    page.wait_for_load_state("networkidle")
    size = page.evaluate("""() => [innerWidth,document.documentElement.scrollWidth,
        ...[...document.querySelectorAll('.meal,.dish,.meals,#settings,#meals,#choices,.groceries,dialog[open]')]
        .filter(e=>e.clientWidth && e.scrollWidth>e.clientWidth+1).map(e=>e.id||e.className)]""")
    print(name, size)
    page.screenshot(path=out/(name+".png"), animations="disabled")
    assert size[0] == size[1] and len(size) == 2


def new_page(browser, base, errors, mobile=False):
    p = browser.new_page(viewport={"width":390,"height":844} if mobile else {"width":1440,"height":1000},
                         is_mobile=mobile, has_touch=mobile, accept_downloads=True)
    p.set_default_timeout(30000)
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.on("response", lambda r: errors.append((r.status,r.url)) if r.status>=400 else None)
    p.on("console", lambda m: errors.append(m.text) if m.type=="error" else None)
    p.goto(base+"/#week")
    p.wait_for_selector(".meal")
    return p


def go(p, date):
    if p.input_value("#monday") != date:
        p.fill("#monday", date)
        p.locator("#monday").blur()
    expect(p.locator("#weekCount")).to_contain_text(date)
    expect(p.locator("#week")).to_have_attribute("aria-busy","false")


def act(p, selector):
    with p.expect_response(lambda r: "/api/weeks/" in r.url and r.request.method=="POST") as waiting:
        p.locator(selector).first.click()
    r = waiting.value
    assert r.ok, r.text()
    expect(p.locator("#week")).to_have_attribute("aria-busy","false")
    return r.json()


def download(p, w, out, tag):
    if tag=="mobile":
        p.click("#showList")
    expect(p.locator(".occurrence")).to_have_count(len(w["pending"]))
    with p.expect_download() as wait:
        p.click("#export")
    data = wait.value.path().read_text(encoding="utf-8-sig")
    assert data.count("□ ") == len(w["items"])+len(w["pending"])
    refs = [s for item in w["items"] for s in item["sources"]] + [r["source"] for r in w["pending"]]
    for src in refs:
        assert any(src["key"] in line and src["scale_basis"] in line and f"L{src['line']} · " in line
                   and (src["original"] or src["raw"]) in line for line in data.splitlines())
    print("download",tag,len(refs),len(w["items"]),len(w["pending"]))
    assert "份量偏大" in data and "原谱 × 1 待核" in data
    (out/(tag+".txt")).write_bytes(data.encode())
    p.locator(".pendingGroup summary").first.click()
    p.locator("#pendingTitle").scroll_into_view_if_needed()
    shot(p,out,tag+"-list")
    if tag=="mobile":
        p.click("#showDays")


def schedule(browser, base, out, errors):
    p = new_page(browser,base,errors)
    go(p, START)
    w = act(p,"#generate")
    verify(w)
    expect(p.locator(".dish")).to_have_count(56)
    expect(p.locator("#planInfo")).to_contain_text(str(w["nutrition"]["subtotal"]["kcal"][0]))
    p.evaluate("window.scrollTo(0,0)")
    shot(p,out,"desktop")
    p.click("#planInfo .totals summary")
    shot(p,out,"nutrition")
    download(p,w,out,"desktop")
    p.close()
    p = new_page(browser,base,errors,True)
    go(p,START)
    expect(p.locator(".dish")).to_have_count(56)
    p.evaluate("window.scrollTo(0,0)")
    shot(p,out,"phone-settings")
    p.click("[data-day='4']")
    expect(p.locator(".day").nth(4)).to_be_in_viewport()
    p.click("[data-day='0']")
    p.locator(".day").first.evaluate("e=>e.scrollIntoView()")
    shot(p,out,"mobile")
    soup = p.locator('.meal').first.locator('.dish').last
    soup.locator(".dishFacts>summary").click()
    soup.locator(".dishFacts details summary").click()
    soup.evaluate("e=>e.scrollIntoView()")
    links = soup.locator(".dishFacts a")
    assert links.count() and all(a.get_attribute("href").endswith("/"+a.inner_text().split()[1]+"/nutrients")
                                 and a.inner_text().split()[1].isdigit() for a in links.all())
    shot(p,out,"evidence")
    download(p,w,out,"mobile")
    p.close()
    p = new_page(browser,base,errors)
    go(p,START)
    act(p,'[data-do="lock"]')
    assert not p.locator(".fixed [data-do=fill],.fixed [data-do=clear_meal]").count()
    locked = act(p,"#generate")
    verify(locked)
    assert locked["slots"][0]["dishes"] == w["slots"][0]["dishes"]
    act(p,'[data-do="unlock"]')
    changed = act(p,'[data-do="swap"]')
    first = changed["slots"][0]["dishes"]
    assert first[0]["role"] == "蛋白" and first[0]["family"] != w["slots"][0]["dishes"][0]["family"]
    p.once("dialog", lambda dialog: dialog.dismiss())
    p.locator("[data-do=clear_meal]").first.click()
    assert p.locator(".dish").count()==56
    p.once("dialog", lambda dialog: dialog.accept())
    cleared = act(p,"[data-do=clear_meal]")
    assert not cleared["slots"][0]["dishes"]
    p.locator(".addDish").first.click()
    for key in ("R02","R26"):
        p.fill("#filterChoice",key)
        p.click(f"[data-pick={key}]")
    act(p,"#addBatch")
    act(p,"[data-do=lock]")
    partial = act(p,"[data-do=fill]")
    assert partial["slots"][0]["complete"] and partial["slots"][0]["locked"]
    assert [d["key"] for d in partial["slots"][0]["dishes"][:2]]==["R02","R26"]
    shot(p,out,"locked")
    p.click("#later")
    go(p,"2027-01-04")
    p.click("#copySettings")
    expect(p.locator("#apply")).to_have_text("保存更改")
    p.check('#meals input[value=早餐]')
    p.select_option('[aria-label=早餐模式]',"single")
    mixed = act(p,"#generate")
    assert all(len(s["dishes"])==(1 if s["meal"]=="早餐" else 4) for s in mixed["slots"])
    p.select_option('[aria-label=早餐模式]',"balanced")
    three = act(p,"#generate")
    assert three["repeated_soups"] and len(three["slots"])==21
    p.fill("#limit","10")
    sparse = act(p,"#generate")
    assert sparse["soup_pool"]["weekday"]==0 and "汤" in sparse["slots"][0]["missing"]
    expect(p.locator("#toast")).to_be_hidden()
    shot(p,out,"sparse")
    p.check("#requireTools")
    blocked = act(p,"#generate")
    assert not blocked["items"] and not blocked["pending"] and blocked["nutrition"]["subtotal"] is None
    shot(p,out,"blocked")
    p.close()


def personal(browser, base, out, errors):
    p = new_page(browser,base,errors)
    p.click("#bookLink")
    p.click("#add")
    p.fill("#raw",(ROOT/"v14/beef.txt").read_text(encoding="utf8"))
    p.click("#parse")
    p.wait_for_selector("#check")
    with p.expect_response(lambda r:r.url.endswith("/preview"),timeout=260000) as waiting:
        p.click("#check")
    assert waiting.value.ok, waiting.value.text()
    if p.locator("#accept").count():
        p.check("#accept")
    p.click("#save")
    expect(p.locator("#caption")).to_have_text("清炖牛肉汤",timeout=90000)
    shot(p,out,"personal")
    p.click("#close")
    p.click("#findLink")
    p.fill("#wish","牛肉汤")
    p.click("#query .primary")
    expect(p.locator("#grid")).to_contain_text("清炖牛肉汤")
    p.click("#labLink")
    p.fill("#baseTerm","清炖牛肉汤")
    expect(p.locator(".baseCard h2")).to_have_text("清炖牛肉汤",timeout=30000)
    shot(p,out,"lab")
    p.click("#weekLink")
    p.wait_for_selector(".meal")
    go(p,"2027-01-11")
    p.locator(".addDish").first.click()
    p.fill("#filterChoice","清炖牛肉汤")
    p.locator("[data-pick]").first.click()
    act(p,"#addBatch")
    saved = act(p,"[data-do=lock]")
    assert saved["slots"][0]["dishes"][0]["title"]=="清炖牛肉汤" and saved["pending"]
    p.close()


def restart(browser,base,out,errors):
    p = new_page(browser,base,errors,True)
    go(p,LEGACY)
    expect(p.locator(".fixed")).to_contain_text("糖拌西红柿")
    assert p.input_value('[aria-label=午餐模式]')=="single"
    go(p,START)
    expect(p.locator(".fixed .dish")).to_have_count(4)
    go(p,"2027-01-11")
    expect(p.locator(".fixed")).to_contain_text("清炖牛肉汤")
    p.click("#kitchen")
    p.fill("#kallergens","花生")
    p.click("#saveKitchen")
    expect(p.locator("#weekCount")).to_contain_text("计入 0 道")
    expect(p.locator("#export")).to_be_disabled()
    expect(p.locator("#toast")).to_be_hidden()
    shot(p,out,"allergy")
    p.click("#labLink")
    expect(p.locator("#baseCount")).to_contain_text("条件受限",timeout=30000)
    p.close()


def main(out):
    out.mkdir(parents=True, exist_ok=False)
    errors = []
    with TemporaryDirectory(prefix="dashboard-") as directory, sync_playwright() as pw:
        path = Path(directory)
        db = UserKB(path)
        old = dict(key="R04",title="糖拌西红柿",locked=True,version=FULL_SHA,rules="1.4.1",reason="手动选菜")
        saved = json.dumps(dict(settings={},picks={LEGACY+"/午餐":old},roll=1))
        db.save_week(LEGACY,saved,db.week_context(LEGACY))
        b = pw.chromium.launch(channel="chrome",headless=True)
        print("Chrome",b.version)
        with serve(path) as base:
            schedule(b,base,out,errors)
            personal(b,base,out,errors)
        with serve(path) as base:
            restart(b,base,out,errors)
        b.close()
        assert db.week_context(LEGACY)[2] == saved
        assert not errors, errors
    print("passed · restart, legacy, four pages, no HTTP/console errors")


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output",type=Path)
    main(parser.parse_args().output)
