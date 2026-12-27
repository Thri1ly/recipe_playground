"""Positive meal-planning evidence. These heuristics never clear dietary restrictions."""
from collections import Counter
from heapq import nlargest
import re

from v13.catalog import P, R, digest
from v13.library import line
from .estimate import MASS, quantity

GUIDE = "https://dg.cnsoc.org/article/04/J4-AsD_DR3OLQMnHG0-jZA.html"
PROTEIN = {"水产", "禽肉", "畜肉", "蛋类", "大豆制品"}
VEG = {"蔬菜", "菌藻"}
SOY = set("白豆腐 豆腐 硬豆腐 嫩豆腐 老豆腐 内酯豆腐 豆干 豆皮 毛豆 大豆 黄豆 香干 腐竹 豆腐干 千张".split())
SALTY = set("盐 生抽 老抽 酱油 豆瓣酱 郫县豆瓣酱 蚝油 鸡精 鸡粉 豆豉 鱼露 蒸鱼豉油".split())
CURED = set("腊肠 黔式腊肠 午餐肉 咸肉 火腿 火腿肠 腊肉 熟腊肉 鲮鱼罐头 红腐乳".split())
STAPLES = set("米饭 冷饭 大米 小米 糯米 挂面 面条 米线 面 米粉 汤圆 饺子 年糕 燕麦 燕麦片 面包片 吐司 荞麦面".split())
BASE = {"主食", "水果", "奶类", "蔬菜", "大豆制品", "水产"}
HEAT = re.compile("煮|煲|炖|沸|烧开|烧滚|开锅|滚开|煨|熬|开水")


def food_group(item):
    name, tags = item["name"], set(item["groups"])
    if name in SOY:
        return "大豆制品"
    if name in {"鸡蛋", "鸭蛋", "皮蛋", "鹌鹑蛋", "鸡蛋液", "鸡蛋清", "鸡蛋黄", "蛋清", "蛋黄"}:
        return "蛋类"
    if name in {"虾皮", "干贝", "虾米", "鸡汤", "大葱", "葱", "蒜", "姜", "葱花", "蒜末", "香菜"}:
        return
    if tags & {"鱼", "虾", "贝类"} or name in {"三文鱼", "鱼片", "草鱼", "鳕鱼", "对虾"}:
        return "水产"
    if "禽肉" in tags:
        return "禽肉"
    if "肉" in tags or name in {"猪里脊", "猪排骨", "猪肋排"}:
        return "畜肉"
    if name in STAPLES or name in {"土豆", "山药", "红薯", "玉米", "玉米粒", "芋头", "马铃薯"}:
        return "谷薯"
    if name in {"金针菇", "鲜香菇", "香菇", "干木耳", "木耳", "黑木耳", "白玉菇", "鸿喜菇", "紫菜", "蘑菇", "海带", "杏鲍菇"}:
        return "菌藻"
    if "蔬菜" in tags or name in {"尖椒", "红椒", "萝卜", "红萝卜", "青辣椒", "菜椒", "青椒", "甜椒", "白菜", "黄瓜", "番茄", "油菜", "小白菜", "上海青", "生菜", "娃娃菜", "西兰花"}:
        return "蔬菜"
    if name in {"牛奶", "全脂牛奶", "酸奶", "奶酪"}:
        return "奶类"
    if "水果" in tags:
        return "水果"


def grams(amount):
    parsed = quantity(amount)
    if parsed and parsed[2] in MASS:
        return float(parsed[0] * MASS[parsed[2]])


def rotation(name):
    if name in SOY - {"毛豆", "大豆", "黄豆"}:
        return "豆腐及豆干"
    if name in {"海虾", "虾", "罗氏虾", "虾仁"}:
        return "虾"
    if name in {"猪肉", "五花肉", "带皮五花肉", "猪肉末", "猪里脊", "猪排骨", "猪肋排"}:
        return "猪肉"
    if name in {"香芹", "芹菜"}:
        return "芹菜"
    if name in {"玉米", "玉米粒"}:
        return "玉米"
    if name in {"鸡", "鸡肉", "鸡胸肉", "鸡翅", "鸡腿"}:
        return "鸡肉"
    if name in {"牛肉", "牛肉末", "牛腩", "牛里脊"}:
        return "牛肉"
    return name


