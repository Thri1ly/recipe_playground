"""Offline, deterministic projection of the reviewed, source-keyed register."""
import argparse
import csv
import hashlib
import io
import json
import re
from collections import Counter, defaultdict

from rdflib import Graph, RDF, Literal

from v13.catalog import FULL, FULL_SHA, R, T, digest, label, extension
from . import DATA, TTL, HERE, NS, index, ambiguous, words

# Menu hierarchy is separate from the evidence taxonomy and from potential uses.
FAMILIES = {
    "谷豆与主食": "谷物 面粉与淀粉 面米制品 豆类 豆制品 植物饮品",
    "蔬果菌藻": "根茎 叶菜 瓜果花菜 水果 果汁 菌菇 藻类 坚果种子",
    "畜禽与水产": "牛肉 猪肉 羊肉 禽肉 其他畜肉 其他畜禽原料 腌腊制品 鱼类 虾类 贝类 其他甲壳类 其他水产 水产干货",
    "蛋奶": "蛋 蛋制品 乳品 乳制品 奶酪",
    "油脂与辅料": "动物油脂 植物油 调和油脂 油脂通称 烘焙辅料 饮用水",
    "芳香原料": "葱姜蒜 香草 香辛料 辣椒",
    "调味品与发酵品": "糖与甜味料 盐与增味 混合香料 中式酱料 西式酱料 其他酱料 抹酱与甜酱 酱油与鲜味汁 醋 酒与酒酿 腌渍发酵 调味油 调味辅料 高汤",
}
PARENT = {child: p for p, children in FAMILIES.items() for child in children.split()}
# Single-source ingredient groups only. Never infer composition from a condiment.
KINDS = {"鱼类": "Fish", "虾类": "Shrimp", "贝类": "Shellfish", "牛肉": "Beef",
         "猪肉": "Pork", "禽肉": "Poultry", "谷物": "Grain", "水果": "Fruit",
         "根茎": "Vegetable", "叶菜": "Vegetable", "瓜果花菜": "Vegetable", "葱姜蒜": "Aromatic"}
MATERIAL = set("谷物 豆类 叶菜 根茎 瓜果花菜 水果 菌菇 藻类 坚果种子 香草 辣椒 香辛料 葱姜蒜 牛肉 猪肉 羊肉 禽肉 其他畜肉 其他畜禽原料 鱼类 虾类 贝类 其他甲壳类 其他水产 蛋 乳品 饮用水".split())
CREDIT = "项目整理与中英翻译，繁体含OpenCC转换"
PREAMBLE = f"""@prefix d: <{NS}> .
@prefix r: <{R}> .
@prefix t: <{T}> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .

<{str(NS)[:-1]}> a owl:Ontology ; owl:versionInfo "1.4-directory.1" .
d:Entry a owl:Class .
d:Group a owl:Class .
d:inGroup a owl:ObjectProperty .
d:broader a owl:ObjectProperty .
d:alignedIngredient a owl:ObjectProperty .
r:Ingredient a owl:Class .
r:CompoundIngredient a owl:Class .
r:Assessment a owl:Class .
r:hasAssessment a owl:ObjectProperty .
""" + "".join(f"r:{k} a owl:DatatypeProperty .\n" for k in
              "originStatus target status basis componentListComplete componentBasis".split()) + "".join(
    f"d:{k} a owl:AnnotationProperty .\n" for k in
    "identifier alias source record witness naming material seasoning formulation group labelCandidate checksum license version legacy".split())


def lit(value):
    return Literal(value).n3()


