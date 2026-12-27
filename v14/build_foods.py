"""Rebuild the offline SR Legacy extension. The release archive hash is pinned in v12."""
import csv
from hashlib import sha256
from decimal import Decimal
import io
import json
from pathlib import Path
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
# FDC id, accepted ingredient labels, correspondence or proxy, optional unit:portion IDs.
# Match whole ingredient labels only. This is never a component/allergen mapping.
MAPPING = """174158 水 瓶装饮用水代理 ml:93847
173468 盐 食盐 tsp:92594
171411 食用油/油/植物油 未说明油种用大豆油代理 tbsp:88661
171410 花生油 花生烹调油 tbsp:88658
171029 玉米油 玉米烹调油 tbsp:87809
172336 菜籽油 低芥酸菜籽油代理 tbsp:90374
171016 香油/麻油/芝麻油 芝麻油代理 tbsp:87777
171401 猪油 炼制猪油
174277 酱油/生抽/老抽 普通小麦大豆酱油代理不分浓度 tbsp:94068
174529 蚝油 即用蚝油代理 tbsp:94524
172237 醋/白醋/陈醋/香醋 蒸馏醋代理不含额外糖 tbsp:90136
174536 鸡汤 即用鸡汤代理 cup:94531
169655 糖/白糖/白砂糖/细砂糖/冰糖 白砂糖代理
169698 玉米淀粉/淀粉/生粉 未注明品种用玉米淀粉代理 cup:85370
169761 面粉 普通小麦粉代理
169756 大米 未强化长粒生米代理
169757 米饭/冷饭 无盐熟白饭代理
170931 黑胡椒 黑胡椒粉
170933 白胡椒粉/胡椒粉 白胡椒粉代理
169230 蒜 生蒜瓣 瓣:84480
169231 姜/老姜 鲜姜
170005 小葱/香葱/葱/大葱 鲜葱连叶代理 根:85882,85880
170000 洋葱 鲜洋葱 个:85862,85858
169997 香菜 鲜芫荽叶
169994 韭菜 鲜细香葱代理
169988 芹菜/香芹 生芹菜代理
169979 大白菜/娃娃菜/白菜 生大白菜代理
169975 卷心菜 鲜甘蓝
170390 青菜 鲜小白菜代理
169249 生菜/油麦菜 鲜绿叶莴苣代理
168462 菠菜 生菠菜
170379 西兰花 生西兰花
170427 青椒 生青甜椒代理 个:86629,86626
170108 红椒 生红甜椒代理 个:86067,86065
170497 尖椒/青辣椒 生青辣椒代理 个:86763
170106 小米辣/辣椒 生红辣椒代理
169228 茄子 鲜茄子
168409 黄瓜 生带皮黄瓜代理 根:83050
170457 西红柿 鲜红番茄 个:86689,86685
168451 白萝卜/萝卜 生东方萝卜代理
170393 胡萝卜 生胡萝卜 根:86560,86558
170026 土豆 生土豆 个:85920,85918
170071 山药 生薯蓣代理
169250 莲藕 鲜莲藕
169210 竹笋/冬笋 鲜笋代理
168448 南瓜/小南瓜 生南瓜代理
170069 冬瓜 生冬瓜
168393 苦瓜 生苦瓜
169961 四季豆/豆角 鲜绿菜豆代理
170010 荷兰豆 鲜食荚豌豆 cup:85891,85890
169998 玉米粒/玉米 生甜玉米粒代理 根:85849,85847
170066 荸荠 鲜荸荠 cup:85987
169242 鲜香菇 鲜香菇 朵:84500
169251 蘑菇 鲜白蘑菇代理
169382 金针菇 鲜金针菇
168581 干木耳 干云耳代理
172476 豆腐/白豆腐 普通生豆腐代理
172475 老豆腐/硬豆腐 硬质生豆腐代理
172449 嫩豆腐/内酯豆腐 软豆腐代理
171287 鸡蛋 生全蛋去壳 个:88379,88376
172183 蛋清 生蛋白大号代理 个:90043
172184 蛋黄 生蛋黄大号代理 个:90045
167812 五花肉/带皮五花肉 生猪腹肉代理
168249 瘦肉/里脊肉/猪肉 生猪里脊瘦肉代理
171077 鸡胸肉 去骨去皮生鸡胸
171052 鸡肉 生鸡净肉代理
174030 牛肉/牛肉末/牛里脊 生牛绞肉九瘦一脂代理
172410 鸭肉 去皮生鸭净肉代理
174370 羊肉 生羊绞肉代理
175179 虾仁 生虾净肉
170150 芝麻粒/白芝麻/黑芝麻 干全芝麻代理
170591 熟松子仁 干松仁代理"""


def build(archive, output):
    meta = json.loads((ROOT / "v12/sr.json").read_bytes())
    if sha256(archive.read_bytes()).hexdigest() != meta["sha256"]:
        raise ValueError("SR Legacy 压缩包校验失败")
    mapping = {row.split()[0]: row.split()[1:] for row in MAPPING.splitlines()}
    with zipfile.ZipFile(archive) as z:
        def rows(name):
            path, = [n for n in z.namelist() if n.endswith("/" + name + ".csv")]
            with z.open(path) as f:
                yield from csv.DictReader(io.TextIOWrapper(f, encoding="utf8"))
        foods = {r["fdc_id"]: r["description"] for r in rows("food")}
        nutrients = {(r["fdc_id"], r["nutrient_id"]): r["amount"] for r in rows("food_nutrient")
                     if r["fdc_id"] in mapping and r["nutrient_id"] in meta["columns"]}
        portions = {r["id"]: r for r in rows("food_portion")}
    with output.open("w", encoding="utf-8-sig", newline="") as out:
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(["fdc", "规范名", "依据", "USDA可食部及状态", "kcal", "proteinG", "fatG", "carbG",
                         "份量单位", "份量ID", "克重", "份量说明", "来源"])
        for fid, (labels, note, *unit) in mapping.items():
            name, ids = unit[0].split(":") if unit else ("", "")
            refs = [portions[k] for k in ids.split(",")] if ids else []
            assert all(Decimal(r["amount"]) > 0 and r["fdc_id"] == fid for r in refs)
            values = [nutrients[fid, n] for n in ("1008", "1003", "1004", "1005")]
            assert all(values)
            writer.writerow([fid, labels, note, foods[fid], *values, name, ids,
                             ",".join(str(Decimal(r["gram_weight"])/Decimal(r["amount"])) for r in refs), " / ".join(r["amount"]+" "+r["modifier"]+"="+r["gram_weight"]+"g" for r in refs),
                             f"https://fdc.nal.usda.gov/food-details/{fid}/nutrients"])


if __name__ == "__main__":
    build(Path(sys.argv[1]), Path(sys.argv[2]))
