"""Real HTTP + Chrome checks, only against a notebook.ps1 -Demo instance."""
import argparse
from contextlib import closing, contextmanager
import json
from pathlib import Path
from time import perf_counter
import sqlite3

import httpx
from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / ".tools/multi-evidence"
START = "2026-12-28"
PATH = "/api/weeks/" + START


@contextmanager
def chrome():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True)
        print("Chrome", browser.version, flush=True)
        try:
            yield browser
        finally:
            browser.close()


@contextmanager
def managed(port, timeout):
    """Restrict writable drills to the exact local demo process."""
    base = f"http://127.0.0.1:{port}"
    marker = ROOT / f".tools/demo-{port}/server-{port}.json"
    mark = json.loads(marker.read_bytes())
    with httpx.Client(base_url=base, trust_env=False, timeout=timeout) as client:
        session = client.get("/api/session").json()
        if session["pid"] != mark["pid"] or session["port"] != port:
            raise ValueError("Unexpected server")
        client.headers["X-Notebook"] = session["token"]
        with chrome() as browser:
            yield browser, base, client


def shot(page, name, out=OUT, *, idle=True, check="", height=False):
    if idle:
        page.wait_for_load_state("networkidle")
    size = page.evaluate("""([selector,height]) => [innerWidth,document.documentElement.scrollWidth,
        ...(height?[document.documentElement.scrollHeight]:[]),
        ...[...(selector?document.querySelectorAll(selector):[])].filter(e=>e.clientWidth &&
            e.scrollWidth>e.clientWidth+1).map(e=>e.id||e.className)]""", [check,height])
    if check:
        print(name,size)
    assert size[0] == size[1] and len(size)==2+height
    page.screenshot(path=out / (name + ".png"), animations="disabled")


def beef_draft(p):
    p.click("#add")
    p.fill("#raw",(ROOT/"v14/beef.txt").read_text(encoding="utf8"))
    p.click("#parse")
    p.wait_for_selector("#check")


def submit(p, action, *, trial=False, waiting=None, timeout=260000):
    """Use the real two-step dialog. Callers can test expiry or abandon the preview."""
    check, accept, save = ("#trialCheck","#trialAccept","#trialSave") if trial else ("#check","#accept","#save")
    preview = action=="preview"
    if not preview and p.locator(accept).count():
        p.check(accept)
    url = ("/api/lab/" if trial else "/api/")+action
    start = perf_counter()
    with p.expect_response(lambda r:r.url.endswith(url), timeout=timeout) as wait:
        p.click(check if preview else save)
        if preview and waiting:
            expect(p.locator(check)).to_be_disabled()
            expect(p.locator("#elapsed")).to_contain_text("已用 1 秒")
            waiting(p, ("phone-" if p.viewport_size["width"]==390 else "")+url[5:].replace("/","-")+"-wait")
    response=wait.value
    assert response.ok, response.text()[:400]
    data=response.json()
    print(url,round(perf_counter()-start,2),response.status,data.get("checks"),flush=True)
    return data


def kitchen(p, field, term):
    p.click("#kitchen")
    p.fill(field,term)
    p.click("#saveKitchen")


def open_page(browser, url, mobile, *, errors=None, height=980, timeout=30000, event=tuple):
    p = browser.new_page(viewport={"width":390,"height":844} if mobile else {"width":1440,"height":height},
                         is_mobile=mobile, has_touch=mobile, accept_downloads=True)
    p.set_default_timeout(timeout)
    if errors is None:
        p.on("pageerror", lambda e: print("PAGE ERROR", e, flush=True))
    else:
        p.on("pageerror", lambda e: errors.append(str(e)))
        p.on("response", lambda r: errors.append(event((r.status, r.url))) if r.status >= 400 else None)
        p.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    p.goto(url)
    return p


