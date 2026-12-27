"""Second review. Assert the source arithmetic separately from the graph projection."""
from collections import Counter, defaultdict
import json
import re

import pytest

from scripts.family_devices import replay, simulate
from v13.catalog import Catalog, R
from v13.library import Library
from v13.store import Snapshot
from v14.prep.schedule import interleave, prepare_nodes, resources, timing, topology
from .build import METHODS
from .family_build import cooking_methods
from .test_corrections import meal
from .verify_family import VOLUME, table

RECORDS = json.loads((VOLUME / "records.json").read_bytes())
KEYS = list(RECORDS)


@pytest.fixture(scope="module")
def library():
    return Library(Catalog(), Snapshot())


def numbers(raw):
    return [int(s) for s in raw.split(",") if s]


def test_card_positions_against_anchors_and_graph(library):
    anchors = defaultdict(list)
    for row in table("anchors.csv"):
        anchors[row["编号"]].append(row)
    totals, english, steps = defaultdict(Counter), {}, 0
    for card in table("source_review.csv"):
        key, code = card["编号"], card["来源码"]
        entries = anchors.pop(key)
        size, omitted, water, split, merge, count, options = (
            int(card[k]) for k in "原材料条目 省略数 步骤另列水 拆分增加 归并减少 实际投料 可选投料数".split())
        skipped = numbers(card["省略原序号"])
        optional = numbers(card["原可选序号"])
        positions = list(range(1, size + 1))
        assert sorted(set(skipped)) == skipped and len(skipped) == omitted
        assert sorted(set(optional)) == optional and set(skipped + optional) <= set(positions)
        assert count == size - omitted + water + split - merge == len(entries)
        assert {x["步骤字段SHA256"] for x in entries} == {card["步骤字段SHA256"]}
        if code.startswith("o"):
            # The numbered, named groups and the generated proof are different fields.
            groups = card["原卡分组及原序号"].split("；")
            assert [i for g in groups for i in numbers(g.rsplit(" ", 1)[1])] == positions
            proof = re.search(r"可见材料(\d+)项、步骤(\d+)项", card["英文可见卡复核"])
            assert int(proof[1]) == size
            steps += int(proof[2])
            english[code] = size
            if code == "o230":
                assert skipped == [10, 11] and "Dressing 2" in groups[-1]
            else:
                assert set(skipped) <= set(optional)
        else:
            assert not card["英文可见卡复核"]
        selected = [i for i in positions if i not in skipped]
        if split:
            assert (code, split, size) == ("j2-14", 1, 2)
            selected.append(2)
        assert not merge
        prefix = {"j": "材料・数量", "h": "材料及调味料"}.get(code[0], "recipeIngredient")
        assert [r["原位置"] for r in entries] == (
            [f"{prefix} {i}" for i in selected] + ["recipeInstructions（另列操作用水）"] * water)
        uses = sorted(library.batches[key][0], key=lambda u: u.line)
        assert len(uses) == count == len(list(library.graph.objects(R[key], R.hasIngredientUsage)))
        flags = [i in optional for i in selected] + [False] * water
        assert sum(flags) == options
        assert "、".join(x["材料"] for x, f in zip(entries, flags, strict=True) if f) == card["可选投料"]
        for use, entry, flag in zip(uses, entries, flags, strict=True):
            assert use.line == int(entry["证据行"]) and use.optional == flag
        totals[code[0]].update(raw=size, omitted=omitted, water=water, split=split, uses=count, options=options)
    assert not anchors
    assert (len(english), min(english.values()), max(english.values()), steps) == (48, 3, 19, 238)
    assert (english["o68"], english["o327"], english["o230"]) == (3, 11, 11)
    assert totals == {"o": Counter(raw=462, omitted=8, water=7, uses=461, options=13),
                      "j": Counter(raw=44, split=1, uses=45), "h": Counter(raw=253, uses=253),
                      "a": Counter(raw=1218, water=1, uses=1219)}