def features(lib, key, row):
    g = lib.graph
    rec = P[key] if row["private"] else R[key]
    steps = sorted(g.objects(rec, R.hasStep), key=lambda s: int(g.value(s, R.stepIndex)))
    texts = [(line(g, s, R.stepEvidence), str(g.value(s, R.stepText))) for s in steps]
    usages = sorted(g.objects(rec, R.hasIngredientUsage),
                    key=lambda u: (line(g, u, R.usageEvidence), len(str(u)), str(u)))
    title = row["title"]
    mains, names, liquids = [], set(), []
    animal = set()
    salt = 0
    for u, item in zip(usages, row["ingredients"], strict=True):
        if item["optional"]:
            continue
        name, amount = item["name"], item["amount"]
        names.add(name)
        role = str(g.value(u, R.role))
        mass = grams(amount)
        if name == "盐":
            salt += mass or 0
        if name in {"水", "清水", "热水", "开水", "高汤", "鸡汤", "骨汤", "肉汤"}:
            liquids.append(dict(name=name, line=item["line"], amount=amount))
        group = food_group(item)
        if group in {"水产", "禽肉", "畜肉"} or name in {"猪油", "鸡汤", "猪油渣", "虾皮", "干贝", "虾米"}:
            animal.add(name)
        if not group or role in ("辅料", "调料"):
            continue
        # 主方案 means mandatory, not necessarily a main ingredient.
        # Keep raw, dried and rehydrated weights distinct. Thresholds are role heuristics.
        threshold = 30
        if group == "菌藻":
            threshold = 10 if name in {"干木耳", "紫菜", "干香菇"} else 20
        if mass is not None and mass < threshold:
            continue
        if amount in {"少许", "少量", "点缀"}:
            continue
        named = (name in title or (name == "鸡蛋" and any(t in title for t in ("炒蛋", "蛋花", "抱蛋")))
                 or (name.endswith("豆腐") and "豆腐" in title)
                 or (name.endswith("罐头") and name[:-2] in title and amount.endswith("罐"))
                 or (name == "鲜香菇" and "菇" in title)
                 or (name == "小南瓜" and "南瓜" in title))
        substantial = ((mass or 0) >= (20 if group == "菌藻" else 50)
                       or (name in SOY and "块" in amount)
                       or (name in {"蛋清", "蛋黄"} and re.fullmatch(r"[3-9] 个", amount)))
        first = not mains and amount not in ("少许", "适量", "用量未知")
        if role != "主料" and not (named or substantial or first):
            continue
        mains.append(dict(mass_lower_g=mass, approximate=amount.startswith("约"), name=name, rotation=rotation(name), group=group, amount=amount, role=role, line=item["line"],
                          ingredient=str(g.value(u, R.refersToIngredient))))
    groups = {m["group"] for m in mains}
    heat = [n for n, t in texts if HEAT.search(t)]
    salty = names & SALTY
    fried = [n for n, t in texts if re.search("油炸|炸至|复炸|炸制|下锅炸|炸熟|炸到|过油|分批炸", t)]
    flags = []
    if salt >= 6 or len(salty) >= 3 or names & CURED:
        flags.append("盐或加工肉提示")
    if fried:
        flags.append("油炸提示")
    if names & {"白糖", "白砂糖", "冰糖", "糖", "红糖", "细砂糖"}:
        flags.append("加糖提示")
    staple = (row["kind"] == "主食" or bool(names & STAPLES)
              or title == "水煮玉米" or title.endswith(("面", "面条", "面包", "烧饼", "手抓饼", "馅饼",
                                                   "煎饼", "烙饼", "盒子", "饺", "饭", "粥", "汤圆")))
    dessert = (row["kind"] == "点心饮品或调料" or re.search("甜汤|甜羹|甜品|糖水|拔丝|反沙|糍粑|冰淇淋", title)
               or ("加糖提示" in flags and not salty and row["form"] == "汤羹"))
    soup = (row["form"] == "汤羹" and not staple and not dessert and bool(liquids and heat)
            and bool(groups & (PROTEIN | VEG)) and bool(salty or names & {"鸡汤", "高汤", "骨汤", "肉汤"}))
    side = not (staple or dessert or row["form"] == "汤羹") and bool(groups & (VEG | PROTEIN | {"谷薯"}))
    protein = side and bool(groups & PROTEIN)
    vegetable = side and mains[0]["group"] == "蔬菜" and not protein
    return dict(animal=sorted(animal), soup=soup, side=side, protein=protein, vegetable=vegetable,
                staple=bool(staple and not dessert), groups=sorted(groups), mains=mains,
                form=row["form"], form_lines=row["form_lines"], liquids=liquids,
                heat_lines=heat, fry_lines=fried, flags=flags, salt_sources=sorted(salty | (names & CURED)))


