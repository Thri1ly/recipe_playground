"""Supplementary UI smoke timing. Uses a fresh local server, KB and browser profile."""
import json
import os
from pathlib import Path
import tempfile
from time import perf_counter

from playwright.sync_api import expect, sync_playwright
from v13.store import UserKB
from .bench_ingest import server, instrument, stages, ms


def exercise(url, store):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True, args=[
            "--disable-background-networking", "--no-proxy-server",
            "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1"])
        page = browser.new_page(service_workers="block")
        page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(url + "/")
                   else route.abort())
        page.set_default_timeout(300000)
        page.goto(url)
        page.locator(".card").first.wait_for()
        if page.locator("#pageBar").count():
            expect(page.locator("#count")).to_contain_text("168 篇")
            expect(page.locator(".card")).to_have_count(12)
        else:
            assert page.locator(".card").count() == 54
        calls = []
        page.on("response", lambda r: calls.append((r.url[len(url):], r.status))
                if r.url.endswith(("/preview", "/confirm")) else None)
        def save(case, title=None):
            lab = case == "lab"
            check, accept, submit = ("#trialCheck", "#trialAccept", "#trialSave") if lab else ("#check", "#accept", "#save")
            route = "/api/lab/" if lab else "/api/"
            calls.clear()
            stages.clear()
            start = perf_counter()
            page.locator(check).click()
            page.locator(submit).wait_for()
            ready = ms(start)
            assert page.locator(submit).is_enabled()
            if page.locator(accept).count():
                page.locator(accept).check()
            start = perf_counter()
            with page.expect_response(url + route + "confirm") as response:
                page.locator(submit).click()
            key = response.value.json()["saved"]
            snap = store.snapshot()
            assert len(snap.entries) == (2 if lab else 1)
            entry, = [e for e in snap.entries if e.key == key]
            if title:
                assert json.loads(entry.payload)["title"]["text"] == title
            committed = ms(start)
            target = page.locator("#sheet .notice").filter(has_text="改良自") if lab else page.locator("#change")
            target.wait_for()
            displayed = ms(start)
            assert calls == [(route + action, 200) for action in ("preview", "confirm")]
            print(json.dumps(dict(case=case, chrome=browser.version, calls=calls, ready_ms=ready,
                                  committed_ms=committed, displayed_ms=displayed, persisted=snap.revision,
                                  counts={tag: len(stages.get(tag, [])) for tag in
                                          ("checks.validate", "robot_jvm", "classify_jvm", "hermit_jvm")})), flush=True)

        for case, button, title in (("create", "add", "鲜香番茄汤"), ("edit", "change", "鲜香番茄蛋汤")):
            page.locator("#" + button).click()
            page.locator("#plain").click()
            page.locator("#raw").fill(title + "\n食材：番茄 150克、鸡蛋 2个、盐 2克\n步骤：\n1. 切块。\n2. 加水煮熟。")
            page.locator("#parse").click()
            page.locator("#check").wait_for()
            save(case, title)
        page.locator("#close").click()
        page.locator("#bookLink").click()
        page.locator("#directory").click()
        expect(page.locator("#lookup")).to_contain_text("1707 项")
        page.locator("#term").fill("oregano")
        expect(page.locator("#lookup")).to_contain_text("牛至")
        page.locator("#close").click()
        page.locator("#weekLink").click()
        meal = page.locator(".meal").first
        for key in ("R02", "R06"):
            meal.locator(".addDish").click()
            page.locator("#filterChoice").fill(key)
            with page.expect_response(lambda r: "/api/weeks/" in r.url and r.request.method == "POST") as saved:
                page.locator(f'[data-pick="{key}"]').click()
                if page.locator("#addBatch").is_visible():
                    page.locator("#addBatch").click()
            assert saved.value.ok
            expect(page.locator("#week")).to_have_attribute("aria-busy", "false")
        expect(meal.locator(".dish")).to_have_count(2)
        assert len(saved.value.json()["slots"][0]["dishes"]) == 2
        print(json.dumps(dict(directory=1707, alias=True, dishes=2)), flush=True)
        page.locator("#labLink").click()
        page.locator('[data-pair="P04"]').click()
        page.locator("#trialTitle").fill("家常试作")
        page.locator("#trialAmount").fill("8g")
        page.locator("#trialBefore").select_option("2")
        save("lab")
        browser.close()


if __name__ == "__main__":
    instrument()
    with tempfile.TemporaryDirectory() as tmp, server(Path(tmp)) as (client, port):
        assert port > 10000
        exercise(str(client.base_url), UserKB(Path(tmp)))
