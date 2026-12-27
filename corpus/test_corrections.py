"""Independent review cases against the published graph and application projections."""
from collections import Counter
from datetime import date
from hashlib import sha256
import json

import pytest
from rdflib import RDF, URIRef

from v13.catalog import Catalog, R, label
from v13.library import Library, Request
from v13.store import Kitchen, Snapshot
from v14.planner import Planner, Settings
from v14.prep.extract import dishes, durations
from v14.prep.knowledge import knowledge, lookup
from v14.prep.safety import review
from v14.prep.schedule import resources, waits
from v14.shopping import meal_list
from . import C
from .build import METHODS
from .family_build import cooking_methods
from .verify_family import VOLUME, table


@pytest.fixture(scope="module")
def library():
    return Library(Catalog(), Snapshot())


RECORDS = json.loads((VOLUME / "records.json").read_bytes())
KEY = {entry["code"]: key for key, entry in RECORDS.items()}


def meal(lib, code):
    key = KEY[code]
    n = int(RECORDS[key]["servings"].split("-")[0])
    p = Planner(lib, Kitchen(), date(2026, 12, 28), {}, Settings(people=n, modes={"午餐":"single"}))
    pos = "2026-12-28/午餐"
    p.choose(pos, key, "手动选菜")
    week = p.render()
    slot = week["slots"][0]
    assert slot["id"] == pos and slot["valid"]
    dish, = dishes(p, week, slot, "test")
    return dish, meal_list(week, pos, "test")


def test_review_ledger_and_public_identity(library):
    notes, sources = table("corrections.csv"), table("source_review.csv")
    assert Counter(i["优先级"] for i in notes) == {"P1":14, "P2":44}
    assert len({i["原ID"] for i in notes if i["优先级"] == "P1"}) == 13
    assert len(sources) == len(KEY) == 232
    assert Counter(s["来源码"][0] for s in sources) == {"a":146,"o":48,"j":8,"h":30}
    assert Counter(s["中餐口径"] for s in sources) == {
        "中式风格":140, "中餐":45, "其他标注":9, "未按地区推断":38}
    for s in sources:
        key = KEY[s["来源码"]]
        assert s["编号"] == key and s["链接"] == RECORDS[key]["url"]
        assert bool(s["英文可见卡复核"]) == s["来源码"].startswith("o")
        assert s["步骤字段SHA256"] and s["菜名"] == library.rows[key]["title"]
    for i in notes:
        assert i["本版ID"] == KEY[i["本版码"]]
        assert i["原ID"] == "C" + sha256(i["原卡"].encode()).hexdigest()[:12]
        assert i["修订前"] != i["修订后"] and i["处理依据"]
    replacements = {i["原码"]:i["本版码"] for i in notes if i["原ID"] != i["本版ID"]}
    assert replacements == {"h592":"a800948", "a305156":"a804612"}
    assert {"C1d22cd89ca88", "Ce3d5d65e1d38"}.isdisjoint(library.rows)
    assert len(set(library.rows) - set(RECORDS)) == 168
    # Check direct edges even when the name fallback could conceal a stale prep graph.
    profiles, identities, *_ = knowledge()
    graph = library.graph
    expected = {(str(item), label(graph, item)) for item in graph.objects(None, R.refersToIngredient)
                if str(item).startswith(str(C)) and label(graph, item) in profiles}
    actual = {(iri, profile["name"]) for iri, profile in identities.items() if iri.startswith(str(C))}
    assert expected and actual == expected


