"""Browser and HTTP acceptance with two lifetimes of one temporary notebook."""
from pathlib import Path
import json
import tempfile
from time import perf_counter

from playwright.sync_api import expect, sync_playwright

from scripts.bench_ingest import server
from v13.catalog import ROOT
from v14.browser_drill import open_page, go_week
from v14.verify_week import verify

START = "2026-12-28"
WEEK = "/api/weeks/" + START


def fit(p, selector="body"):
    assert p.locator(selector).evaluate("e => e.scrollWidth <= e.clientWidth + 1"), selector


def browse(browser, base, mobile, errors, rows, records):
    p = open_page(browser, base + "/#book", mobile, errors=errors, height=1000)
    expect(p.locator("#count")).to_have_text("400 篇", timeout=12000)
    start = perf_counter()
    seen = []
    for number in range(1, 35):
        if number > 1:
            p.select_option("#pageNumber", str(number))
        keys = p.locator("#grid .card").evaluate_all("els => els.map(e => e.dataset.key)")
        assert len(keys) == (4 if number == 34 else 12)
        seen.extend(keys)
        assert p.locator("#grid .aiNote").filter(has_text="插画占位").count() == sum(k in records for k in keys)
        fit(p)
        # Rapid page changes can cancel the lazy requests and strand an open
        # proactor connection on Windows. Decode each photographed card before
        # changing the DOM. A missing image must not pass via the art fallback.
        photos = p.locator("#grid img[data-dish]")
        assert photos.count() == sum(k not in records for k in keys)
        photos.evaluate_all("""imgs => Promise.all(imgs.map(img => {
            img.loading = 'eager';
            return img.decode();
        }))""")
    assert len(set(seen)) == len(seen) == len(rows) == 400
    print("phone" if mobile else "desktop", len(seen), "34 pages", round(perf_counter()-start, 2), flush=True)
    # UI projection and title ranking, including rows near the end.
    checks = list(records)[::25] if mobile else list(records)
    for key in checks:
        p.fill("#search", records[key]["title"])
        assert p.locator("#grid .card").first.get_attribute("data-key") == key
    key = checks[-1]
    p.locator("#grid .card").first.click()
    expect(p.locator("#sheet")).to_contain_text(records[key]["author"])
    expect(p.locator("#sheet")).to_contain_text("制作步骤")
    expect(p.locator("#sheet a").filter(has_text="查看原文")).to_have_attribute("href", records[key]["url"])
    fit(p, "#sheet")
    p.click("#close")
    p.click("#findLink")
    p.fill("#wish", "鱼汤")
    p.click("#query button.primary")
    expect(p.locator("#grid .card")).to_have_count(5)
    fit(p)
    p.wait_for_load_state("networkidle")
    p.close()


def meal(browser, base, mobile, errors, purchase=False):
    p = open_page(browser, base + "/#week", mobile, errors=errors, height=1000)
    go_week(p, START)
    expect(p.locator(".mealShop")).to_have_count(14)
    p.locator(".mealShop").first.click()
    expect(p.locator(".purchaseScroll")).to_be_visible()
    fit(p, "#sheet")
    labels = p.locator(".purchaseRow label")
    assert labels.count() >= 2
    added = []
    if purchase:
        labels.first.click()
        labels.nth(1).click()
        expect(p.locator("#checkedCount")).to_have_text("已选 2 项")
        with p.expect_response(lambda r: r.url.endswith("/shopping") and r.request.method == "POST") as event:
            p.click("#addStock")
        added = event.value.json()["added"]
        assert len(added) == 2
        expect(p.locator("#sheet")).to_be_hidden()
    else:
        p.click("#close")
    p.locator(".mealPrep").first.click()
    expect(p.locator(".prepTiming")).to_be_visible()
    fit(p)
    p.wait_for_load_state("networkidle")
    p.close()
    return added


def drill():
    errors = []
    records = json.loads((ROOT / "corpus/family/records.json").read_bytes())
    with tempfile.TemporaryDirectory() as tmp:
        with server(Path(tmp)) as (client, port), sync_playwright() as driver:
            def post(path, **payload):
                r = client.post(path, json=payload)
                assert r.is_success, (path, r.status_code, r.text[:240])
                return r.json()

            base = f"http://127.0.0.1:{port}"
            rows = client.get("/api/recipes").raise_for_status().json()["rows"]
            browser = driver.chromium.launch(channel="chrome", headless=True)
            for phone in (False, True):
                browse(browser, base, phone, errors, rows, records)
            w = post(WEEK, action="generate", revision=client.get(WEEK).json()["revision"])
            verify(w)
            added_dishes = sum(d["key"] in records for s in w["slots"] for d in s["dishes"])
            print("week 14 x 4", added_dishes, "new picks", flush=True)
            meal(browser, base, False, errors)
            stock = meal(browser, base, True, errors, purchase=True)
            browser.close()
            assert not errors, errors[:3]
            slot = w["slots"][0]["id"]
            view = client.get("/api/prep", params={"slot":slot}).raise_for_status().json()
            assert len(view["dishes"]) == 4
            task = view["preparation"][0]["id"]
            change = dict(slot=slot, revision=view["revision"], settings=view["settings"], checks={task:True})
            saved = post("/api/prep", **change)
            assert client.post("/api/prep", json=change).status_code == 422
            print("shopping", stock, "prep", len(view["preparation"]), "stale rejected", flush=True)
            q = dict(base="R09", goal="增甜")
            opt = post("/api/lab/options", **q)
            trial = dict(**q, context=opt["context"], pair="P04", title="核验蜂蜜鸡翅", amount="8g", before=2)
            preview = post("/api/lab/preview", **trial)
            assert preview["lineage"]["name"] == "蜂蜜"
            key = post("/api/lab/confirm", **trial, token=preview["token"], accept_new=True, confirmed=True)["saved"]
        with server(Path(tmp)) as (other, _):
            book = other.get("/api/recipes").raise_for_status().json()["rows"]
            assert len(book) == 401 and sum(r["private"] for r in book) == 1
            assert other.get("/api/recipes/" + key).json()["lineage"]["base"] == "R09"
            assert set(other.get("/api/kitchen").json()["ingredients"]) == set(stock)
            verify(other.get(WEEK).json())
            again = other.get("/api/prep", params={"slot":slot}).raise_for_status().json()
            assert again["preparation"][0]["done"] and again["preparation"][0]["id"] == task
            assert saved["preparation"][0]["done"]
            print("restart public=400 derived=1 stock=2 prep=1 week=56", flush=True)


if __name__ == "__main__":
    drill()
