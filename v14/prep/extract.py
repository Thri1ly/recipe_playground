"""Read original lines, directed edges and meal-local usage contributions."""
from collections import defaultdict
from itertools import combinations
import json
import re

from rdflib import URIRef

from v13.catalog import P, R, digest
from v13.library import line
from v13.food import action_text
from v14.shopping import meal_list
from .knowledge import knowledge, lookup


def token(*parts):
    return digest(json.dumps(parts, sort_keys=True, ensure_ascii=False))


def dishes(planner, week, slot, revision):
    lib = planner.lib
    g = lib.graph
    rows = meal_list(week, slot["id"], revision)
    portions = defaultdict(list)
    for item in rows["items"] + rows["pending"]:
        for src in item.get("sources") or [item["source"]]:
            portion = {a: b for a, b in item.items() if a not in ("id", "sources", "source", "amount")}
            portion.update(src, optional=bool(g.value(URIRef(src["usage"]), R.isOptional)),
                           stock_note="已有待核数量和配方" if item["stock"] else "未计库存")
            if src.get("amount"):
                portion["unit"] = item["unit"]
                portion["original_unit"] = src["unit"]
            portions[src["key"]].append(portion)
    picks = planner.picks.get(slot["id"], {}).get("dishes", [])
    for choice, pick in zip(slot["dishes"], picks):
        if not choice["valid"]:
            continue
        key = choice["key"]
        row = lib.rows[key]
        rec = P[key] if row["private"] else R[key]
        raw = lib.lines(key)
        nodes = lib.steps(rec)
        parents = defaultdict(list)
        for n in nodes:
            for child in g.objects(n, R.directlyPrecedes):
                if child not in nodes:
                    raise ValueError("步骤依赖跨菜，请核对食谱")
                parents[child].append(str(n))
        steps = []
        last = 0
        for index, node in enumerate(nodes):
            ln = line(g, node, R.stepEvidence)
            note = [(i+1, raw[i]) for i in range(last, ln-1) if "并行" in raw[i]]
            deps = parents.get(node, [])
            if not parents and index:
                deps = [str(nodes[index-1])]
            steps.append(dict(id=str(node), key=key, title=row["title"], line=ln, index=index,
                              text=str(g.value(node, R.stepText)), after=deps,
                              parallel=note, order="directlyPrecedes" if any(parents.values()) else "stepIndex"))
            last = ln
        uses = sorted(portions[key], key=lambda p: (p["line"], p["usage"]))
        for u in uses:
            u["evidence"] = raw[u["line"]-1]
            u["binding"] = token(slot["id"], key, pick["version"], pick.get("instance"),
                                 u["usage"], u["ingredient"], u["evidence"], u["scale_factor"])
        yield dict(key=key, title=row["title"], form=row["form"], plans=row["plans"],
                   private=row["private"], minutes=row["minutes"], estimate=row["estimate"],
                   steps=steps, uses=uses, scale=choice["scale_basis"])


NUMBER = r"(?:\d{1,6}(?:\.\d+)?|半|一|两|二|三|四|五|六|七|八|九|十)"
TIME = re.compile(rf"(?<![\d.一二三四五六七八九十])({NUMBER})(?:[-–~至到]({NUMBER}))?(个?小时|分钟|秒钟?|刻钟)")
WAIT = re.compile(r"泡发?|浸泡?|静置|腌[制渍]?|解冻|冷藏|醒[面发]?|发酵|吐沙")
HEAT = re.compile(r"锅|火|煎|炒|焖|炖|沸|烧|蒸|煮|炸|焯|烤|加热|热油|滚|烫|汆|煸|爆香|勾芡|收汁|熬|烙|热(?:橄榄|植物|花生|芝麻|芥花籽)油")
CN = dict(zip("半一两二三四五六七八九十", [.5, 1, 2, *range(2, 11)]))


