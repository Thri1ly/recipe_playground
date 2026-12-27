"""Positive ingredient evidence only. Neither identity mappings nor absence claims."""
import re

# Strip known ingredient and equipment nouns before extracting operations.
NON_ACTIONS = re.compile(
    r"烧烤用|烧烤酱|火龙果|滚刀|蒸鱼豉油|蒸肉粉|回锅肉调料|烧卖|熟蒸面|可使用微波炉加热的|"
    r"卷心菜|韩式泡菜|(?<!浸)泡菜(?!干|叶|籽)|起泡|泡打粉|小苏打|烤腰果|烤豆腐|和烤果|放上烤年糕|奶冻|冷冻|厚炸豆腐|"
    r"炒酱|调味[料膏粉]|调味海蕴|调料|春卷皮|沙拉酱|电饭煲|瓦煲|入煲|空气炸锅|烤盘|火腿|"
    r"蒸汁|蒸汽|蒸柜|蒸屉|凉拌用|放拌菜|炒好的|炒过的|和炒蛋|个煎蛋|煮过的|拌好的|"
    r"切面朝|切好的|打底|焯好的|焯过的|和瓜卷|盛上拌面|即冲|调好的|调至?[大中小]+火|油面微波动|微波(?:适用|用)膜"
)


def action_text(text):
    """Mask non-actions for timing and method hints only. Keep all source evidence."""
    return NON_ACTIONS.sub(" ", text)


def microwave_action(text, tools):
    return "微波炉" in tools and bool(re.search(
        r"(?:\d+瓦(?:微波|加热|热)|微波(?:加热|炉加热|约?\d))", action_text(text)))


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


def legacy_families(word):
    """Frozen signal table for rebuilding the first 114 publications."""
    return SIGNALS.get(word, set())


ADDITIONAL = {
    '鱼': '木鱼花 鲣鱼高汤粉 鱼肉肠 白肉鱼片 鱼肉 大鱼头 三文鱼 鰤鱼 鳕鱼 鲑鱼 银鲑 鲭鱼 鲷鱼 竹荚鱼 日本竹荚鱼 比目鱼片 油浸金枪鱼 蒲烧鳗鱼 金枪鱼 鳗鱼',
    '虾': '干樱花虾 去头虾 中虾 鲜虾 带壳虾 熟虾 小虾仁 虾',
    '贝类': '水煮扇贝柱罐头 熟扇贝柱 扇贝柱 花蛤',
    '头足类': '鱿鱼 鱿鱼筒 墨鱼片 熟章鱼',
    '蟹': '蟹肉',
    '鸡肉': '鸡肉丸 鸡柳 鸡腿肉 去皮鸡排 去皮鸡胸肉 去皮鸡肉 去皮鸡柳 鸡翅根 鸡肉末',
    '猪肉': '猪后腿肉 猪肩肉片 猪瘦肉 瘦黑猪肉 带骨厚猪排 猪肉片 猪里脊片 猪外脊 猪外脊火腿 即食猪外脊火腿',
    '牛肉': '牛肩肉片 牛腿肉 瘦牛腿肉 瘦牛肉片 牛肉片 牛腹肉 肥牛片',
    '羊肉': '羊肉片',
    '肉': '里脊火腿 即食里脊火腿 低钠午餐肉 培根',
    '蔬菜': ('黄瓜 长黄瓜 胡萝卜 卷心菜 南瓜 芦笋 上海青 冬瓜 菜心 红甜椒 黄甜椒 西芹 甜椒 '
           '甜豆 青椒 红椒 秋葵 菠菜 菜苗 水耕菜 红叶生菜 生菜 小白菜 韭菜花 西洋菜 茼蒿 熟竹笋 '
           '芥蓝 西葫芦 水菜 小松菜 西兰花梗 豆芽 黄豆芽 豌豆苗 青江菜 白瓜 萝卜叶 白萝卜 白萝卜皮 三叶芹'),
    '芝麻': '黑芝麻粉 白芝麻酱 芝麻粉 白芝麻粉 熟芝麻油',
    '花生': '生花生 盐焗花生 带皮生花生 无糖花生酱',
    '大豆': '熟毛豆仁 调制熟豆浆 即食嫩豆腐 即食老豆腐 豆腐皮 油豆腐 烤豆腐 厚炸豆腐 熟豆浆 无糖熟豆浆 黄豆芽 鲜腐竹 鲜豆皮',
    '牛奶': '低脂奶酪粉 低脂奶酪 低脂牛奶 奶油奶酪 原味酸奶 无盐黄油',
    '鸡蛋': '鸡蛋白 熟鸡蛋',
    '小麦': '低筋面粉',
    '腰果': '烤腰果碎 原味烤腰果',
    '杏仁': '无糖杏仁奶',
    '松子': '松子仁',
    '姜': '姜丝 姜蓉 姜汁',
    '葱': '葱末 葱丝 大葱叶',
    '蒜': '蒜泥 蒜粉',
}
EXTRA = {}
for group, words in ADDITIONAL.items():
    for word in words.split():
        tags = EXTRA.setdefault(word, set())
        tags.add(group)
        if group == "鸡肉":
            tags.add("禽肉")
        if group in ("牛肉", "羊肉", "鸡肉", "猪肉"):
            tags.add("肉")
ALLERGY_TERMS.update(ADDITIONAL)


def families(word):
    return legacy_families(word) | EXTRA.get(word, set())


def category(row):
    if row.get("preparation") == "主食":
        return "主食"
    if row.get("preparation") == "点":
        return "点心饮品或调料"
    if row["form"] == "汤羹":
        return "汤"
    if row.get("wrapped") or row["form"] in ("粥", "拌面", "汤面", "米饭") or row["key"] in {"R34", "R40", "R41", "R43", "R54"}:
        return "主食"
    if row["form"] in ("饮品", "糕点") or row["key"] in {"R33", "R44", "R49", "R52", "R53"}:
        return "点心饮品或调料"
    tags = {tag for i in row["ingredients"] if not i["optional"] for tag in i["groups"]}
    if tags & {"鱼", "虾", "蟹", "头足类", "肉", "牛肉", "猪肉", "禽肉", "贝类"}:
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
    sea = any(set(i["groups"]) & {"鱼","虾","贝类","蟹","头足类"} for i in first)
    veg = any("蔬菜" in i["groups"] for i in first)
    return dict(kind=kind, seafood=sea and kind in ("汤","荤菜"),
                vegetable=veg and kind=="蔬菜")