def test_all_steps_and_review_rows(library):
    actual = [{k: str(v) for k, v in r.items()} for r in replay(library)]
    assert actual == table("schedule.csv")
    by_step = {(row["编号"], row["步"]): row for row in actual}
    assert len(by_step) == 1451
    family = [r for r in actual if r["编号"] in KEYS]
    assert len(family) == 750 and {r["状态"] for r in family} == {"可排"}
    for r in family:
        devices = set(r["排程器具"].split("、")) - {""}
        assert devices - {"通用灶", "另锅待核"} <= set(r["详情器具"].split("、"))
        if re.search("汆|炒|蒸|焯|煸|烤|炸|煮|焖|炖|烫|微波", r["方法"]):
            assert devices and devices != {"冰箱"}
        if "微波" in r["方法"]:
            assert devices == {"微波炉"}
    audit = table("device_review.csv")
    assert len(audit) == len({(d["ID"], d["步"]) for d in audit}) == 27
    for row in audit:
        assert row["ID"] == KEYS[int(row["行"])-1]
        assert RECORDS[row["ID"]]["url"] == row["来源"]
        step = by_step[row["ID"], row["步"]]
        assert step["证据行"] == row["证据行"]
        assert all(step[col[1:]] == val for col, val in row.items() if col.startswith("新"))
    assert by_step["R31", "6"]["排程器具"] == "微波炉"
    assert by_step["R32", "8"]["排程器具"] == "蒸箱"
    assert by_step["R47", "3"]["排程器具"] == "电锅"
    for step in ("1", "2"):
        cold = by_step["R42", step]
        assert (cold["排程器具"], cold["阶段"], cold["单灶"]) == ("平底锅", "洗切分装", "")
    assert by_step["R42", "5"]["双灶"] == "2"
    assert by_step["C3a4b1f2e6d2d", "4"]["单灶"] == "1"
    for key in ("C44c3bb871eba", "Cf5276d1d6821"):
        assert by_step[key, "3"]["排程器具"] == "电饼铛"


def test_specification_and_real_roasting(library):
    dish, shop = meal(library, "a702903")
    first = dish["steps"][0]
    assert "烧烤用牛腿肉片切1厘米" in first["text"]
    assert cooking_methods(first["text"], ["平底锅"], METHODS) == ["切"]
    assert "烤" in cooking_methods("烧烤用肉片入烤箱烤熟", ["烤箱"], METHODS)
    assert any(u["name"] == "牛腿肉" and u["original"] == "200g" for u in dish["uses"])
    assert any(u["name"] == "牛腿肉" and u["amount"] == "200" and u["unit"] == "g" for u in shop["items"])
    view = simulate([dish], 2)
    assert [s.get("burner") for s in view["order"]] == [None, None, 1, 1, 1]
    assert view["order"][0]["phase"] == 1
    for text in ("烧烤用牛腿肉片切条", "火龙果切丁", "茄子切滚刀块", "铺在盘中", "拌烧烤酱", "油面微波动"):
        assert not resources(dish, {"text": text})
    assert resources(dish, {"text": "滚刀块下锅炒熟"}) == ["通用灶", "平底锅"]
    assert resources(dish, {"text": "热锅铺入面条"}) == ["通用灶", "平底锅"]


def test_equipment_and_timed_clauses(library):
    def read(n):
        dish, _ = meal(library, RECORDS[KEYS[n-1]]["code"])
        view = simulate([dish], 1)
        assert not view["pending"] and not view["blocked"]
        return view

    for n, j, gear in [
            (4, 3, "蒸柜、搅拌机、通用灶、炒锅"), (7, 2, "通用灶、煮锅"),
            (29, 1, "三明治机"), (29, 3, "三明治机"), (31, 3, "通用灶、煮锅"),
            (32, 1, "通用灶、煮锅"), (35, 1, "通用灶、煮锅"), (35, 2, "通用灶、煮锅"),
            (103, 3, "通用灶、汤锅"), (134, 2, "通用灶、带盖平底锅"), (135, 4, "通用灶、蒸锅"),
            (148, 3, "通用灶、蒸锅"), (148, 4, "通用灶、小锅"), (195, 4, "通用灶、煮锅"),
            (167, 2, "通用灶、另锅待核"), (213, 3, "通用灶、汤锅"), (213, 4, "通用灶、煮锅")]:
        step = read(n)["order"][j-1]
        assert step["devices"] == gear.split("、") and step["phase"] == 2
    for n, loads, stove in [(10, {"搅拌机": 0, "炒锅": 0, "蒸锅": 480, "煮锅": 600}, 1080),
                            (83, {"烤箱": 2400}, 0), (227, {"烤箱": 7680}, 0), (228, {"烤箱": 300}, 0),
                            (29, {"三明治机": 180, "炒锅": 0}, 0), (135, {"蒸锅": 2400}, 2400),
                            (125, {"微波炉": 480}, 0), (81, {"空气炸锅": 1080}, 0)]:
        clock = read(n)["time"]
        assert (clock["device_load_seconds"], clock["stove_load_seconds"]) == (loads, stove)
    ribs = read(227)
    assert [w["line"] for w in ribs["waits"]] == [ribs["order"][0]["line"]]
    assert ribs["order"][-1]["durations"][0]["kind"] == "等待"
    assert ribs["time"]["elapsed_lower_seconds"] == 8280
    assert [d["conditional"] for d in read(228)["order"][-1]["durations"]] == [False, True, True]
    for n in (33, 80, 149, 150, 181, 189, 201, 227):
        plan, = library.rows[KEYS[n-1]]["plans"]
        assert not plan["complete"] and "冰箱" in plan["names"]
    optional = read(48)
    assert optional["waits"][0]["conditional"]
    assert not optional["order"][-1]["devices"] and optional["time"]["elapsed_lower_seconds"] < 1800


