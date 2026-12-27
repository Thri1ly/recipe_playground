"""Exercise the 27 review lines on desktop and mobile with a disposable notebook."""
from pathlib import Path
import tempfile

from playwright.sync_api import expect, sync_playwright

from corpus.verify_family import table
from scripts.bench_ingest import server
from scripts.family_drill import fit
from scripts.family_meals import SLOT, WEEK
from v14.browser_drill import go_week, open_page


def check(browser, base, phone, errors, burners, group):
    p = open_page(browser, base + "/#week", phone, errors=errors)
    go_week(p, SLOT.split("/")[0])
    p.locator(".mealPrep").first.click()
    p.locator("#prepConfig summary").click()
    p.select_option("#prepForm select", str(burners))
    with p.expect_response(lambda r: r.url.endswith("/api/prep") and r.request.method == "POST") as saved:
        p.click("#prepForm button")
    view = saved.value.json()
    assert view["settings"]["burners"] == burners and not view["blocked"] and not view["pending"]
    expect(p.locator(".prepTiming")).to_contain_text("单灶" if burners == 1 else "双灶")
    p.click('.prepTabs [data-phase="4"]')
    actual = {(s["key"], s["index"]+1): s for s in view["order"]}
    for row in group:
        s = actual[row["ID"], int(row["步"])]
        assert s["line"] == int(row["证据行"]) and s["task"]
        assert "、".join(s["devices"]) == row["新排程器具"]
        card = p.locator(".prepCard").filter(has=p.locator(f'#task-{s["task"]}'))
        expect(card).to_contain_text(s["text"])
        caption = card.locator("small").first.inner_text()
        assert row["新阶段"] in caption and caption.rstrip().endswith(row["新排程器具"])
        assert ("灶 " + str(s["burner"]) in caption) if s.get("burner") else ("灶 " not in caption)
        if not s["devices"]:
            assert "锅" not in caption and "烤箱" not in caption
        fit(p, "#prepScroll")
    fit(p, "#sheet")
    fit(p)
    p.close()


def drill():
    rows = table("device_review.csv")
    keys = list(dict.fromkeys(r["ID"] for r in rows))
    errors = []
    with tempfile.TemporaryDirectory() as tmp, server(Path(tmp)) as (client, port), sync_playwright() as driver:
        browser = driver.chromium.launch(channel="chrome", headless=True)
        for i in range(0, len(keys), 4):
            subset = keys[i:i+4]
            group = [r for r in rows if r["ID"] in subset]
            state = client.get(WEEK).raise_for_status().json()
            if i:
                state = client.post(WEEK, json=dict(action="clear_meal", slot=SLOT, revision=state["revision"],
                                                    confirm_drop=True)).raise_for_status().json()
            client.post(WEEK, json=dict(action="batch", keys=subset, slot=SLOT,
                                        revision=state["revision"])).raise_for_status()
            v = client.get("/api/prep", params=dict(slot=SLOT)).raise_for_status().json()
            answers = {q["id"]: next(x for x in q["options"] if x in {"鲜湿", "鲜或已解冻"}) for q in v["questions"]}
            if answers:
                client.post("/api/prep", json=dict(slot=SLOT, revision=v["revision"], answers=answers)).raise_for_status()
            for phone in (False, True):
                check(browser, f"http://127.0.0.1:{port}", phone, errors, 2 if phone else 1, group)
            print("group", i // 4 + 1, "recipes", len(subset), "review steps", len(group), flush=True)
        browser.close()
    assert not errors, errors[:3]
    print("desktop 1440x980 / phone 390x844", len(keys), "recipes", 2 * len(rows), "checks")


if __name__ == "__main__":
    drill()