def test_pork_loin_purchase_and_cooked_ham(library):
    loin = "http://example.org/ontology/recipe/pantry#ib165b45712ec789d"
    for code, grams in {"a220030":200, "a706009":200, "a706032":60, "a700238":50}.items():
        dish, shop = meal(library, code)
        assert "猪外脊" in dish["title"]
        u, = [u for u in dish["uses"] if u["name"] == "猪外脊"]
        assert u["ingredient"] == loin and lookup(u)["group"] == "生肉"
        row, = [r for r in shop["items"] if r["ingredient"] == loin]
        assert (row["name"], row["amount"], row["unit"]) == ("猪外脊", str(grams), "g")
        detail = library.detail(KEY[code], Kitchen(allergens=["猪肉"]))
        food, = [f for f in detail["ingredients"] if f["name"] == "猪外脊"]
        assert "pork loin" in food["aliases"] and "pork tenderloin" not in food["aliases"]
        assert detail["public_conservative"]["status"] == "冲突"
        if code != "a220030":
            assert "薄切" in dish["steps"][0]["text"]
    for code in ("a701304", "a802426", "a010374", "a801865", "a701754"):
        ham, = [i for i in library.batches[KEY[code]][0] if "火腿" in i.name]
        assert "猪外脊火腿" in ham.name and str(ham.item) != loin
        assert (ham.item, RDF.type, R.CompoundIngredient) in library.graph


def test_dip_garnish_and_allergic_households(library):
    key = KEY["o327"]
    dish, shop = meal(library, "o327")
    extras = [u for u in dish["uses"] if u["optional"]]
    assert [u["name"] for u in extras] == ["葱", "生抽", "镇江香醋", "糖", "芝麻油"]
    assert [u["original"] for u in extras] == ["1根", "1汤匙", "0.5茶匙", "0.5茶匙", "1茶匙"]
    assert "微沸1.5至2小时" in dish["steps"][3]["text"]
    assert all(s["text"].startswith("可选") for s in dish["steps"][4:])
    for i, u in enumerate(extras):
        assert "amount" not in u
        assert "可选" in u["reason"]
        if i:
            assert str(library.graph.value(URIRef(u["usage"]), R.role)) == "可选蘸汁"
            assert "可选蘸汁" in u["reason"]
    assert not shop["items"]  # 4–6 people, no automatic scaling
    for allergen in ("葱", "芝麻"):
        d = library.detail(key, Kitchen(allergens=[allergen]))
        assert d["public_conservative"]["status"] == d["personal_override"]["status"] == "冲突"
        assert any("可选" in h for h in d["public_conservative"]["hits"])
    contributions = [c for key in RECORDS for c in library.batches[key][1].get("contributions", ())
                     if c.get("missing") == "可选或替代"]
    assert len(contributions) == 13 and all(not c.get("massG") for c in contributions)
    # Also test optional ingredients in a fixed-size recipe.
    _, fixed = meal(library, "o213")
    assert fixed["items"] and any(r["name"] == "干辣椒" and "可选" in r["reason"] for r in fixed["pending"])


def test_product_sizes_and_rice_volume(library):
    boxes = [i for i in table("source_review.csv") if i["包装"]]
    assert Counter(i["包装"] for i in boxes) == {
        "三至四人装":5, "两人装":2, "100克装":2, "106.5克装":1, "120克装":1, "140克装":1}
    for i in boxes:
        dish, shop = meal(library, i["来源码"])
        u, = [u for u in dish["uses"] if u["name"].endswith("调料") and u["original"] == "1盒"]
        assert u["name"].startswith(i["包装"])
        assert (URIRef(u["ingredient"]), RDF.type, R.CompoundIngredient) in library.graph
        assert any(item["name"] == u["name"] for item in shop["pending"])
        assert bool(i["常规装编号"]) == i["包装"].endswith("克装")
    for code, grain, water in [("a704747", "糯米", "300"), ("a707340", "大米", "360")]:
        _, shop = meal(library, code)
        by_name = {i["name"]:(i["amount"], i["unit"]) for i in shop["items"]}
        assert by_name[grain] == ("360", "ml") and by_name["水"] == (water, "ml")


