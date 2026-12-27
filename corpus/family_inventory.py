"""Generate a deterministic public ledger. Never read a household snapshot."""
from collections import Counter
from datetime import date
from hashlib import sha256
import json
from urllib.parse import quote

from v13.catalog import Catalog, ROOT, R, label
from v13.library import Library, Request
from v13.store import Kitchen, Snapshot
from v14.lab import Criteria, availability
from v14.planner import Planner, Settings
from v14.shopping import meal_list
from .collect import export
from .verify_family import VOLUME, table

UPSTREAM = "https://github.com/Anduin2017/HowToCook/blob/060a7433067336951686c23c9c9c0cf0bc87a32b/"


def main():
    c = Catalog()
    lib = Library(c, Snapshot())
    profile = Kitchen()
    planner = Planner(lib, profile, date(2026,12,28), {}, Settings())
    old = json.loads((VOLUME.parent/"records.json").read_bytes())
    batch = json.loads((VOLUME/"records.json").read_bytes())
    assert len(c.versions) == 346 and not set(old).intersection(batch)
    for directory, records in [(VOLUME.parent,old), (VOLUME,batch)]:
        lock = json.loads((directory/"lock.json").read_bytes())
        assert {c.versions[k] for k in records} == {lock["recipes.ttl"]}
    photos = {r["编号"]:r for r in table("../previews/index.csv")}
    assert len(photos) == 168 and set(photos) == set(lib.rows) - set(batch)
    assert len(set(r["SHA256"] for r in photos.values())) == 168
    entries = []
    for key, row in lib.rows.items():
        opt = planner.options[key]
        src = c.records[key]
        image = photos.get(key)
        if image:
            assert row["photo"] and row["title"] == image["菜名"]
            path = ROOT/image["文件"]
            assert path.read_bytes()[8:12] == b"WEBP"
            assert sha256(path.read_bytes()).hexdigest() == image["SHA256"]
        else:
            assert not row["photo"]
        dish = lib.graph.value(R[key], R.realizesDish, any=False)
        nutrition = row["nutrition"] or {}
        entries.append(dict(编号=key, 名称=row["title"], 菜品=label(lib.graph,dish),
                            食谱IRI=str(R[key]), 菜品IRI=str(dish),
                            卷="家常卷" if key in batch else "首卷" if key in old else "基图",
                            浏览分类=row["kind"], 形态=row["form"], 确定人数=opt["servings"] or "",
                            总分钟=row["minutes"] or "", 投料=len(row["ingredients"]),
                            步骤=len(lib.steps(R[key])), 已知营养项=nutrition.get("covered",""),
                            配图="插画占位" if not image else "AI 示意" if row["ai_photo"] else "上游",
                            来源=src.get("url") or UPSTREAM+quote(src["source_path"]),
                            来源摘要=src["sha256"], 图版本=lib.versions[key]))
    assert len(entries) == 400 and len({r["菜品IRI"] for r in entries}) == 396
    assert len({r["来源"] for r in entries}) == 400
    print("images", Counter(r["配图"] for r in entries))
    additions = [lib.rows[k] for k in batch]
    print("nutrition", Counter(r["nutrition"]["status"] for r in additions),
          sum(r["nutrition"]["covered"] for r in additions))
    print("forms", Counter(r["浏览分类"] for r in entries))
    for pos, key in zip(planner.positions, ["R07", "R26"]):
        planner.choose(pos, key, "手动选菜")
    w = planner.render()
    print("coverage", w["coverage"], "soups", w["soup_pool"]["total"])
    soy = [i for i in w["items"] if i["name"] == "生抽"]
    assert len({i["ingredient"] for i in soy}) == 2 and all(i["separate"] for i in soy)
    slot = meal_list(w, next(iter(planner.positions)), "test")
    assert "同名配方" in next(i["warning"] for i in slot["items"] if i["name"] == "生抽")
    for text in ("鱼汤", "想吃鱼且要喝汤", "快手菜", "花生过敏 想吃鱼", "对花生过敏"):
        result = lib.recommend(Request(text=text), profile)
        found = {i["key"] for i in result["results"]}
        assert len(found) + sum(result["excluded"].values()) == 400
        if text in ("鱼汤", "想吃鱼且要喝汤"):
            assert {lib.rows[k]["title"] for k in found} == {"昂刺鱼豆腐汤","鲫鱼豆腐汤","宋嫂鱼羹","奶白鱼汤","白菜豆腐鱼头汤"}
        if text == "快手菜":
            assert found == {k for k,r in lib.rows.items() if r["minutes"] and 0 < r["minutes"] <= 20}
        if "过敏" in text:
            assert not found.intersection(batch)
        print(text, len(found))
    lab = availability(lib, profile, Criteria(goal="增甜"))
    assert set(lab) == set(lib.rows)
    print("lab",Counter(lab.values()))
    export(VOLUME/"public.csv",entries)


if __name__ == "__main__":
    main()
