"""Positive ingredient evidence only. Neither identity mappings nor absence claims."""
FAMILIES = {
    '肉': '肉 里脊肉 肋排 排骨 瘦肉 肉丁 肉末 熟肉 卤肉 熟腊肉 腊肉 咸肉 火腿 火腿肠 午餐肉 腊肠 黔式腊肠 带皮五花肉 五花肉 猪肉 猪肉末 猪蹄 牛肉 牛肉末 牛里脊 牛腩 羊肉 羊杂 鸡 鸡腿 鸡肉 鸡胸肉 鸡翅 鸭子 鸭肉 灯影牛肉丝',
    '猪肉': '带皮五花肉 五花肉 猪里脊 猪肉 猪肉末 猪蹄 猪排骨 猪肋排',
    '牛肉': '牛肉 牛肉末 牛里脊 牛腩 灯影牛肉丝',
    '禽肉': '鸭子 鸭肉 鸭腿 鸡 鸡腿 鸡肉 鸡胸肉 鸡翅 鹅肉',
    '鸡肉': '鸡 鸡腿 鸡肉 鸡胸肉 鸡翅',
    '鸭肉': '鸭子 鸭肉 鸭腿',
    '羊肉': '羊肉',
    '鱼': '鲮鱼 鲮鱼罐头 昂刺鱼 鲫鱼 海鱼 欧洲海鲈 白肉鱼片 鳜鱼 剑骨鱼 鲤鱼 鲈鱼 鳊鱼 沙光鱼',
    '贝类': '干贝 瑶柱 螺蛳 螺蛳肉 蛏子 生蚝 牡蛎 鲍鱼 扇贝 蛤蜊 花甲 青口贝',
    '虾': '海虾 虾皮 虾仁 罗氏虾',
    '花生': '花生碎 花生油 花生酱 花生仁 花生米',
    '牛奶': '芝士片 芝士 奶酪 干酪 黄油 有盐牛油 淡奶油 重奶油 全脂牛奶 加糖炼乳',
    '鸡蛋': '蛋清 蛋黄 鸡蛋清 鸡蛋黄',
    '芝麻': '芝麻粒 芝麻酱 白芝麻 黑芝麻 熟白芝麻 芝麻香油 芝麻油',
    '大豆': '白豆腐 豆腐 硬豆腐 嫩豆腐 老豆腐 内酯豆腐 豆干 豆皮 毛豆 大豆油 黄豆',
    '小麦': '小麦粉',
    '葱': '葱白 香葱 小葱 大葱 葱花',
    '蒜': '大蒜 蒜蓉 蒜末 蒜头 蒜瓣',
    '姜': '生姜 姜片 姜末 老姜',
    '蔬菜': '冬笋 竹笋 莴笋叶 小南瓜 蒜苔 蒜薹 豆角 四季豆 荷兰豆 青菜 白菜 芹菜 油麦菜 西兰花 茄子 茭白 苦瓜 空心菜 包菜 藕 莲藕 莴笋 韭菜',
}
SIGNALS = {}
for family, terms in FAMILIES.items():
    for term in terms.split():
        SIGNALS.setdefault(term,set()).add(family)

# Product names with positive declared signals. No assumptions on the rest of the formula.
PRODUCTS = set('鲮鱼罐头 芝士片 火腿 火腿肠 午餐肉 腊肠 黔式腊肠 灯影牛肉丝 卤肉'.split())
GENERAL = set('肉 里脊肉 肋排 排骨 瘦肉 肉丁 肉末 熟肉 卤肉 熟腊肉 咸肉 火腿 火腿肠 午餐肉 腊肠 黔式腊肠'.split())
ALLERGY_TERMS = set('鱼 虾 贝类 花生 牛奶 鸡蛋 芝麻 大豆 小麦 葱 蒜 姜 牛肉 猪肉 羊肉 鸡肉 鸭肉 禽肉 肉'.split())


def families(word):
    return SIGNALS.get(word,set())


def category(row):
    if row["form"] == "汤羹":
        return "汤"
    if row.get("wrapped") or row["form"] in ("粥", "拌面", "汤面", "米饭") or row["key"] in {"R34", "R40", "R41", "R43", "R54"}:
        return "主食"
    if row["form"] in ("饮品", "糕点") or row["key"] in {"R33", "R44", "R49", "R52", "R53"}:
        return "点心饮品或调料"
    tags = {tag for i in row["ingredients"] if not i["optional"] for tag in i["groups"]}
    if tags & {"鱼", "虾", "肉", "牛肉", "猪肉", "禽肉", "贝类"}:
        return "荤菜"
    if "蔬菜" in tags:
        return "蔬菜"
    return "其他"


def browse_tags(row):
    # Use ingredient order as the stated main-role heuristic. A garnish or an
    # optional substitution is not a seafood dish. Search still covers all items.
    main = [i for i in row["ingredients"] if not i["optional"] and
            i["name"] not in {"油","水","食用油","盐","清水","虾皮","干贝"}]
    kind = category(row)
    first = main[:2]
    sea = any(set(i["groups"]) & {"鱼","虾","贝类"} for i in first)
    veg = any("蔬菜" in i["groups"] for i in first)
    return dict(kind=kind, seafood=sea and kind in ("汤","荤菜"),
                vegetable=veg and kind=="蔬菜")
