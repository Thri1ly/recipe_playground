"""Supplementary UI smoke timing. Uses a fresh local server, KB and browser profile."""
import json
import os
from pathlib import Path
import socket
import tempfile
import threading
from time import perf_counter, sleep

import uvicorn
from playwright.sync_api import expect, sync_playwright
from v13.web import create_app
from v13.store import UserKB
from .bench_ingest import instrument, stages, ms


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
        assert page.locator(".card").count() == 54
        calls = []
        page.on("response", lambda r: calls.append((r.url[len(url):], r.status))
                if r.url.endswith(("/preview", "/confirm")) else None)
        for case, button, title in (("create", "add", "鲜香番茄汤"), ("edit", "change", "鲜香番茄蛋汤")):
            page.locator("#" + button).click()
            page.locator("#plain").click()
            page.locator("#raw").fill(title + "\n食材：番茄 150克、鸡蛋 2个、盐 2克\n步骤：\n1. 切块。\n2. 加水煮熟。")
            page.locator("#parse").click()
            page.locator("#check").wait_for()
            calls.clear()
            stages.clear()
            start = perf_counter()
            page.locator("#check").click()
            page.locator("#save").wait_for()
            ready = ms(start)
            assert page.locator("#save").is_enabled()
            if page.locator("#accept").count():
                page.locator("#accept").check()
            start = perf_counter()
            with page.expect_response(url + "/api/confirm") as response:
                page.locator("#save").click()
            key = response.value.json()["saved"]
            snap = store.snapshot()
            assert len(snap.entries) == 1 and snap.entries[0].key == key
            assert json.loads(snap.entries[0].payload)["title"]["text"] == title
            committed = ms(start)
            page.locator("#change").wait_for()
            displayed = ms(start)
            assert calls == [("/api/preview", 200), ("/api/confirm", 200)]
            print(json.dumps(dict(case=case, chrome=browser.version, calls=calls, ready_ms=ready,
                                  committed_ms=committed, displayed_ms=displayed, persisted=snap.revision,
                                  counts={tag: len(stages.get(tag, [])) for tag in
                                          ("checks.validate", "robot_jvm", "classify_jvm", "hermit_jvm")})), flush=True)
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
        calls.clear()
        stages.clear()
        start = perf_counter()
        page.locator("#trialCheck").click()
        page.locator("#trialSave").wait_for()
        ready = ms(start)
        if page.locator("#trialAccept").count():
            page.locator("#trialAccept").check()
        start = perf_counter()
        with page.expect_response(url + "/api/lab/confirm") as response:
            page.locator("#trialSave").click()
        key = response.value.json()["saved"]
        snap = store.snapshot()
        assert len(snap.entries) == 2 and any(e.key == key for e in snap.entries)
        committed = ms(start)
        page.locator("#sheet .notice").filter(has_text="改良自").wait_for()
        displayed = ms(start)
        assert calls == [("/api/lab/preview", 200), ("/api/lab/confirm", 200)]
        print(json.dumps(dict(case="lab", calls=calls, ready_ms=ready, committed_ms=committed,
                              displayed_ms=displayed, persisted=snap.revision,
                              counts={k: len(stages.get(k, [])) for k in
                                      ("checks.validate", "robot_jvm", "classify_jvm", "hermit_jvm")})), flush=True)
        browser.close()


if __name__ == "__main__":
    instrument()
    with tempfile.TemporaryDirectory() as tmp, socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        assert port > 10000
        app = create_app(Path(tmp), port)
        server = uvicorn.Server(uvicorn.Config(app, access_log=False, log_level="error", proxy_headers=False))
        thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            while not server.started:
                assert thread.is_alive()
                sleep(.005)
            exercise(f"http://127.0.0.1:{port}", UserKB(Path(tmp)))
        finally:
            server.should_exit = True
            thread.join(timeout=10)