def durations(text):
    clean = re.sub(r"[\s*]", "", text)
    alt = bool(re.search(r"也可改|或[^，。]*\d+(?:分钟|秒)|若时间充裕|分钟/", clean))
    prev, last = 0, None
    for match in TIME.finditer(clean):
        a, b, unit = match.groups()
        factor = 3600 if "小时" in unit else 900 if "刻" in unit else 60 if unit == "分钟" else 1
        lo, hi = [float(CN.get(n, n)) * factor for n in (a, b or a)]
        prefix = clean[prev:match.start()]
        clause = re.split("[，。、；（）,]", prefix)[-1]
        prev = match.end()
        operation = action_text(clause)
        lead = WAIT.search(operation)
        kind = ("提前" if lead else "动手" if re.search("炒|搅打|翻拌|搅拌|揉|按压|转动烤", operation)
                else "看火" if re.search("热油|下油|油温|煎|炸|焯|汆|开大火后", operation)
                or re.match("让油温|后下油", clean[match.end():])
                else "等待" if re.search("炖|蒸|沸|预热|烤|关火|焖|小火|中火|大火|煮|滚|等待|加压|继续加热|微波|瓦(?:热|加热)", operation)
                else "未分类")
        uncertain = bool(alt or re.search("可选|约|通常|不超过|最多|或者|可加|可多|可再|可续|可冷藏|末$|最后$", clause) or
                         hi < lo or lo <= 0 or not clause or re.search(r"\d、$", clean[:match.start()]))
        # An interval between stirs and a restatement of the previous
        # endpoint are not extra work. Keep the original expressions visible.
        if re.search(r"每(?:隔)?$", clause):
            kind = "间隔"
        elif last == (lo, hi) and not clause and re.match("之?后|时关火", clean[match.end():]):
            kind = "时点"
        if re.search(r"(?:如果|若|如|尚|仍)?(?:没|未|不够)熟[^。；]*?(?:加热|续热|再热)", prefix):
            uncertain = True
        last = lo, hi
        switches = re.findall("关火|熄火|离火|停火|关闭火源|开火|加热|复火|复热|再煮|再炒|[大中小]火", clean[:match.start()])
        off_heat = bool(switches and switches[-1] in {"关火", "熄火", "离火", "停火", "关闭火源"})
        yield dict(raw=match.group(), clause=clause, low=lo, high=hi, kind=kind, off_heat=off_heat,
                   action=lead.group() if lead else "", conditional=uncertain)


def cut_matches(patterns, text):
    # Prefer explicit object + verb. A reversed "切片蒜" can otherwise take
    # the previous ingredient's verb in "姜切片蒜剁碎". A nested "蒜拍碎"
    # in "蒜拍碎切末" likewise belongs to one continuous transformation.
    accepted = []
    for pattern in patterns:
        for match in pattern.finditer(text):
            if any(m.start() < match.end() and match.start() < m.end() for m in accepted):
                continue
            accepted.append(match)
            yield ("拍碎" if match[0].endswith("拍碎") else next(c for c in match.groups() if c))


