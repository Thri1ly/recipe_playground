"""Reconcile the public facts against a private cache of the original recipe bodies.

The cache is never redistributed. Add --fetch only for permitted live public URLs.
Requires beautifulsoup4. Fail on upstream drift, including markup-only changes in HK.
"""
from collections import defaultdict
from fractions import Fraction
from hashlib import sha256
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
        if code == "j2-14":
            entries.append(entries[-1])  # りんご・キウイフルーツ 各100g
        method = "".join(row[start+len(entries)*2:])
        raw = json.dumps(row, ensure_ascii=False).encode()
    else:
        scripts = re.findall(r"<script[^>]*application/ld\+json[^>]*>(.*?)</script>", data.decode(), re.S)
        card, = [v for script in scripts for doc in [json.loads(script)]
                 for v in doc.get("@graph", [doc]) if "recipeIngredient" in v]
        fields = "author name datePublished recipeIngredient recipeInstructions recipeYield totalTime recipeCuisine"
        raw = json.dumps({p:card.get(p) for p in fields.split()}, ensure_ascii=False, sort_keys=True).encode()
        y = card["recipeYield"]
        portions = "-".join(re.findall(r"\d+", y[-1] if isinstance(y, list) else y))
        assert record["author"] == card["author"]["name"]
        entries = [(f"recipeIngredient {i}", line) for i, line in enumerate(card["recipeIngredient"], 1)
                   if i not in SKIP.get(code, ())]
        method = json.dumps(card["recipeInstructions"], ensure_ascii=False)
        if code in STEP_WATER:
            entries.append(("recipeInstructions（另列操作用水）", method))
    assert sha256(raw).hexdigest() == record["sha256"], (code, "source changed")
    assert portions == record["servings"] and method.strip(), code
    assert len(entries) == record["count"], (code, len(entries), record["count"])
    return entries, sha256(method.encode()).hexdigest()


def run(cache, fetch):
    records = json.loads((ROOT / "records.json").read_bytes())
    lookup = defaultdict(list)
    with (ROOT / "bindings.csv").open(encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            lookup[row["食谱"]].append(row)
    evidence = []
    for key, record in records.items():
        code = record["code"]
        items = lookup[key]
        entries, steps = extract(cache, dict(record, count=len(items)), fetch)
        for (field, original), item in zip(entries, items):
            quantity = item["用量"]
            numbers = amounts(quantity)
            unit = re.search(r"\d([a-zA-Z一-龥]+)$", quantity)[1]
            note = ""
            if code in CUPS and "カップ" in original and unit == "ml":
                numbers = {x / 200 for x in numbers}
                note = "日杯按200毫升折算"
                unit = "日杯"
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
    assert len(evidence) == 1986
    export(ROOT / "anchors.csv", evidence)
    print(len(records), "source digests and yields,", len(evidence), "quantity anchors")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("必须启用断言")
    parser = argparse.ArgumentParser()
    parser.add_argument("cache", type=Path)
    parser.add_argument("--fetch", action="store_true")
    args = parser.parse_args()
    run(args.cache, args.fetch)
