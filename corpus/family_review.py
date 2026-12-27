"""Recompute bilingual title, ingredient, and instruction neighbours offline."""
from itertools import combinations
from pathlib import Path
import re
import json
import unicodedata

from v13.catalog import Catalog, R, label
from v13.library import Library
from v13.store import Snapshot
from v13.risk import canonical
from .collect import export

ROOT = Path(__file__).parent / 'family'

# Only for matching candidates. These are deliberately NOT OWL identity claims.
EQUIVALENTS = (
    "卷心菜 包菜 圆白菜 高丽菜 甘蓝", "番茄 西红柿", "土豆 马铃薯 洋芋", "鸡蛋 鸡蛋液 蛋液",
    "西兰花 西蓝花", "虾 虾仁 小虾仁 去头虾 带壳虾 鲜虾 中虾 海虾", "豌豆苗 豆苗",
    "猪肉 肉片 猪肉片 猪外脊 猪里脊片 猪后腿肉 猪里脊 猪瘦肉 五花肉 瘦肉 猪肉末 肉末 猪肩肉片",
    "鸡肉 鸡腿肉 鸡胸肉 去皮鸡胸肉 鸡肉末 鸡柳 去皮鸡柳 去皮鸡排 去皮鸡肉 鸡丝 鸡丁 鸡片",
    "牛肉 牛肉片 牛腿肉 肥牛片 牛腹肉 牛肩肉片 瘦牛腿肉 瘦牛肉片 牛肉粒 牛肉丝",
    "豆腐 老豆腐 嫩豆腐 即食老豆腐 即食嫩豆腐", "豆芽 黄豆芽", "青菜 小白菜 上海青 青江菜 小松菜",
    "蒜薹 蒜苔", "莲藕 藕片 藕丁", "白萝卜 萝卜", "米饭 热米饭 包装熟米饭",
    "鲜香菇 香菇 干香菇", "白芝麻 熟白芝麻 白芝麻粉", "酱油 老抽 生抽", "葱 葱末 大葱 小葱 葱花 香葱",
    "姜 姜丝 姜末 姜蓉", "蒜 蒜蓉 蒜泥 蒜末", "糖 白糖 白砂糖", "油 植物油 色拉油 芥花籽油 花生油",
    "水 热水 沸水 饮用水 清水", "淀粉 土豆淀粉 马铃薯淀粉 玉米淀粉",
)
WORDS = {k:line.split()[0] for line in EQUIVALENTS for k in line.split()}
SKIP = set("水 油 葱 姜 蒜 酱油 鸡汤粉 盐 糖 醋 芝麻油 清酒 绍兴酒 蚝油 白芝麻 香味调味膏 淀粉 鸡汤 中华味调味粉 胡椒粉".split())


def overlap(a,b):
    return len(a & b) / max(len(a | b), 1)


def review():
    from opencc import OpenCC
    cc = OpenCC('t2s')
    lib = Library(Catalog(), Snapshot())
    batch = json.loads((ROOT / "records.json").read_bytes())
    names, features, nearest = {}, {}, {}
    for key,row in lib.rows.items():
        title = cc.convert(unicodedata.normalize('NFKC',lib.catalog.records[key]['dish']))
        for a in sorted(WORDS, key=len, reverse=True):
            if len(a) > 1:
                title = title.replace(a, WORDS[a])
        title = ''.join(sorted(re.sub(r"[\W\d_]|家常|快手|做法|美味", "", title)))
        if title in names and (key in batch or names[title] in batch):
            raise ValueError((key,title,names[title]))
        names[title] = key
        items = [WORDS.get(i,i) for i in (canonical(x['name']) for x in row["ingredients"] if not x["optional"])]
        text = ''.join(str(lib.graph.value(n, R.stepText)) for n in lib.steps(R[key]))
        main = [i for i in items if i not in SKIP]
        methods = {label(lib.graph, m) for step in lib.steps(R[key]) for m in lib.graph.objects(step, R.usesMethod)}
        techniques = set("焯 拌 蒸 煮 炒 烤 煎 炖 熬 腌 焖 炸 冷藏 微波".split())
        features[key] = (set(items),set(main[:3]),set(title),methods & techniques,
                         {text[i:i+2] for i in range(len(text)-1)},title)
    count=0
    flagged=[]
    for a,b in combinations(features,2):
        if not (a in batch or b in batch):
            continue
        count+=1
        food,main,title,tech,steps = [overlap(x,y) for x,y in zip(features[a][:5],features[b][:5])]
        score = round(.3*food+.2*main+.2*title+.1*tech+.2*steps,4)
        metrics = (score, round(food,3), round(main,3), round(title,3), round(tech,3), round(steps,3))
        if score>=.49 or food>=.72 or title>=.75 or steps>=.35 or (main==1 and tech>=.5):
            flagged.append((a,b,metrics))
        for x,y in ((a,b),(b,a)):
            if x in batch:
                index=x,('本批' if y in batch else '存量')
                nearest[index]=max(nearest.get(index,()),(metrics,y))
    assert count==65772 and len(nearest)==464
    def row(x,y,metrics):
        return dict(编号=x,名称=lib.rows[x]['title'],简体归并字序=features[x][-1],对照库='本批' if y in batch else '存量',
                    近邻编号=y,近邻=lib.rows[y]['title'],主料='、'.join(sorted(features[x][1])),对方主料='、'.join(sorted(features[y][1])),
                    **dict(zip("综合 全料 主料重叠 菜名字集 技法 步骤二元组".split(),metrics)))
    export(ROOT/'neighbors.csv',[row(x,y,m) for (x,_),(m,y) in sorted(nearest.items())])
    for x,y,m in sorted(flagged,key=lambda a:-a[-1][0]):
        print(lib.rows[x]['title'],lib.rows[y]['title'],m)
    print(count,len(nearest),len(flagged))


if __name__ == '__main__':
    review()