def reviewed():
    with (HERE / "reviewed.tsv").open(encoding="utf8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def build():
    manifest = json.loads((HERE / "sources.json").read_bytes())
    sources = manifest["sources"]
    if digest(FULL.read_bytes()) != FULL_SHA:
        raise ValueError("发布图摘要不符")
    base = Graph().parse(FULL)
    existing = defaultdict(list)
    for i in base.subjects(RDF.type, R.Ingredient):
        existing[label(base, i)].append(i)

    ttl = [PREAMBLE]
    for kind in sorted(set(KINDS.values())):
        ttl.append(f"t:{kind} a owl:Class .")
    for group in [*FAMILIES, *PARENT]:
        parent = f" ; d:broader d:Group{PARENT[group]}" if group in PARENT else ""
        ttl.append(f'd:Group{group} a owl:NamedIndividual, d:Group ; rdfs:label "{group}"@zh{parent} .')
    for key, source in sources.items():
        url = source["url"]
        if not url.startswith("https://") or not re.fullmatch("[0-9a-f]{64}", source["sha256"]):
            raise ValueError(key)
        license_text = manifest["licenses"][source["license"]]
        ttl.append(f'<{url}> a owl:NamedIndividual ; rdfs:label {lit(source["title"])} ; '
                   f'd:version {lit(source["version"])} ; d:checksum {lit(source["sha256"])} ; '
                   f'd:license {lit(license_text)} .')

    rows, ids, keys = [], set(), set()
    for entry in reviewed():
        uid, name, english, aliases, trad, group, cond, mix, src, code, witness, candidate = entry.values()
        if (not re.fullmatch("[0-9a-f]{16}", uid) or uid in ids or (src, code) in keys
                or not all([name, english, code, witness]) or {mix, cond} - {"0", "1"}
                or candidate and not re.fullmatch("FOODON_[0-9]+", candidate)):
            raise ValueError(entry)
        ids.add(uid)
        keys.add((src, code))
        url = sources[src]["url"]
        raw = group in MATERIAL and mix == "0"
        aliases = list(filter(None, (aliases + "|" + trad).split("|")))
        old = sorted(existing.get(name, ()))
        related = [v for alias in aliases for v in existing.get(alias, ())]
        if not old and any((v, RDF.type, R.CompoundIngredient) not in base for v in related):
            raise ValueError("请优先复用旧图原料名 " + name)
        reuse = len(old) == 1 and (old[0], RDF.type, R.CompoundIngredient) not in base
        if reuse and mix == "1":
            raise ValueError("原图身份需复核 " + name)
        node = old[0] if reuse else NS["i" + uid]
        terms = ["owl:NamedIndividual", "d:Entry"]
        facts = [f'd:identifier "i{uid}"', f"rdfs:label {lit(name)}@zh, {lit(english)}@en",
                 f"d:inGroup d:Group{group}", f"d:group {lit(group)}", f"d:source <{url}>", f"d:record {lit(code)}",
                 f"d:witness {lit(witness)}", f"d:naming {lit(CREDIT)}",
                 f"d:seasoning {str(cond == '1').lower()}", f"d:material {str(raw).lower()}",
                 f"d:formulation {str(mix == '1').lower()}"]
        if aliases:
            facts.append("d:alias " + ", ".join(map(lit, aliases)))
        if candidate:
            facts.append(f"d:labelCandidate <http://purl.obolibrary.org/obo/{candidate}>")
        if reuse:
            facts.append("d:legacy true")
        else:
            terms.append("r:Ingredient")
            facts.extend(['r:originStatus "lexical"' if raw else 'r:originStatus "unknown"',
                          f"r:hasAssessment d:a{uid}"])
            ttl.append(f'd:a{uid} a owl:NamedIndividual, r:Assessment ; r:target "composition" ; '
                       'r:status "unknown" ; r:basis "目录仅核名称，配方与忌口成分未核实" .')
            if mix == "1":
                terms.append("r:CompoundIngredient")
                facts.extend(["r:componentListComplete false", 'r:componentBasis "配方因制品而异，未核全"'])
            elif group in KINDS:
                terms.append("t:" + KINDS[group])
        links = related if reuse else old + related
        for other in links:
            ttl.append(f"<{other}> d:alignedIngredient <{node}> .")
        ttl.append(f"<{node}> a " + ", ".join(terms) + " ;\n    " + " ;\n    ".join(facts) + " .")
        row = dict(目录编号="i"+uid, 简中名=name, 英文名=english, 别名="|".join(aliases),
                   分类=PARENT[group]+"/"+group, 基础原料="是" if raw else "否",
                   可调味="是" if cond == "1" else "否", 按制品核配方="是" if mix == "1" else "否",
                   IRI=str(node), 复用旧IRI="是" if reuse else "否", 对齐旧实例数=len(links),
                   来源=src, 记录定位=code, 原始名称或核验词=witness, 来源网址=url,
                   命名说明=CREDIT, FoodOn同标签候选=candidate)
        if any(str(v).lstrip().startswith(("=", "+", "-", "@")) for v in row.values()):
            raise ValueError("不安全的表格内容 " + name)
        rows.append(row)

    terms = index(rows)
    if len(set(r["IRI"] for r in rows)) != len(rows):
        raise ValueError("IRI 重复")
    buf = io.StringIO(newline="")
    out = csv.DictWriter(buf, fieldnames=list(rows[0]), lineterminator="\n")
    out.writeheader()
    out.writerows(rows)
    def selected(k):
        return {r["IRI"] for r in rows if r[k] == "是"}
    raw, cond, old, mix = map(selected, ("基础原料", "可调味", "复用旧IRI", "按制品核配方"))
    legacy = set(existing)
    taxonomy = set(map(str, extension().objects(None, T["term"])))
    fresh = [r for r in rows if set(words(r)).isdisjoint(legacy | taxonomy)]
    stats = dict(total=len(rows), seasoning=len(cond), material=len(raw), both=len(raw & cond),
                 reuse=len(old), net=len(rows)-len(old), legacy_links=sum(r["对齐旧实例数"] for r in rows),
                 new_vocabulary=len(fresh), new_seasoning=sum(r["可调味"] == "是" for r in fresh),
                 legacy_names=sum(not set(words(r)).isdisjoint(legacy) for r in rows),
                 formulation=len(mix), direct=len(rows)-len(mix), spellings=len(terms),
                 review=len(ambiguous()), by_source=Counter(r["来源"] for r in rows),
                 foodon_candidates=sum(bool(r["FoodOn同标签候选"]) for r in rows),
                 categories=Counter(r["分类"] for r in rows))
    return {DATA:buf.getvalue().encode("utf-8-sig"), TTL:("\n".join(ttl)+"\n").encode(),
            HERE/"counts.json":(json.dumps(stats, ensure_ascii=False, indent=2, sort_keys=True)+"\n").encode()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    for path, data in build().items():
        if not args.check:
            path.write_bytes(data)
        elif path.read_bytes() != data:
            raise ValueError(f"构建不一致 {path}")
        print(path.name, len(data), hashlib.sha256(data).hexdigest())


if __name__ == "__main__":
    main()
