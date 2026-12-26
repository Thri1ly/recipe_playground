"""Real Chrome drill for a fresh, explicitly marked --Demo instance only."""
import argparse
import json
import subprocess
import sys
from pathlib import Path
from urllib.request import urlopen

from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / ".tools/browser-evidence"
SAMPLE = ROOT / "skills/recipe-ingest/examples"
URL = "http://127.0.0.1:8732"
DB = ROOT / ".tools/demo-8732"


def cli(*args):
    return json.loads(subprocess.check_output(
        [sys.executable, "-B", "-m", "v13", "--kb", str(DB), *args], cwd=ROOT))


def click(p, name):
    p.get_by_role("button", name=name, exact=True).click()


def shot(p, name):
    assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
    p.screenshot(path=OUT / (name + ".png"), animations="disabled")


def open_page(browser, mobile=False):
    p = browser.new_page(viewport={"width":390,"height":844} if mobile else {"width":1440,"height":980},
                         is_mobile=mobile, has_touch=mobile, device_scale_factor=1)
    p.on("pageerror",lambda e: print("PAGE ERROR",e,flush=True))
    p.goto(URL)
    p.locator(".card").first.wait_for()
    p.wait_for_load_state("networkidle")
    return p


def save(p):
    click(p,"校验并预览")
    p.locator("#save").wait_for(timeout=400000)
    if p.locator("#accept").count():
        p.locator("#accept").check()
    click(p,"确认保存")
    p.locator("#change").wait_for(timeout=400000)
    print("Saved",p.locator("#caption").inner_text(),flush=True)


def run(browser, mode):
    p = open_page(browser)
    if mode == "before":
        assert not cli("list")
        expect(p.locator(".card")).to_have_count(54)
        shot(p,"desktop")
        m = open_page(browser,True)
        shot(m,"mobile")
        m.locator("#search").fill("三文鱼")
        expect(m.locator(".card")).to_have_count(1)
        m.locator(".card").click()
        m.get_by_text("逐行核对原文").click()
        expect(m.locator(".evidence")).to_contain_text("三文鱼 300g")
        m.locator("#close").click()
        click(m,"我的厨房")
        m.locator("#kingredients").fill("盐、姜、水")
        m.locator("#kavoid").fill("花生")
        m.locator("#absent").fill("料酒：花生\n酱油：花生")
        shot(m,"kitchen")
        click(m,"保存厨房档案")
        expect(m.locator("#sheet")).not_to_be_visible()
        m.locator("#search").fill("烤鸡翅")
        m.locator(".card").click()
        expect(m.locator("#content")).to_contain_text("结合自家声明 · 通过")
        shot(m,"override")
        m.locator("#close").click()
        click(m,"我的厨房")
        m.locator("#kavoid").fill("")
        click(m,"保存厨房档案")
        expect(m.locator("#sheet")).not_to_be_visible()
        p.locator("#findLink").click()
        click(p,"想吃鱼且要喝汤")
        p.locator("#emptyAdd").wait_for()
        shot(p,"empty")
        click(p,"＋ 录入食谱")
        click(p,"Skill JSON")
        p.locator("#raw").fill((SAMPLE/"fish.json").read_text("utf8"))
        click(p,"检查并编辑")
        save(p)
        shot(p,"saved")
        assert cli("list")[0]["title"] == "昂刺鱼豆腐汤"
    else:
        assert len(cli("list")) == 1
        for mobile, wish in [(False,"想吃鱼且要喝汤"),(True,"想吃鱼、想喝汤")]:
            page = open_page(browser, mobile)
            page.locator("#findLink").click()
            page.locator("#wish").fill(wish)
            click(page,"找食谱")
            expect(page.locator(".card")).to_have_count(1)
            expect(page.locator(".card")).to_contain_text("昂刺鱼豆腐汤")
            shot(page,"mobile-hit" if mobile else "desktop-hit")
        p.locator("#search").fill("昂刺鱼豆腐汤")
        p.locator(".card").first.click()
        click(p,"修改食谱")
        click(p,"粘贴原文")
        p.locator("#raw").fill((SAMPLE/"paste.txt").read_text("utf8"))
        click(p,"检查并编辑")
        save(p)
        assert cli("list")[0]["title"] == "鲫鱼豆腐汤"
        click(p,"删除")
        click(p,"确认删除")
        expect(p.locator("#sheet")).not_to_be_visible()
        assert not cli("list")
        print("Delete OK")


if __name__ == "__main__":
    mode = argparse.ArgumentParser()
    mode.add_argument("mode",choices=["before","after"])
    opts = mode.parse_args()
    mark = json.loads((DB/"server-8732.json").read_text("utf-8-sig"))
    assert mark["pid"] == json.load(urlopen(URL+"/api/session"))["pid"]
    OUT.mkdir(exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome",headless=True)
        print("Chrome",browser.version,flush=True)
        run(browser,opts.mode)
        browser.close()