def actions(dish):
    """Conservative lexical spans. Do not infer cuts from the recipe title."""
    cuts = "|".join(sorted(knowledge()[2], key=lambda s: (-len(s), s)))
    for u in dish["uses"]:
        k = lookup(u)
        if not k or k["group"] not in ("鲜蔬", "其他", "生肉", "生禽", "生水产"):
            continue
        name = u["name"]
        term = re.escape(name)
        if name == "蒜":
            term = r"(?:大蒜|蒜头|蒜)(?!苔|苗|蓉酱)"
        if name == "葱":
            term = r"(?<![洋大小香])葱"
        if name in ("红椒","红辣椒") and sum(a["name"] in ("红椒","红辣椒") for a in dish["uses"]) == 1:
            term = "红辣?椒"
        # A single trailing verb may govern several listed objects. Stop at other verbs.
        siblings = [re.escape(v["name"]) for v in dish["uses"] if v["name"] != name]
        if any(v["name"] in ("红辣椒","红椒") for v in dish["uses"]):
            siblings.append("红辣?椒")
        sibling = "|".join(siblings) or "(?!)"
        listed = rf"{term}(?:取外层|去籽|去皮)?(?:[与和、](?:去籽|去皮)?(?:{sibling}))+切成?({cuts})"
        patterns = [re.compile(rf"{term}(?:去皮|拍碎|洗净|洗|去蒂|，)*(?:切成?|剁|拍)(?:长|短|蒜)?({cuts})"),
                    re.compile(listed),
                    re.compile(rf"(?:切|剁)({cuts}){term}|切{term}({cuts})|{term}(拍碎|末|蓉)")]
        for step in dish["steps"]:
            text = re.sub(r"[\s*]", "", step["text"])
            found = next((m for p in patterns if (m := p.search(text))), None)
            if not found:
                continue
            cut = "拍碎" if found[0].endswith("拍碎") else next(c for c in found.groups() if c)
            # A second shape or a split portion may refer to a different use of
            # the same ingredient. Keep the entire original step in that case.
            shapes = {shape for s in dish["steps"]
                      for shape in cut_matches(patterns, re.sub(r"[\s*]", "", s["text"]))}
            divided = re.search(r"切(?:成)?(?:薄|细|粗)?(?:片|丝|丁|段|块|末|圈)[和与、或再转](?:切)?(?:薄|细|粗)?(?:片|丝|丁|段|块|末|圈)|分[成作]?[两二三四]|余下|其余|另取|剩下|半份|一半", text)
            previous = "".join(s["text"] for s in dish["steps"][:step["index"]])
            cold = dish["form"] == "凉拌" or re.search("调汁|蘸料|蘸汁|生吃|即食|凉拌", text) or step["parallel"]
            hygiene = ("即食" if cold else "待加热") if k["group"] == "鲜蔬" else k["group"]
            independent = not step["after"] and not re.search(r"煮熟|焯|蒸熟|炒熟|泡发|待凉|腌|熟后|切好|冷却|煮后|再切|炸|出锅|先煮|煎|炒香", text[:found.start()])
            # Cold sauce aromatics can be portioned independently of the other ingredient being cooked.
            if cold and name in ("蒜", "葱", "小葱", "小米辣") and re.search("调汁|蘸料|酱油", text):
                independent = not re.search(term, previous + text[:found.start()]) and not re.search(
                    r"熟|腌|焯|炸|出锅|煮后|之后|再切|冷却|泡发|蒸", text)
            # Negative evidence wins: no moving a cooked component or splitting a dependent transformation.
            if (len(shapes) > 1 or divided or re.search("熟|冷却|晾凉|之后|煎|炸|蒸|炒|腌|过水|焯", text[:found.start()])
                    or re.search(term, previous) or re.search("分两|一部分|另一半|留一半|取一半", text)
                    or sum(v["name"] == name for v in dish["uses"]) != 1):
                independent = False
            yield dict(name=name, cut=cut, group=hygiene, step=step["id"], line=step["line"],
                       source=u, movable=bool(independent and not u["optional"] and k["group"] == "鲜蔬"
                                             and not re.search("或|可选|一半|半量|分别|和丝|粗切", text)))
            break


def batches(candidates):
    """Only independent, unambiguous cuts. Keep separate portion records even when combined."""
    groups, refused = [], []
    for a, b in combinations(candidates, 2):
        if a["source"]["key"] == b["source"]["key"]:
            continue
        reason = []
        if a["source"]["ingredient"] != b["source"]["ingredient"] or a["name"] != b["name"]:
            reason.append("不同食材")
        if a["cut"] != b["cut"]:
            reason.append("切法不同")
        if a["group"] != b["group"]:
            reason.append("卫生分区不同")
        if not (a["movable"] and b["movable"]):
            reason.append("依赖、可选或分量不明")
        if reason:
            refused.append(dict(pair=[a["step"], b["step"]], reasons=reason,
                                cuts=[[v["name"],v["cut"]] for v in (a,b)]))
    for action in candidates:
        if not action["movable"]:
            continue
        key = (action["source"]["ingredient"], action["name"], action["cut"], action["group"])
        group = next((g for g in groups if g["match"] == key and
                      all(x["source"]["key"] != action["source"]["key"] for x in g["parts"])), None)
        if not group:
            group = dict(match=key, parts=[])
            groups.append(group)
        group["parts"].append(action)
    return groups, refused
