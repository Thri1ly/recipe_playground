"""Offline only. Rebuild stable links, reference cards and validate standalone OWL."""
import csv
import os
import subprocess
import tempfile
from collections import defaultdict
from pathlib import Path
from urllib.parse import quote

from rdflib import Graph, Literal, RDF, OWL, URIRef

import pantry
from v13.catalog import Catalog, R, label, digest
from v13.library import Library
from v13.store import Snapshot
from .knowledge import HERE, K, records

GROUPS = [
    ("鲜蔬", "蒜 姜 葱 小葱 香葱 大葱 小米辣 胡萝卜 西红柿 黄瓜 土豆 香菜 洋葱 青椒 茄子 青菜 大白菜 玉米 菜心 香芹 山药 玉米粒 西兰花 荷兰豆 红椒 芹菜 莴笋 菠菜 花菜 毛豆 南瓜 蒜苔 苦瓜 荸荠",
     "未预洗", "洁净待切", "流水洗", "未标注预洗即食且未清洗", "表面污染", "produce clean"),
    ("生肉", "五花肉 猪肉 排骨 瘦肉 肉末 牛肉 牛肉末 羊肉 牛里脊 里脊肉 肉",
     "鲜冷藏或冷冻", "待熟制", "分板", "未熟制，冷冻时先冷藏解冻", "生汁污染", "clean marinate"),
    ("生禽", "鸡肉 鸡翅 鸡腿 鸡胸肉 鸭肉", "鲜冷藏或冷冻", "待熟制", "分板",
     "未熟制，腌制时保持冷藏", "生汁污染", "clean marinate"),
    ("生水产", "虾 虾仁 海虾 鲤鱼 鲫鱼 鳜鱼 鲈鱼 海鱼 白肉鱼片 三文鱼 罗氏虾",
     "鲜活或冷冻", "待熟制", "分板", "冷冻时冷藏解冻，按包装核实", "生汁污染", "sea clean"),
    ("贝类", "蛏子 蛤蜊 花甲", "净化情况待核", "待熟制", "核实净化", "活双壳贝类", "吐沙不能杀菌", "shell sea"),
    ("菌耳", "干木耳 木耳 湿木耳 鲜木耳 黑木耳 银耳 干银耳 香菇 干香菇",
     "干湿待核", "尽快熟制", "核实泡发", "干制品需按包装核对泡发", "久泡产毒", "soak"),
    ("生蛋", "鸡蛋 蛋清", "未熟", "待熟制", "分器具", "接触生蛋后清洁", "交叉污染", "clean"),
    ("其他", "金针菇 豆腐 嫩豆腐 皮蛋 蘑菇", "包装待核", "分装", "分器具",
     "按包装核实即食或需加热", "交叉污染", "who"),
]
CUTS = "碎 末 段 丝 片 块 丁 条 葱花 拍碎 薄片 细丝 小块 菱形块 粒 蓉 滚刀块".split()


def build():
    lib = Library(Catalog(), Snapshot())
    iris = defaultdict(set)
    for key in lib.rows:
        for u in lib.graph.objects(R[key], R.hasIngredientUsage):
            food = lib.graph.value(u, R.refersToIngredient)
            iris[label(lib.graph, food)].add(food)
    g = Graph()
    g.bind("p", K)
    g.add((URIRef(str(K)[:-1]), RDF.type, OWL.Ontology))
    for cls in ("Handling", "Source", "Cut", "Action", "Food"):
        g.add((K[cls], RDF.type, OWL.Class))
    for left, right in (("Handling","Food"), ("Action","Food"), ("Handling","Source")):
        g.add((K[left], OWL.disjointWith, K[right]))
    for prop in ("name", "group", "initial", "target", "condition", "risk", "url", "scope", "summary"):
        g.add((K[prop], RDF.type, OWL.DatatypeProperty))
    from rdflib import RDFS
    for prop, target in (("ingredient","Food"), ("cites","Source"), ("action","Action")):
        g.add((K[prop], RDF.type, OWL.ObjectProperty))
        g.add((K[prop], RDFS.domain, K.Handling))
        g.add((K[prop], RDFS.range, K[target]))
    for r in records("sources.tsv"):
        g.add((K[r["id"]], RDF.type, K.Source))
        for attr in ("url", "scope", "summary"):
            g.add((K[r["id"]], K[attr], Literal(r[attr])))
    for cut in CUTS:
        g.add((K["cut_" + cut], RDF.type, K.Cut))
        g.add((K["cut_" + cut], K.name, Literal(cut)))
    for group, names, initial, target, action, condition, risk, refs in GROUPS:
        for name in names.split():
            n = K["food_" + name]
            g.add((n, RDF.type, K.Handling))
            g.add((K[action], RDF.type, K.Action))
            g.add((n, K.action, K[action]))
            state = ("干" if name.startswith("干") else "鲜湿" if name.startswith(("鲜", "湿")) else initial)
            for attr, value in dict(name=name, group=group, initial=state, target=target,
                                    condition=condition, risk=risk).items():
                g.add((n, K[attr], Literal(value)))
            for ref in refs.split() + (["ear","earSoak"] if "木耳" in name else []):
                g.add((n, K.cites, K[ref]))
            entry = pantry.lookup(name)
            if entry:
                iris[name].add(URIRef(entry["IRI"]))
            if not iris[name]:
                iris[name].add(K["term_" + name])
            for item in iris[name]:
                g.add((n, K.ingredient, item))
                g.add((item, RDF.type, K.Food))
    ttl = HERE / "handling.ttl"
    ttl.write_text(g.serialize(format="turtle").rstrip()+"\n", encoding="utf8", newline="\n")
    with (HERE / "cards.tsv").open("w", encoding="utf8", newline="") as f:
        out = csv.writer(f, delimiter="\t", lineterminator="\n")
        out.writerow("name title line tip key evidence url".split())
        for r in records("tips.tsv"):
            key, = [k for k, row in lib.rows.items() if row["title"] == r["title"]
                    and r["name"] in {i["name"] for i in row["ingredients"]}]
            src = lib.catalog.records[key]
            evidence = lib.catalog.sources[key][int(r["line"])-1]
            assert evidence
            url = src.get("url") or ("https://github.com/Anduin2017/HowToCook/blob/"
                  "060a7433067336951686c23c9c9c0cf0bc87a32b/" + quote(src["source_path"]) + "#L" + r["line"])
            out.writerow([*r.values(), key, evidence, url])
    jar = Path(os.environ["ROBOT_JAR"])
    assert digest(jar.read_bytes()) == "53cd275c8e4c0dad1fc2c1c34174876795cd7d6b6926e1444adcbb0cb3c7ab26"
    with tempfile.TemporaryDirectory() as tmp:
        for args in (["validate-profile", "--profile", "DL"], ["reason", "--reasoner", "HermiT"]):
            cmd = ["java", "-jar", str(jar), *args, "--input", str(ttl), "--output",
                   str(Path(tmp) / ("check.txt" if args[0] == "validate-profile" else "result.owl"))]
            subprocess.run(cmd, check=True, timeout=180)
            print(*args, "OK")
    print(len(g), "triples", len(set(g.subjects(RDF.type, K.Handling))), "profiles", digest(ttl.read_bytes()))


if __name__ == "__main__":
    build()