def test_time_fish_and_unverified_products(library):
    timed = {r["key"] for r in library.recommend(Request(text="", minutes=180), Kitchen())["results"]}
    assert timed
    for code in ("a708686", "o327", "a801563", "a010782", "o632"):
        assert library.rows[KEY[code]]["minutes"] is None and KEY[code] not in timed
    for code in ("j2-29", "h585", "a708286", "a700238"):
        key = KEY[code]
        assert any((u.usage, C.signal, None) in library.graph and
                   "鱼" in map(str, library.graph.objects(u.usage, C.signal)) for u in library.batches[key][0])
        assert library.detail(key, Kitchen(allergens=["鱼"]))["public_conservative"]["status"] == "冲突"
    for code in ("h636", "o281", "a800415", "a702246", "a801845", "a801683"):
        key = KEY[code]
        assert "鱼糜" in RECORDS[key]["note"]
        crab, = [u for u in library.batches[key][0] if "蟹柳" in u.name]
        assert (crab.item, RDF.type, R.CompoundIngredient) in library.graph
        assert library.detail(key, Kitchen(allergens=["鱼"]))["public_conservative"]["unknown"]


def test_method_review_against_steps(library):
    graph = library.graph
    rows = table("method_review.csv")
    assert len(rows) == 60
    for row in rows:
        if not row["本版步"]:
            assert row["原ID"] == "C1d22cd89ca88" and row["原ID"] not in library.rows
            continue
        node = library.steps(R[row["原ID"]])[int(row["本版步"])-1]
        assert str(graph.value(node, R.stepText)) == row["本版步骤"]
        names = {label(graph, x) for x in graph.objects(node, R.usesMethod)}
        assert names == set(row["本版方法"].split("、"))
        assert not set(row["误识别"].replace("微波","")).intersection(names)
        if row["误识别"] == "微波":
            assert "微波" not in names
    for noun, action, expected in [
            ("油面微波动", "微波加热3分钟", "微波"), ("泡打粉过筛", "浸泡15分钟", "泡"),
            ("空气炸锅预热", "炸至酥脆", "炸"), ("防蒸汽", "蒸至熟透", "蒸"),
            ("浇蒸汁", "上汽后大火蒸", "蒸"), ("焯好的菜", "蔬菜焯熟", "焯")]:
        assert expected not in cooking_methods(noun, ["微波炉"], METHODS)
        assert expected in cooking_methods(action, ["微波炉"], METHODS)
    assert next(durations("空气炸锅预热10分钟"))["kind"] == "等待"
    assert not list(waits(dict(steps=[dict(text="泡打粉过筛。")])))


def test_avocado_never_hides_a_raw_wash(library):
    dish, _ = meal(library, "a800948")
    assert not review(dish, {})["overrides"]
    for text in ("洗净牛肉。", "牛油果去皮，洗净生牛肉。", "牛油果去核，虾仁清洗后煮熟。"):
        step = dict(dish["steps"][0], text=text)
        warnings = review(dict(dish, steps=[step]), {})["overrides"]
        assert len(warnings) == 1 and warnings[0]["step"] == step["id"]


def test_heating_devices_and_cold_spots(library):
    counts = Counter()
    for k, r in RECORDS.items():
        dish = library.rows[k]
        for node in library.steps(R[k]):
            text = str(library.graph.value(node, R.stepText))
            methods = {label(library.graph, x) for x in library.graph.objects(node, R.usesMethod)}
            devices = resources(dish, dict(text=text))
            assert ("微波" in methods) == ("微波炉" in devices)
            if "微波" in methods:
                counts[k] += 1
    assert len(counts) == 19 and sum(counts.values()) == 22
    for code in "a800890 a706090 a709603 a708759 a802108 a710000 a701072 a700196".split():
        dish, _ = meal(library, code)
        line, = [s for s in dish["steps"] if "静置" in s["text"]]
        assert all(t in line["text"] for t in ("转动或翻拌", "最厚处", "续热", "熟透"))
        assert "微波炉" in resources(dish, line)
        assert not list(waits(dish))
    dish, _ = meal(library, "o632")
    oil = dish["steps"][3]["text"]
    assert "倒出" not in oil and oil.index("关火") < oil.index("冷却") < oil.index("吸去") < oil.index("再开")
    dish, _ = meal(library, "a220030")
    assert review(dict(dish, steps=[dict(line=3, id="unsafe", text="猪外脊生吃。")]), {})["issues"]
