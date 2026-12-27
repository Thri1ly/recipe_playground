"""Check every new recipe detail on two viewports using an empty private store."""
from pathlib import Path
import json
import tempfile

from playwright.sync_api import expect, sync_playwright

from scripts.bench_ingest import server
from scripts.family_drill import fit
from v13.catalog import ROOT
from v14.browser_drill import open_page


def check(browser, base, rows, phone):
    errors = []
    page = open_page(browser, base + "/#book", phone, errors=errors, height=1000)
    expect(page.locator("#count")).to_have_text("400 篇", timeout=12000)
    items = steps = options = 0
    for row in rows:
        src = row["source"]
        title = row["title"]
        page.fill("#search", title)
        first = page.locator("#grid .card").first
        assert first.get_attribute("data-key") == row["key"]
        first.click()
        expect(page.locator("#sheet")).to_be_visible()
        expect(page.locator("#caption")).to_have_text(title)
        fit(page, "#sheet")
        fit(page, "#content")
        link = page.locator("#sheet a").filter(has_text="查看原文")
        assert link.get_attribute("href") == src["url"]
        text = page.locator("#content").inner_text()
        assert src["author"] in text and src.get("note", "") in text, title
        ingredients = page.locator("#content > .row").all_text_contents()
        assert len(ingredients) == len(row["ingredients"]), title
        for line, item in zip(ingredients, row["ingredients"], strict=True):
            token = item["name"] + ("（可选）" if item["optional"] else "")
            assert line.startswith(token + item["amount"]) and line.endswith("L" + str(item["line"])), (title, line)
            options += int(item["optional"])
            items += 1
        actions = page.locator("#content > ol > li").all_text_contents()
        assert len(actions) == len(row["steps"]), title
        for line, step in zip(actions, row["steps"], strict=True):
            assert line == step["text"] + " L" + str(step["line"]), (title, line)
            steps += 1
        page.click("#close")
    assert not errors and (len(rows), items, steps, options) == (232, 1978, 750, 13)
    print("phone" if phone else "desktop", len(rows), items, steps, options, flush=True)
    page.context.close()


def run():
    records = json.loads((ROOT / "corpus/family/records.json").read_bytes())
    with tempfile.TemporaryDirectory() as tmp, server(Path(tmp)) as (client, port), sync_playwright() as driver:
        rows = []
        for key, record in records.items():
            row = client.get("/api/recipes/" + key).raise_for_status().json()
            assert row["source"]["url"] == record["url"] and row["title"] == record["title"]
            assert row["source"].get("note") == record.get("note")
            rows.append(row)
        browser = driver.chromium.launch(channel="chrome", headless=True)
        for phone in (False, True):
            check(browser, f"http://127.0.0.1:{port}", rows, phone)
        browser.close()


if __name__ == "__main__":
    run()
