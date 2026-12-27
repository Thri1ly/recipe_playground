"""Inspect cookware order, confirmations and timing in two real browser sizes."""
import json
from pathlib import Path
import tempfile

from playwright.sync_api import expect, sync_playwright

from scripts.bench_ingest import server
from scripts.family_drill import fit
from scripts.family_meals import SLOT, VOLUME, WEEK
from v14.browser_drill import go_week, open_page

KEYS = list(json.loads((VOLUME / "records.json").read_bytes()))


def key(n):
    return KEYS[n-1] if isinstance(n, int) else n


def write(p, selector):
    with p.expect_response(lambda r: r.url.endswith("/api/prep") and r.request.method == "POST") as saved:
        p.click(selector)
    assert saved.value.ok, saved.value.text()
    return saved.value.json()


def tab(p, n):
    p.click(f'.prepTabs [data-phase="{n}"]')
    expect(p.locator(f'.prepTabs [data-phase="{n}"]')).to_have_attribute("aria-pressed", "true")
    fit(p, "#prepScroll")
    fit(p, "#sheet")
    fit(p)


def settings(p, burners, extra, minimum=None):
    p.locator("#prepConfig summary").click()
    p.select_option("#prepForm select", str(burners))
    p.locator('input[name="arrival"]').fill("17:00")
    p.locator('input[name="serve"]').fill("17:20")
    if p.locator(".extraPan").count():
        p.locator('.extraPan input').first.set_checked(extra)
    fit(p, "#prepScroll")
    v = write(p, "#prepForm button")
    assert v["settings"]["burners"] == burners and not v["blocked"] and not v["pending"]
    assert bool(v["settings"]["extra_pans"]) == extra
    expect(p.locator(".prepTiming")).to_contain_text("单灶" if burners == 1 else "双灶")
    if minimum is not None:
        assert v["time"]["elapsed_lower_seconds"] == minimum*60
        expect(p.locator(".prepStats b").first).to_have_text(f"≥ {minimum} 分钟")
        expect(p.locator(".prepTiming .prepAlert")).to_have_count(int(minimum > 20))
    return v


def inspect_order(p, view):
    tab(p, 4)
    cards = p.locator("#prepScroll .prepCard")
    expect(cards).to_have_count(len(view["order"]))
    for i, s in enumerate(view["order"]):
        card = cards.nth(i)
        expect(card.locator(f'#task-{s["task"]}')).to_have_count(1)
        expect(card).to_contain_text(s["text"])
        caption = card.locator("small").first.inner_text()
        assert ("灶 " + str(s["burner"]) in caption) if s.get("burner") else ("灶 " not in caption)
        assert caption.rstrip().endswith("、".join(s["devices"]))
        for note in s.get("pan_notes", []):
            expect(card).to_contain_text(note)
        for name, assigned in s["assigned"].items():
            if name != assigned:
                expect(card).to_contain_text("使用 " + assigned)


def check(browser, base, phone, errors, a, b, pan):
    p = open_page(browser, base + "/#week", phone, errors=errors)
    go_week(p, SLOT.split("/")[0])
    p.locator(".mealPrep").first.click()
    view = settings(p, 2, False, {(203, 230): 35, (135, 230): 40, ("R20", 230): 30}.get((a, b)))
    if pan:
        claims = [s for s in view["order"] if pan in s["assigned"]]
        assert max(s["seq"] for s in claims if s["key"] == key(a)) < min(
            s["seq"] for s in claims if s["key"] == key(b))
        assert any("清洁" in note for step in claims for note in step.get("pan_notes", []))
    if (a, b) in [(203, 230), ("R20", 230)]:
        tab(p, 2)
        expect(p.locator(".prepLoads")).to_contain_text(
            "灶合计 35 分钟 · 煮锅 35 分钟" if a == 203 else "灶合计 25 分钟 · 煮锅 30 分钟")
    inspect_order(p, view)
    if (a, b) == (203, 230):
        cold = next(s for s in view["order"] if s["key"] == key(a) and s["index"] == 0)
        assert not cold.get("burner")
        selector = "#task-" + cold["task"]
        write(p, selector)
        expect(p.locator(selector)).to_be_checked()
        for burners, lower in [(1, 35), (2, 20)]:
            tab(p, 0)
            view = settings(p, burners, True, lower)
            tab(p, 2)
            expect(p.locator(".prepLoads")).to_contain_text("煮锅 1 20 分钟")
            expect(p.locator(".prepLoads")).to_contain_text("煮锅 2 15 分钟")
            inspect_order(p, view)
            expect(p.locator(selector)).to_be_checked()
        write(p, selector)
        expect(p.locator(selector)).not_to_be_checked()
    if (a, b) == (135, 230):
        tab(p, 0)
        settings(p, 1, False, 55)
    p.close()


def drill():
    errors = []
    pairs = [(214, 102, "平底锅"), (57, 203, "煮锅"), ("R42", 102, "平底锅"),
             (203, 230, "煮锅"), (135, 230, None), ("R20", 230, "煮锅"), (95, "R51", None)]
    with tempfile.TemporaryDirectory() as tmp, server(Path(tmp)) as (client, port), sync_playwright() as driver:
        browser = driver.chromium.launch(channel="chrome", headless=True)
        for i, (a, b, pan) in enumerate(pairs):
            state = client.get(WEEK).raise_for_status().json()
            if i:
                state = client.post(WEEK, json=dict(action="clear_meal", slot=SLOT, revision=state["revision"],
                                                    confirm_drop=True)).raise_for_status().json()
            client.post(WEEK, json=dict(action="batch", keys=[key(a), key(b)], slot=SLOT,
                                        revision=state["revision"])).raise_for_status()
            v = client.get("/api/prep", params=dict(slot=SLOT)).raise_for_status().json()
            answers = {q["id"]: next(x for x in q["options"] if x in {"鲜湿", "鲜或已解冻"}) for q in v["questions"]}
            if answers:
                client.post("/api/prep", json=dict(slot=SLOT, revision=v["revision"], answers=answers)).raise_for_status()
            for phone in (False, True):
                check(browser, f"http://127.0.0.1:{port}", phone, errors, a, b, pan)
            print(a, b, "desktop + mobile OK", flush=True)
        browser.close()
    assert not errors, errors[:3]
    print("desktop 1440x980 / phone 390x844", len(pairs)*2, "menus OK")


if __name__ == "__main__":
    drill()