def go_week(p, start):
    path = "/api/weeks/" + start
    p.wait_for_selector(".meal")
    if p.input_value("#monday") != start:
        with p.expect_response(lambda r: r.url.endswith(path)):
            p.fill("#monday", start)
    p.locator("#monday").blur()
    expect(p.locator("#weekCount")).to_contain_text(start)
    expect(p.locator("#week")).to_have_attribute("aria-busy", "false")
    return path


def load(browser, base, mobile=False):
    p = open_page(browser, base + "/#week", mobile)
    go_week(p, START)
    return p


def act(p, selector, path=None, *, post=False):
    def matches(r):
        return (r.url.endswith(path) if path else "/api/weeks/" in r.url) and (not post or r.request.method == "POST")
    with p.expect_response(matches) as wait:
        p.locator(selector).first.click()
    response = wait.value
    assert response.ok, response.text()
    expect(p.locator("#week")).to_have_attribute("aria-busy", "false")
    return response.json()


def choose(p, index, key, *, post=False):
    p.locator(".meal").nth(index).locator('[data-do="pick"]').click()
    p.locator("#filterChoice").fill(key)
    if p.locator("#addBatch").is_visible():
        p.locator(f'[data-pick="{key}"]').click()
        return act(p,"#addBatch",post=post)
    return act(p, f'[data-pick="{key}"]',post=post)


def export(p, name, out=OUT):
    with p.expect_download() as wait:
        p.locator("#export").click()
    content = wait.value.path().read_text("utf-8-sig")
    (out / (name + ".txt")).write_text(content, "utf8", newline="\n")
    return content


def shopping_text(p, w, out, name, mobile):
    if mobile:
        p.click("#showList")
    expect(p.locator(".occurrence")).to_have_count(len(w["pending"]))
    data = export(p, name, out)
    assert data.count("□ ") == len(w["items"]) + len(w["pending"])
    p.locator(".pendingGroup summary").first.click()
    p.locator("#pendingTitle").scroll_into_view_if_needed()
    return data


def lunch(p, key, action="remove"):
    return act(p, f'.meal >> nth=0 >> [data-key="{key}"] [data-do="{action}"]')


def change_dinner(p, week, target):
    if week["slots"][1]["key"] == target:
        return week
    act(p, '.day:first-child .meal:nth-child(2) [data-do="remove"]')
    return choose(p, 1, target)


