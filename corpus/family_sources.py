"""Reconcile the public facts against a private cache of the original recipe bodies.

The cache is never redistributed. Add --fetch only for permitted live public URLs.
Requires beautifulsoup4. Fail on upstream drift, including markup-only changes in HK.
"""
from collections import defaultdict
from fractions import Fraction
from hashlib import sha256
from html import unescape
import argparse
import csv
import io
import json
from pathlib import Path
import re
import time
import unicodedata
from urllib.parse import urlsplit
from urllib.request import urlopen

from bs4 import BeautifulSoup
from .collect import export
from . import HERE

ROOT = HERE / "family"
HOSTS = dict(h="restaurant.eatsmart.gov.hk", o="omnivorescookbook.com",
             a="park.ajinomoto.co.jp", j="www.pref.fukui.lg.jp")
SKIP = dict(o20=[2], o680=[4], o375=[10], o411=[7], o291=[7], o230=[10, 11], o630=[10])
STEP_WATER = set("o259 o140 o378 o281 o645 o375 o327 a700037".split())
CUPS = set("a709327 a709170 a709433 a704747 a710568 a709137 a708655 a700274".split())
NUMBER = r"\d+(?:[./]\d+)?"
UNITS = {"g":"grams?|g|克", "ml":"ml|cc|毫升", "汤匙":"tablespoons?|大さじ|湯匙", "茶匙":"teaspoons?|小さじ|茶匙",
         "杯":"cups?|杯", "日杯":"カップ", "磅":"lbs?|pounds?", "盎司":"oz|安士", "kg":"kg", "厘米":"cm",
         "英寸":"”|inch", "港两":"兩|両", "L":"公升"}


def normalize(text):
    text = re.sub(r"(\d)(?=[½¼¾⅛⅓⅔])", r"\1 ", text)
    return unicodedata.normalize("NFKC", text).replace("⁄", "/")


def amounts(text):
    text = normalize(text)
    values = {Fraction(v) for v in re.findall(NUMBER, text)}
    for a, b in re.findall(r"(\d+)(?:・|と| and | )(\d+/\d+)", text):
        values.add(int(a) + Fraction(b))
    return values


PLATFORMS = {"h": "香港衞生署", "j": "福井県", "a": "AJINOMOTO PARK", "o": "Omnivore’s Cookbook"}
CHOICES = {
    "o230": "仅取第一组广式酱汁。第二组非累计用量。",
    "o273": "取未提前浸米做法，沿用原卡加盖煮与焖饭时间。",
    "o327": "取香菇方案。导读说明葱为可选装饰，蘸汁四项仅供另蘸，不进汤。",
    "o281": "用熟咸蛋黄，蟹柳可选。后续焖煮和勾芡必做。",
    "o402": "盐腌后才冲盐。炒熟瓜片必做。",
    "o195": "取干海带分支，执行浸泡与煮熟。",
    "o125": "取普通芹菜、镇江香醋和辣椒油。切法见网页材料第二项的备注。",
    "o154": "葱用于炒香，可留少量葱花装饰，不重复计量。",
    "h1230": "只取第一道洋葱焖猪排的四人份。",
    "a801130": "生菜随炒饭上桌，是否包饭由食用者决定。",
    "a801679": "汁另配。调制量与实际淋用量有别。",
    "a220030": "用猪外脊，未取另加鸡蛋的变式。",
    "a706009": "猪外脊薄切后切丝。",
    "a706032": "猪外脊3片合计60克。",
    "a700238": "猪外脊薄切后切5毫米宽丝。",
    "a701192": "选老酒，未另加清酒。",
    "a800865": "去头带壳虾300克，未叠加去壳虾替代量。",
    "a704574": "选择白菜，未叠加青江菜。",
    "a710568": "选择烤年糕方案。",
}