def role_for(f):
    if f["soup"]:
        return "汤"
    if f["protein"]:
        return "蛋白"
    if f["vegetable"]:
        return "蔬菜"
    if f["side"]:
        return "互补"
    return "主食" if f["staple"] else "其他"


def structure(features):
    groups = Counter(group for f in features for group in f["groups"])
    present = set(groups)
    if any(f["staple"] for f in features):
        present.add("主食")
    absent = sorted(BASE - present)
    if not present & PROTEIN:
        absent.append("蛋白来源")
    flags = Counter(flag for f in features for flag in f["flags"])
    reasons = [f"{k} {v} 道次" for k, v in sorted(groups.items())]
    for group in (PROTEIN, VEG):
        rotation_names = sorted({m["rotation"] for f in features for m in f["mains"] if m["group"] in group})
        if rotation_names:
            reasons.append(("蛋白来源" if group == PROTEIN else "蔬菜菌藻") + " · " + "、".join(rotation_names))
    return dict(groups=dict(groups), mains=sorted({m["name"] for f in features for m in f["mains"]}),
                missing=absent, flags=dict(flags), reasons=reasons,
                staple="主食已列，核对份量" if "主食" in present else "另配主食，可选全谷杂豆",
                note="仅统计有效菜的主料证据，缺项请另核。食物组与已知小计不能判断个人达标。")


def vacancies(current):
    """Existing side dishes consume their own role first, then complementary seats."""
    sides = [f for f in current if f["side"]]
    result = [] if any(f["soup"] for f in current) else ["汤"]
    needed = []
    if not any(f["protein"] for f in sides):
        needed.append("蛋白")
    if not any(f["vegetable"] for f in sides):
        needed.append("蔬菜")
    return result + (needed + ["互补"] * 3)[:max(0, 3 - len(sides))]