def before(browser, base, client):
    assert not client.get(PATH).json()["saved"], "Use a new Demo port"
    assert len(client.get("/api/recipes").json()["rows"]) == 54
    assert client.post("/api/kitchen", json={"ingredients":["食盐", "清水","鸡蛋","蒜"]}).is_success
    p = load(browser, base)
    meal = p.locator(".meal").first
    for key in ("R02", "R06", "R22"):
        w = choose(p, 0, key)
        expect(meal.locator(".addDish")).to_have_text("＋ 添加菜品")
    expect(meal.locator(".dish")).to_have_count(3)
    meal.locator(".addDish").click()
    expect(p.locator('[data-pick="R06"]')).to_be_disabled()
    p.locator("#close").click()
    assert w["days"][START]["kcal"] == [275,386.7] and len(w["pending"]) == 9
    p.locator(".groceries summary").filter(has_text="盐 · 已有待核").first.click()
    p.locator(".day").first.evaluate("el=>el.scrollIntoView({block:'center'})")
    shot(p, "three")
    content = export(p, "three")
    assert all(t in content for t in ("R02 L", "R06 L", "R22 L", "9 g", "3050 ml"))
    w = lunch(p, "R06")
    assert [d["key"] for d in w["slots"][0]["dishes"]] == ["R02","R22"]
    assert w["days"][START]["kcal"] == [8.9,13.4] and len(w["pending"]) == 5
    expect(p.locator(".nutrition").first).to_contain_text("4/10")
    content = export(p, "two")
    assert "R06" not in content and all(t in content for t in ("R02 L", "R22 L", "3 g", "3050 ml"))
    p.locator(".nutrition summary").first.click()
    shot(p, "two")
    lunch(p, "R02")
    w = lunch(p, "R22")
    assert not w["items"] and not w["pending"] and not w["days"][START]["total"]
    expect(meal).to_contain_text("尚未安排")
    expect(p.locator("#export")).to_be_disabled()
    assert len(client.get("/api/recipes").json()["rows"]) == 54
    print("3 dishes / duplicate disabled / remove middle + last / export, kcal and coverage updated OK", flush=True)
    p.locator("#people").fill("3")
    w = act(p, "#generate")
    assert len(w["slots"]) == 14 and all(s["valid"] and len(s["dishes"]) == 1 for s in w["slots"])
    lunch(p, w["slots"][0]["key"])
    for key in ("R02","R06","R22"):
        choose(p, 0, key)
    locked = act(p, '[data-do="lock"]')
    original = locked["slots"][1]["key"]
    swapped = act(p, '[data-do="swap"]')
    assert original != swapped["slots"][1]["key"]
    assert any(swapped[k] != locked[k] for k in ("items", "pending"))
    assert swapped["slots"][0] == locked["slots"][0]
    w = act(p, "#generate")
    assert w["slots"][0] == locked["slots"][0]
    assert w["slots"][1:] != swapped["slots"][1:]
    w = change_dinner(p, w, "R22")
    assert any(x["name"] == "水" and x["stock"] and len(x["sources"]) >= 3 for x in w["items"])
    assert w["days"][START]["gaps"] and w["pending"]
    p.locator(".nutrition summary").first.click()
    p.locator(".groceries summary").filter(has_text="水 · 已有待核").first.click()
    p.evaluate("window.scrollTo(0,0)")
    shot(p, "desktop")
    content = export(p, "sample")
    assert all(x in content for x in ["逐项待核","已有待核","午餐","R02 L","晚餐","R22 L","原方","3000 ml"])
    assert not act(p,"#later")["saved"]
    assert act(p,"#earlier") == w
    p.locator("#findLink").click()
    expect(p.locator("#criteria")).to_contain_text("道符合")
    p.locator("#bookLink").click()
    expect(p.locator(".card")).to_have_count(54)
    (OUT/"expected.json").write_text(json.dumps(w), "utf8")
    print("Desktop generation / pick / lock / swap / regenerate / export / switch week / legacy tabs OK")


def after(browser, base, client):
    w = json.loads((OUT/"expected.json").read_text("utf8"))
    assert client.get(PATH).json() == w
    p = load(browser, base, mobile=True)
    expect(p.locator(".meal.fixed")).to_have_count(1)
    expect(p.locator("#people")).to_have_value("3")
    expect(p.locator(".meal.fixed .dish")).to_have_count(3)
    expect(p.locator(".meal.fixed .removeDish")).to_have_count(0)
    act(p, '[data-do="unlock"]')
    lunch(p, "R06")
    choose(p, 0, "R06")
    p.locator(".meal").first.evaluate("el => el.scrollIntoView({block:'center'})")
    shot(p, "mobile")
    swapped = lunch(p, "R22", "swap")
    keys = [d["key"] for d in swapped["slots"][0]["dishes"]]
    assert keys[::2] == ["R02","R06"] and keys[1] not in ("R02","R06","R22")
    act(p, '[data-do="lock"]')
    p.locator("#showList").click()
    p.locator(".groceries summary").filter(has_text="水 · 已有待核").first.click()
    p.locator("#showList").scroll_into_view_if_needed()
    p.evaluate("window.scrollTo(0,document.querySelector('.weekTabs').getBoundingClientRect().top+scrollY-16)")
    shot(p, "mobile-list")
    p.locator("#showDays").click()
    mobile = act(p, '[data-do="swap"]')
    assert mobile["slots"][1]["key"] != "R22"
    change_dinner(p, mobile, "R09")
    kitchen(p,"#kallergens","未核清成分")
    expect(p.locator("#weekCount")).to_contain_text("有效 0/14")
    expect(p.locator(".meal.fixed.conflict")).to_have_count(1)
    assert not client.get(PATH).json()["items"]
    expect(p.locator("#toast")).to_be_hidden(timeout=7000)
    p.locator(".meal.fixed.conflict").first.evaluate("el => el.scrollIntoView({block:'center'})")
    shot(p, "conflict")
    no = act(p, "#generate")
    assert no["slots"][0]["locked"] and not no["items"] and not no["pending"]
    assert all(s["key"] is None for s in no["slots"][1:])
    assert not no["excluded"]["weekday"]["available"]
    act(p, '[data-do="unlock"]')
    for key in keys:
        lunch(p, key)
    expect(p.locator(".meal").first).to_contain_text("尚未安排")
    p.evaluate("window.scrollTo(0,0)")
    shot(p, "empty")
    assert client.post("/api/kitchen",json=w["kitchen"]).is_success
    p.reload()
    expect(p.locator("#weekCount")).to_contain_text("有效")
    go_week(p, START)
    p.locator("#limit").fill("10")
    p.locator("#meals input").first.check()
    limited = act(p,"#generate")
    assert len(limited["slots"]) == 21
    assert all(0 < limited["options"][s["key"]]["minutes"] <= 10 for s in limited["slots"][:15])
    assert not client.post(PATH, json=dict(action="pick", key="R09", slot=START+"/午餐",
                                         revision=limited["revision"])).is_success
    print("Restart / mobile swap + picker / allergy recheck / conflicts / empty / 21 meals / weekday limits OK")