def grouping(code, card, data, record):
    """Reconcile numbered card positions with visible headings before any omissions."""
    fields = card["recipeIngredient"]
    headings, optional, grouped = {}, set(), {}
    cuisine = card.get("recipeCuisine") or []
    cuisine = [cuisine] if isinstance(cuisine, str) else cuisine
    labels = " / ".join(cuisine)
    if code.startswith("a"):
        method = normalize(" ".join(card["recipeInstructions"]))
        boxes = [line for line in fields if "1箱" in line]
        assert bool(boxes) == ("package" in record)
        if boxes:
            box, = boxes
            page = BeautifulSoup(data, "html.parser")
            link, = [a["href"] for a in page.select("a[href*=cookdo_]")]
            assert link == record["product_url"]
            if "人前" in box:
                assert ("2人前" if record["package"] == "两人装" else "3～4人前") in box
            else:
                assert record["product_variant"] and record["package"].endswith("克装")
        for index, value in enumerate(fields, 1):
            tag = re.match("[A-Z]", normalize(value))
            if tag:
                assert tag[0] in method, (code, tag[0])
                headings.setdefault(tag[0], []).append(index)
            # Package size and alternatives never create extra contributions.
            if re.match("豚ロース", value):
                assert code in {"a220030", "a706009", "a706032", "a700238"}
    else:
        def compact(s):
            return re.sub("[^a-z0-9./]", "", normalize(unescape(s)).lower())

        cursor = 0
        page = BeautifulSoup(data, "html.parser")
        visible = [n.get_text(" ", strip=True) for n in page.select(".wprm-recipe-instruction-text")]
        ordered = [step["text"] for section in card["recipeInstructions"]
                   for step in section.get("itemListElement", [section])]
        assert visible and list(map(compact, visible)) == list(map(compact, ordered)), (code, "step order")
        for number, group in enumerate(page.select(".wprm-recipe-ingredient-group"), 1):
            title = group.select_one(".wprm-recipe-group-name")
            heading = title.get_text(" ", strip=True) if title else "未命名"
            positions = []
            for node in group.select("li.wprm-recipe-ingredient"):
                cursor += 1
                positions.append(cursor)
                text = node.get_text(" ", strip=True)
                original = fields[cursor - 1]
                if (code, cursor) == ("o125", 2):
                    assert compact(text).startswith(compact(original)) and "6 mm" in text
                else:
                    assert compact(text) == compact(original), (code, cursor, "visible order")
                if re.search(r"\boptional\b", text, re.I):
                    optional.add(cursor)
            assert positions
            headings[f"{number} {heading}"] = positions
            if re.search(r"\boptional\b", heading, re.I):
                assert "dipping sauce" in heading.lower(), (code, heading)
                grouped["蘸汁"] = positions
                optional.update(positions)
        assert cursor == len(fields), (code, "missing ingredient headings")
        if code == "o327":
            # The introductory ingredient list makes the card's garnish optional.
            assert any(compact(t.get_text()) == "greenonionoptionalforgarnish" for t in page.select("li"))
            assert "green onion" in fields[6] and "for garnish" in fields[6]
            optional.add(7)
    skipped = set(SKIP.get(code, ()))
    if code == "o230":
        assert skipped == set(next(v for h, v in headings.items() if "Dressing 2" in h))
    else:
        assert skipped <= optional, (code, "omitted required ingredient")
    selected = [i for i in range(1, len(fields) + 1) if i not in skipped]
    groups = {g: [selected.index(i) + 1 for i in positions] for g, positions in grouped.items()}
    if code.startswith("o"):
        assert [i for values in headings.values() for i in values] == list(range(1, len(fields) + 1))
    return labels, headings, groups, [i in optional for i in selected], sorted(optional)