def test_independent_appliances_and_burner_contention():
    def sequence(burners, host, task):
        dishes = []
        for i, (text, vessel) in enumerate((host, task)):
            s = dict(key=i, id=str(i), index=0, line=1, text=text, after=[], parallel=[])
            dishes.append(dict(plans=[{"names": [vessel]}], steps=[s]))
        ordered = list(topology(prepare_nodes(dishes, {})))
        windows, conflicts = interleave(ordered, burners)
        return ordered, windows, conflicts, timing(ordered, burners, None)

    steam = "蒸10分钟", "蒸锅"
    soup = "煮4分钟", "汤锅"
    roast = "再烤8分钟", "烤箱"
    for burners in (1, 2):
        order, windows, conflicts, clock = sequence(burners, steam, soup)
        assert bool(windows) == (burners == 2) and bool(conflicts) == (burners == 1)
        assert [s["burner"] for s in order] == [1, burners]
        assert clock["stove_load_seconds"] == 840
        assert clock["elapsed_lower_seconds"] == (840 if burners == 1 else 600)
        for a, b in [(steam, steam), (roast, roast), (("煮5分钟", "平底锅"), ("煮2分钟", "带盖平底锅")),
                     (steam, ("锅中煮4分钟", "锅"))]:
            _, windows, conflicts, _ = sequence(burners, a, b)
            assert conflicts and not windows
        order, windows, conflicts, clock = sequence(burners, roast, steam)
        assert len(windows) == 1 and not conflicts
        assert "burner" not in order[0] and order[1]["burner"] == 1
        assert clock["device_load_seconds"] == {"烤箱": 480, "蒸锅": 600}
        assert clock["stove_load_seconds"] == 600
        assert not sequence(burners, ("上火烤8分钟，守看防焦", "烤箱"), steam)[1]


def test_real_steam_boiling_and_oven_pairs(library):
    def pair(first, second, burners):
        group = [meal(library, RECORDS[KEYS[n-1]]["code"])[0] for n in (first, second)]
        result = simulate(group, burners)
        assert not result["blocked"] and not result["pending"] and all(s["task"] for s in result["order"])
        lookup = {s["id"]: (KEYS.index(s["key"])+1, s["index"]+1) for s in result["order"]}
        return result, [(lookup[w["host"]], lookup[w["task"]]) for w in result["opportunities"]]

    for burners in (1, 2):
        soup, windows = pair(135, 230, burners)
        assert windows == ([] if burners == 1 else [((135, 4), (230, 2))])
        assert soup["time"]["stove_load_seconds"] == 3300
        assert soup["time"]["elapsed_lower_seconds"] == (3300 if burners == 1 else 2400)
        assert next(s for s in soup["order"] if s["key"] == KEYS[229] and s["index"] == 1)["burner"] == burners
        ovens, windows = pair(83, 227, burners)
        assert not windows and ovens["time"]["device_load_seconds"] == {"烤箱": 10080}
        assert not ovens["time"]["stove_load_seconds"]
        mixed, windows = pair(135, 227, burners)
        assert windows == [((135, 4), (227, 2))]
        assert mixed["time"]["device_load_seconds"] == {"蒸锅": 2400, "烤箱": 7680}
        assert mixed["time"]["stove_load_seconds"] == 2400
        assert not any("burner" in s for s in mixed["order"] if s["key"] == KEYS[226])
