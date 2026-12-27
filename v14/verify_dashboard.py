"""Actual browser workflow, disposable notebook, local ephemeral sockets only."""
import argparse
from contextlib import contextmanager
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from functools import partial
from playwright.sync_api import expect
from .browser_drill import chrome, open_page, go_week as go, act as week_action, shopping_text, submit, beef_draft, kitchen, shot as capture
from v13.catalog import FULL_SHA
from v13.store import UserKB
from scripts.bench_ingest import server
from .verify_week import verify

START = "2026-12-28"
LEGACY = "2026-12-21"


@contextmanager
def serve(directory):
    with server(directory) as (client, _):
        yield str(client.base_url)


def shot(page, out, name):
    capture(page, name, out, check=".meal,.dish,.meals,#settings,#meals,#choices,.groceries,dialog[open]")


def new_page(browser, base, errors, mobile=False, start=None):
    p = open_page(browser, base+"/#week", mobile, errors=errors, height=1000)
    if start:
        go(p,start)
    else:
        p.wait_for_selector(".meal")
    return p


act = partial(week_action, post=True)


def download(p, w, out, tag):
    data = shopping_text(p, w, out, tag, tag=="mobile")
    refs = [s for item in w["items"] for s in item["sources"]] + [r["source"] for r in w["pending"]]
    for src in refs:
        assert any(src["key"] in line and src["scale_basis"] in line and f"L{src['line']} · " in line
                   and (src["original"] or src["raw"]) in line for line in data.splitlines())
    print("download",tag,len(refs),len(w["items"]),len(w["pending"]))
    assert "份量偏大" in data and "原谱 × 1 待核" in data
    shot(p,out,tag+"-list")
    if tag=="mobile":
        p.click("#showDays")


def schedule(browser, base, out, errors):
    p = new_page(browser,base,errors,start=START)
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
    p = new_page(browser,base,errors,True,START)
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
    p = new_page(browser,base,errors,start=START)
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
    beef_draft(p)
    submit(p,"preview")
    submit(p,"confirm")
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
    p = new_page(browser,base,errors,True,LEGACY)
    expect(p.locator(".fixed")).to_contain_text("糖拌西红柿")
    assert p.input_value('[aria-label=午餐模式]')=="single"
    go(p,START)
    expect(p.locator(".fixed .dish")).to_have_count(4)
    go(p,"2027-01-11")
    expect(p.locator(".fixed")).to_contain_text("清炖牛肉汤")
    kitchen(p,"#kallergens","花生")
    expect(p.locator("#weekCount")).to_contain_text("计入 0 道")
    expect(p.locator("#export")).to_be_disabled()
    expect(p.locator("#toast")).to_be_hidden()
    shot(p,out,"allergy")
    p.click("#labLink")
    expect(p.locator("#baseCount")).to_contain_text("条件受限",timeout=30000)
    p.close()


@contextmanager
def rehearsal(out):
    out.mkdir(parents=True, exist_ok=False)
    errors = []
    with TemporaryDirectory(prefix="recipe-ui-") as directory, chrome() as browser:
        yield browser, Path(directory), UserKB(Path(directory)), errors
        assert not errors, errors


def main(out):
    with rehearsal(out) as (b, path, db, errors):
        old = dict(key="R04",title="糖拌西红柿",locked=True,version=FULL_SHA,rules="1.4.1",reason="手动选菜")
        saved = json.dumps(dict(settings={},picks={LEGACY+"/午餐":old},roll=1))
        db.save_week(LEGACY,saved,db.week_context(LEGACY))
        with serve(path) as base:
            schedule(b,base,out,errors)
            personal(b,base,out,errors)
        with serve(path) as base:
            restart(b,base,out,errors)
        assert db.week_context(LEGACY)[2] == saved
    print("passed · restart, legacy, four pages, no HTTP/console errors")


def output_directory():
    parser = argparse.ArgumentParser()
    parser.add_argument("output",type=Path)
    return parser.parse_args().output


if __name__=="__main__":
    main(output_directory())