def extract(cache, record, fetch):
    code = record["code"]
    kind = code[0]
    url = record["url"]
    assert re.fullmatch(r"[ahoj]\d+(?:-\d+)?", code)
    assert urlsplit(url).scheme == "https" and urlsplit(url).netloc == HOSTS[kind]
    path = cache / (code[1:].split("-")[0] + ".csv" if kind == "j" else "raw/" + code + ".html")
    if not path.exists() and fetch:
        time.sleep(1)
        with urlopen(url.split("#")[0], timeout=30) as response:
            data = response.read()
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(data)
    data = path.read_bytes()
    labels, headings, groups, optional = "", {}, {}, []
    raw_options, split, step_water = [], 0, 0
    if kind == "h":
        html = BeautifulSoup(data, "html.parser").select_one(".recipePage")
        text = re.sub(r"\s+", "", html.get_text())
        _, rest = re.split("材料|主料", text, maxsplit=1)
        assert record["author"].split(" · ")[0] in text
        portions = re.search(r"(\d+(?:至\d+)?)人[份分]量", text)[1].replace("至", "-")
        ingredients, method = re.split(r"步驟", rest, maxsplit=1)
        # Counts may be followed by a second measure in parentheses.
        material = re.split(r"人[份分]量[）)]", ingredients, maxsplit=1)[-1]
        fields = re.findall(r"\d+(?: \d+/\d+|/\d+|-\d+)?(?:茶匙|湯匙|安士|毫升|公升|[杯克兩両條只隻粒個棵片件塊盒碗朵])"
                            r"(?:\((?:約)?\d+(?:/\d+)?(?:毫升|量杯|[克兩両]|公升)\))?", normalize(material))
        entries = [(f"材料及调味料 {i}", field) for i, field in enumerate(fields, 1)]
        original_count = len(fields)
        raw = data
    elif kind == "j":
        table, i = code[1:].split("-")
        rows = list(csv.reader(io.StringIO(data.decode("cp932"))))
        row = rows[int(i)]
        start = {"2":6, "3":4, "10":2}[table]
        portions = re.search(r"(\d+)人分", rows[0][6] if table == "2" else row[start-1])[1]
        entries = []
        for j in range(start, len(row)-1, 2):
            if not rows[0][j].startswith("材料") or not row[j]:
                break
            entries.append((f"材料・数量 {(j-start)//2+1}", row[j]+row[j+1]))
        original_count = len(entries)
        if code == "j2-14":
            assert "りんご・キウイフルーツ各100g" == entries[-1][1]
            entries.append(entries[-1])
            split = 1
        method = "".join(row[start+original_count*2:])
        raw = json.dumps(row, ensure_ascii=False).encode()
    else:
        scripts = re.findall(r"<script[^>]*application/ld\+json[^>]*>(.*?)</script>", data.decode(), re.S)
        card, = [v for script in scripts for doc in [json.loads(script)]
                 for v in doc.get("@graph", [doc]) if "recipeIngredient" in v]
        labels, headings, groups, optional, raw_options = grouping(code, card, data, record)
        original_count = len(card["recipeIngredient"])
        digest_keys = ("author", "name", "datePublished", "recipeIngredient", "recipeInstructions",
                       "recipeYield", "totalTime", "recipeCuisine")
        raw = json.dumps({p:card.get(p) for p in digest_keys}, ensure_ascii=False, sort_keys=True).encode()
        y = card["recipeYield"]
        portions = "-".join(re.findall(r"\d+", y[-1] if isinstance(y, list) else y))
        assert record["author"] == card["author"]["name"]
        entries = [(f"recipeIngredient {i}", line) for i, line in enumerate(card["recipeIngredient"], 1)
                   if i not in SKIP.get(code, ())]
        method = json.dumps(card["recipeInstructions"], ensure_ascii=False)
        if code in STEP_WATER:
            step_water = 1
            entries.append(("recipeInstructions（另列操作用水）", method))
    assert sha256(raw).hexdigest() == record["sha256"], (code, "source changed")
    assert portions == record["servings"] and method.strip(), code
    counts = dict(原材料条目=original_count, 原可选序号=",".join(map(str, raw_options)),
                  省略数=len(SKIP.get(code, ())), 步骤另列水=step_water, 拆分增加=split, 归并减少=0)
    selected_count = original_count - counts["省略数"] + step_water + split - counts["归并减少"]
    assert len(entries) == selected_count == record["count"], (code, len(entries), record["count"])
    optional += [False] * (len(entries) - len(optional))
    assert record.get("optional_groups", {}) == groups, (code, "optional grouping")
    proof = ""
    if kind == "o":
        steps = sum(len(section.get("itemListElement", [section])) for section in card["recipeInstructions"])
        proof = f"原页缓存，WPRM 可见材料{original_count}项、步骤{steps}项对照 JSON-LD，含分组标题"
        if code == "o125":
            proof += "。芹菜规格另见可见备注"
        if code == "o327":
            proof += "。另核导读装饰及蘸汁分组"
    return entries, sha256(method.encode()).hexdigest(), labels, headings, optional, proof, counts