def personal(browser, base, client):
    """Use only after seed_legacy.py. Check the stored rows before and after migration."""
    db = ROOT / f".tools/demo-{client.base_url.port}/notebook.sqlite3"
    def records():
        with closing(sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)) as con:
            return (con.execute("SELECT * FROM recipes").fetchall(),
                    con.execute("SELECT * FROM kitchen").fetchall(),
                    {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")})
    old = records()
    assert old[2] == {"recipes", "kitchen"} and len(old[0]) == len(old[1]) == 1
    key = "U7110103995849df347fa"
    assert old[0][0][0] == key
    p = load(browser, base)
    assert records() == old
    selected = choose(p, 0, key)
    assert selected["slots"][0]["valid"] and not selected["items"]
    assert len(selected["pending"]) == 9 and selected["days"][START]["kcal"] is None
    assert all("份数不确定" in x["reason"] for x in selected["pending"])
    assert selected["kitchen"]["ingredients"] == ["盐", "豆腐"]
    mixed = choose(p, 0, "R02")
    assert len(mixed["slots"][0]["dishes"]) == 2 and mixed["items"]
    restored = lunch(p, "R02")
    assert restored["slots"] == selected["slots"] and restored["pending"] == selected["pending"]
    act(p, '[data-do="lock"]')
    p.locator(".meal details summary").first.click()
    p.locator(".groceries summary").first.click()
    p.evaluate("window.scrollTo(0,0)")
    shot(p, "personal")
    assert client.get(PATH).json()["slots"][0]["locked"]
    new = records()
    assert new[:2] == old[:2] and new[2] == old[2] | {"weeks"}
    print("Archived v1.3 SQLite / personal pick + lock / 9 unresolved / old recipe and kitchen rows unchanged OK")


@contextmanager
def phase_session(out, phases, *, fixed=None, default=None, minimum=1024, timeout=30):
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=phases)
    if fixed is None:
        parser.add_argument("--port", type=int, default=default, required=default is None)
    args = parser.parse_args()
    port = fixed if fixed is not None else args.port
    if port in (8731, 8741, 8742) or not minimum <= port <= 65535:
        raise ValueError("Use a separate demo port")
    out.mkdir(exist_ok=True)
    with managed(port, timeout) as session:
        print(args.phase, flush=True)
        yield args.phase, session


if __name__ == "__main__":
    phases = {"before":before, "after":after, "personal":personal}
    with phase_session(OUT, phases, default=8814) as (phase, session):
        phases[phase](*session)
