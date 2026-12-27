"""Isolated browser checks. Use a new output directory, never a running notebook."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import expect, sync_playwright

from v13.store import Kitchen, UserKB
from .verify_dashboard import START, act, download, go, new_page, serve, shot
from .verify_week import verify


def open_list(p, index=0):
    p.locator(".mealShop").nth(index).click()
    expect(p.locator(".purchaseScroll")).to_be_visible()
    expect(p.locator("#mealShopping input:checked")).to_have_count(0)
    if p.locator(".purchaseRow").count():
        expect(p.locator("#addStock")).to_be_disabled()
        expect(p.locator("#checkedCount")).to_have_text("已选 0 项")


def save(p):
    with p.expect_response(lambda r: r.url.endswith(START) and r.request.method=="GET") as updated:
        result = act(p, "#addStock")
    expect(p.locator("#sheet")).to_be_hidden()
    expect(p.locator("#toast")).to_contain_text("厨房新增")
    return result, updated.value.json()


def desktop(browser, base, db, errors, out):
    p = new_page(browser, base, errors)
    go(p, START)
    open_list(p)
    expect(p.locator("#mealShopping")).to_contain_text("尚未安排")
    p.click("#close")
    w = act(p, "#generate")
    verify(w)
    expect(p.locator(".mealShop")).to_have_count(14)
    p.locator(".day").first.evaluate("e=>e.scrollIntoView()")
    shot(p, out, "week")
    open_list(p)
    s = w["slots"][0]
    expect(p.locator("#caption")).to_contain_text(START+" · 午餐")
    for dish in s["dishes"]:
        expect(p.locator(".purchaseMenu")).to_contain_text(dish["title"])
    assert p.locator(".purchaseRow details p").count() == s["nutrition"]["total"]
    assert all("午餐" in text and "晚餐" not in text for text in p.locator(".purchaseRow details p").all_text_contents())
    p.locator(".purchaseRow summary").first.click()
    p.locator(".purchaseRow label").first.click()
    shot(p, out, "lunch")
    p.click("#cancelShopping")
    open_list(p, 1)
    expect(p.locator("#caption")).to_contain_text("晚餐")
    p.keyboard.press("Escape")
    assert db.kitchen() == Kitchen()
    act(p, "[data-do=lock]")
    p.close()
    return w


def phone(browser, base, db, errors, out, w):
    p = new_page(browser, base, errors, True)
    go(p, START)
    open_list(p)
    expect(p.locator(".purchaseMenu")).to_contain_text("锁餐")
    oil = p.locator(".purchaseRow label").filter(has_text="食用油").first
    oil.tap()
    p.locator(".purchaseRow label").filter(has_text="嫩豆腐").last.tap()
    expect(p.locator("#checkedCount")).to_have_text("已选 2 项")
    expect(p.locator("#addStock")).to_be_in_viewport(ratio=1)
    shot(p, out, "phone")
    result, new = save(p)
    assert set(result["added"]) == {"食用油", "嫩豆腐"} and db.kitchen().ingredients == result["added"]
    assert new["nutrition"] == w["nutrition"] and new["days"] == w["days"]
    assert new["slots"][0]["dishes"] == w["slots"][0]["dishes"]
    assert any(row["name"] == "嫩豆腐" and row["stock"] for row in new["pending"])
    p.click("#kitchen")
    expect(p.locator("#kingredients")).to_have_value("、".join(result["added"]))
    p.click("#close")
    open_list(p)
    expect(oil).to_contain_text("已有待核")
    oil.tap()
    assert save(p)[0] == {"added": [], "skipped": 1}
    download(p, new, out, "mobile")
    assert "已有待核" in (out/"mobile.txt").read_text(encoding="utf8")
    p.click("#later")
    go(p, "2027-01-04")
    open_list(p)
    expect(p.locator(".purchaseRow")).to_have_count(0)
    p.click("#close")
    p.close()
    return result["added"]


def concurrent_edit(browser, base, db, errors):
    stale_errors = []
    stale = new_page(browser, base, stale_errors)
    editor = new_page(browser, base, errors)
    for p in (stale, editor):
        go(p, START)
    original = db.kitchen()
    open_list(stale, 1)
    stale.locator(".purchaseRow label").first.click()
    changed = act(editor, ".meal:not(.fixed) [data-do=swap]")
    with stale.expect_response(lambda r: r.url.endswith("/shopping") and r.request.method=="POST") as wait:
        stale.click("#addStock")
    assert wait.value.status == 422
    expect(stale.locator("#toast")).to_contain_text("已变化")
    assert db.kitchen() == original
    open_list(stale, 1)
    expect(stale.locator(".purchaseMenu")).to_contain_text(changed["slots"][1]["dishes"][0]["title"])
    stale.locator(".purchaseRow label").first.click()
    stale.evaluate("location.hash='#book'")
    expect(stale.locator("#sheet")).to_be_hidden()
    # The book route starts image loads. Let both clients drain before stopping uvicorn.
    stale.wait_for_load_state("networkidle")
    editor.wait_for_load_state("networkidle")
    assert db.kitchen() == original
    assert all((isinstance(e, tuple) and e == (422, wait.value.url)) or
               (isinstance(e, str) and "422" in e) for e in stale_errors), stale_errors
    stale.close()
    editor.close()
    print("two tabs · outdated submission rejected (422), refreshed after swap")


def restart(browser, base, db, errors, out, names):
    p = new_page(browser, base, errors, True)
    go(p, START)
    assert db.kitchen().ingredients == names
    open_list(p)
    expect(p.locator("#mealShopping")).to_contain_text("已有待核")
    shot(p, out, "recorded")
    p.click("#close")
    p.click("#kitchen")
    p.uncheck("#enabled")
    p.click("#saveKitchen")
    expect(p.locator("#weekKitchen")).to_contain_text("停用")
    open_list(p)
    expect(p.locator("#mealShopping")).to_contain_text("仍可记录")
    p.locator(".purchaseRow label").filter(has_text="鲈鱼").first.tap()
    assert save(p)[0]["added"] == ["鲈鱼"]
    assert db.kitchen() == Kitchen(enabled=False, ingredients=names+["鲈鱼"])
    p.click("#kitchen")
    p.fill("#kallergens", "花生")
    p.click("#saveKitchen")
    expect(p.locator("#weekKitchen")).to_contain_text("花生")
    open_list(p)
    expect(p.locator("#mealShopping")).to_contain_text("未计入")
    assert db.kitchen().allergens == ["花生"]
    p.close()


def main(out):
    out.mkdir(parents=True, exist_ok=False)
    errors = []
    with TemporaryDirectory(prefix="shopping-") as directory, sync_playwright() as pw:
        path = Path(directory)
        db = UserKB(path)
        browser = pw.chromium.launch(channel="chrome", headless=True)
        print("Chrome", browser.version)
        with serve(path) as base:
            week = desktop(browser, base, db, errors, out)
            names = phone(browser, base, db, errors, out, week)
            concurrent_edit(browser, base, db, errors)
        with serve(path) as base:
            restart(browser, base, db, errors, out, names)
        browser.close()
    assert not errors, errors
    print("passed · desktop, phone, export, restart, disabled, risk")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    main(parser.parse_args().output)