def run(cache, fetch):
    records = json.loads((ROOT / "records.json").read_bytes())
    lookup = defaultdict(list)
    with (ROOT / "bindings.csv").open(encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            lookup[row["食谱"]].append(row)
    evidence, decisions = [], []
    for key, record in records.items():
        code = record["code"]
        items = lookup[key]
        entries, steps, labels, headings, optional, proof, counts = extract(cache, dict(record, count=len(items)), fetch)
        assert [i["可选或替代"] == "True" for i in items] == optional, (code, "optional mismatch")
        cuisine = ("中式风格" if labels == "中華風" else "中餐" if "Chinese" in labels.split(" / ")
                   else "其他标注" if labels else "未按地区推断")
        if record.get("package"):
            box, = [i for i in items if i["用量"] == "1盒" and i["原词"].endswith("调料")]
            assert box["原词"].startswith(record["package"])
        positions = "；".join(f"{group} " + ",".join(map(str, ix)) for group, ix in headings.items())
        decisions.append(dict(编号=key, 来源码=code, 菜名=record["title"], 来源平台=PLATFORMS[code[0]],
                              上游菜系=labels, 中餐口径=cuisine, 链接=record["url"], 原卡分组及原序号=positions,
                              **counts, 实际投料=len(entries), 可选投料数=sum(optional),
                              省略原序号=",".join(map(str, SKIP.get(code, ()))),
                              可选投料="、".join(i["原词"] for i, flag in zip(items, optional, strict=True) if flag),
                              选项说明=CHOICES.get(code, ""), 包装=record.get("package", ""),
                              商品链接=record.get("product_url", ""), 常规装编号=record.get("product_variant", ""),
                              英文可见卡复核=proof, 步骤字段SHA256=steps))
        for (field, original), item in zip(entries, items):
            quantity = item["用量"]
            numbers = amounts(quantity)
            unit = re.search(r"\d([a-zA-Z一-龥]+)$", quantity)[1]
            note = ""
            if code in CUPS and "カップ" in original and unit == "ml":
                numbers = {x / 200 for x in numbers}
                note = "日杯按200毫升折算"
                unit = "日杯"
            if code in {"a704747", "a707340"} and item["原词"] in {"大米", "糯米"}:
                assert "2合" in normalize(original) and quantity == "360ml"
                numbers = {x / 180 for x in numbers}
                note = "生米按每合180毫升折算，配方水另计"
                unit = "合"
            if code == "o154" and item["原词"] == "姜":
                assert "thumb" in original and quantity == "半个拇指大1块"
                numbers = {Fraction(1, 2)}
                note = "以来源半个拇指大小作尺度"
            assert numbers and numbers <= amounts(original), (code, field, quantity)
            if unit in UNITS:
                assert re.search(UNITS[unit], normalize(original), re.I), (code, field, unit)
            evidence.append(dict(编号=key, 来源码=code, 证据行=item["证据行"], 材料=item["原词"],
                                 量=quantity, 原位置=field, 说明=note,
                                 原字段SHA256=sha256(original.encode()).hexdigest(), 步骤字段SHA256=steps))
    assert len(evidence) == 1978
    assert len(decisions) == 232
    export(ROOT / "anchors.csv", evidence)
    export(ROOT / "source_review.csv", decisions)
    print(len(records), "source digests and yields,", len(evidence), "quantity anchors")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("必须启用断言")
    parser = argparse.ArgumentParser()
    parser.add_argument("cache", type=Path)
    parser.add_argument("--fetch", action="store_true")
    args = parser.parse_args()
    run(args.cache, args.fetch)