def score_meal(planner, pos, current, roles, previous, replacing=None):
    """Bounded joint search. Eligibility is checked before any scoring."""
    index = list(planner.positions)
    here = index.index(pos)
    days = {}
    shared, adjacent = set(), set()
    recent = Counter()
    frequency, kinds, close_kinds = Counter(), Counter(), Counter()
    last_mains = set()
    for p, meal in planner.picks.items():
        for d in meal["dishes"]:
            if d is replacing or planner.conflicts(p, d):
                continue
            opt = planner.options[d["key"]]
            family, f = opt["family"], opt["features"]
            delta = abs(index.index(p) - here)
            gap = abs((planner.dates[p] - planner.dates[pos]).days)
            days.setdefault(family, []).append(gap)
            kinds[opt["kind"]] += 1
            if delta == 1:
                close_kinds[opt["kind"]] += 1
                adjacent.add(family)
            shared.update(planner.foods[d["key"]])
            frequency.update(f["groups"])
            if gap <= 1 and delta:
                recent.update(f["groups"])
                last_mains.update(m["rotation"] for m in f["mains"])
    shared -= {"盐", "水", "食用油", "油", "葱", "姜", "蒜", "生抽", "白砂糖"}
    occupied = {x["family"] for x in current}
    if replacing and replacing["key"] in planner.options:
        occupied.add(planner.options[replacing["key"]]["family"])
    candidates = []
    single = roles == ["单菜"]
    for key, opt in planner.options.items():
        family, f = opt["family"], opt["features"]
        if opt[planner.positions[pos]] or family in occupied or family in adjacent:
            continue
        if single and f["form"] == "汤羹" and not f["soup"]:
            continue
        if f["soup"] and family in days and min(days[family]) < 2:
            continue
        groups = set(f["groups"])
        names = {m["rotation"] for m in f["mains"]}
        stock = sorted(planner.foods[key] & planner.stock)
        reuse = sorted(planner.foods[key] & shared)
        risks = set(f["flags"]) - {"加糖提示"}
        scores = {
            "库存 " + "、".join(stock): min(len(stock), 3) * 3,
            "共用 " + "、".join(reuse): min(len(reuse), 3),
            "本周复用（汤至少隔2天）" if f["soup"] else "本周同菜": -120 * len(days.get(family, [])),
            "上次该餐": -20 if family in previous else 0,
        }
        if single:
            kind = opt["kind"]
            scores.update({"类别轮换": (12 if kind in ("荤菜", "蔬菜", "汤", "主食") else
                                      -60 if kind == "点心饮品或调料" else 0) - 4 * kinds[kind],
                           "相邻同类": -6 * close_kinds[kind]})
        else:
            scores.update({
                "邻日同主料": -12 * len(names & last_mains),
                "蛋白轮换": -sum(2 * recent[x] + min(5, frequency[x]) for x in groups & PROTEIN),
                "水产或大豆": 4 if groups & {"水产", "大豆制品"} else 0,
                "盐油糖提示": -10 * len(risks) - 3 * len(f["flags"]),
            })
        tie = digest(f"{pos}|{planner.roll}|{key}")
        candidates.append((sum(scores.values()), tie, key, family, names, groups, risks, scores))
    unused_veg = {c[3] for c in candidates if c[3] not in days and not c[6]
                  and planner.options[c[2]]["features"]["vegetable"]}
    remaining = sum(planner.mode(p) == "balanced" and p not in planner.picks for p in index[here+1:])
    reserve = 45 if len(unused_veg) <= remaining + 2 else 9
    initial = [x["features"] for x in current]
    beam = [(0, (), [], occupied, {m["rotation"] for f in initial for m in f["mains"]},
             {g for f in initial for g in f["groups"]},
             {r for f in initial for r in f["flags"] if r != "加糖提示"})]
    fields = {"汤": "soup", "蛋白": "protein", "蔬菜": "vegetable", "互补": "side", "主食": "staple"}
    for role in roles:
        field = fields.get(role)
        pool = [c for c in candidates if (planner.options[c[2]]["features"][field] if field else
                                         role == "单菜" or role_for(planner.options[c[2]]["features"]) == role)]
        if role == "汤" and any(c[3] not in days for c in pool):
            pool = [c for c in pool if c[3] not in days]

        def extend():
            for total, ties, picks, used, mains, covered, warnings in beam:
                found = False
                for base, tie, key, family, names, groups, risks, scores in pool:
                    if family in used:
                        continue
                    found = True
                    joint = {} if single else {
                        "补充食物组": 6 * len(groups - covered),
                        "主料重叠": -140 * len(names & mains),
                        "同类蛋白": -18 * len(groups & covered & PROTEIN),
                        "叠加盐炸": -180 if warnings and risks else 0,
                        "互补菌藻谷薯": 14 if role == "互补" and groups & {"菌藻", "谷薯"} else 0,
                        "互补蔬菜": 2 if role == "互补" and groups & VEG and not groups & PROTEIN else 0,
                        "留作蔬菜位": -reserve if role == "互补" and planner.options[key]["features"]["vegetable"] else 0,
                        "避免荤菜叠加": -12 if role == "互补" and groups & PROTEIN else 0,
                    }
                    score = base + sum(joint.values())
                    yield (total + score, ties + (tie,), picks + [(key, role, scores, joint)],
                           used | {family}, mains | names, covered | groups, warnings | risks)
                if not found:
                    yield (total - 10000, ties, picks, used, mains, covered, warnings)

        beam = nlargest(10, extend(), key=lambda item: item[:2])
    # Present the soup last while keeping it in the joint assessment from the first expansion.
    for key, role, scores, joint in sorted(beam[0][2], key=lambda pick: pick[1] == "汤"):
        why = " · ".join(f"{k} {v:+}" for k, v in {**scores, **joint}.items() if v)
        mains = "、".join(dict.fromkeys(m["name"] for m in planner.options[key]["features"]["mains"]))
        yield key, role, f"{role} · {mains} · {why or '符合餐位'}"
