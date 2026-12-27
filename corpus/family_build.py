"""Reviewed edition data. Uncertain identities and non-terminating amounts stay open."""
from decimal import Decimal
from fractions import Fraction
import re

from v13.catalog import T
from v13.food import action_text, microwave_action

FORMS = dict(炒=T.StirFry, 凉=T.ColdDish, 汤=T.SoupDish, 粥=T.Congee, 面=T.DryNoodles,
             汤面=T.SoupNoodles, 饭=T.RiceDish, 饮=T.Drink, 蛋=T.Custard, 糕=T.Pastry)


def classify(category):
    # The taxonomy has no dedicated class for roasting, braising etc.
    return FORMS.get(category)


FACETS = {
    T.Fish: "鱼肉 大鱼头 三文鱼 鰤鱼 鳕鱼 鱼片 鲑鱼 鲭鱼 鲷鱼 银鲑 竹荚鱼 比目鱼片",
    T.Shrimp: "去头虾 中虾 鲜虾 小虾仁 虾 带壳虾 熟虾 干樱花虾",
    T.Shellfish: "花蛤 扇贝柱 熟扇贝柱 鲍鱼",
    T.Poultry: "鸡腿肉 去皮鸡排 去皮鸡胸肉 去皮鸡肉 去皮鸡柳 鸡柳 鸡翅根 鸡肉 鸡胸肉 鸡肉末",
    T.Pork: "猪肉末 猪外脊 猪里脊 猪肋排 猪排骨 猪后腿肉 猪肩肉片 猪瘦肉 瘦黑猪肉 带骨厚猪排 五花肉 猪肉 猪肉片 猪里脊片",
    T.Beef: "牛肩肉片 牛腿肉 瘦牛腿肉 瘦牛肉片 牛肉片 牛肉末 牛肉 肥牛片 牛腹肉",
}
FACET = {name: kind for kind, words in FACETS.items() for name in words.split()}
PRODUCT = set(("鸡肉丸 熟乌冬面 港式鲜炒面 中式鲜面 中式粗面 日式素面 烧卖皮 即食春卷皮 水煮扇贝柱罐头 水煮鹌鹑蛋罐头 冷冻混合蔬菜 韩式泡菜 韩式辣白菜 鱼肉肠 调制熟豆浆 番茄沙司 低钠鸡汤 浓白汤底块 帕露甜零卡代糖液 "
               "猪外脊火腿 即食猪外脊火腿 即食蟹柳 调味海蕴 豆芽混合净菜 玉米蓉罐头 厚炸豆腐 熟豆浆 无糖熟豆浆 味噌 日式切年糕 鸡白汤调味料 低脂奶酪 泡打粉 帕露甜代糖 帕露甜零卡代糖 "
               "上汤 清鸡汤 高汤 米汤 蟹柳 松叶蟹柳 蛋黄酱 低脂沙拉酱 沙拉蔬菜 低钠午餐肉 培根 "
               "芥末膏 油浸金枪鱼 油豆腐 烤豆腐 原味烤腰果 烤腰果碎 鱼丸 回锅肉调料 "
               "橄榄芥花籽调和油 无糖杏仁奶 即食嫩豆腐 低脂奶酪粉 清汤块 日式高汤 "
               "熟荞麦面 熟蒸面 炒面用熟面 乌冬面 螺丝粉 意大利面 七谷吐司 面包 面包丁 生拉面 面线 "
               "酱油 老抽 味醂 豆豉 油辣椒 白味噌 蒲烧鳗鱼 奶油奶酪 原味酸奶 盐焗花生").split())


EXTRA_METHODS = "煲 烫 打 浇 撕 剥 泡 冷藏 压 冲 微波 卷 煸 调 撒 淋 搅 夹 解冻 熏 焗 汆水 烧开 隔水加热 微沸 爆香 过筛 预热 铺".split()


def cooking_methods(text, tools, methods):
    # Keep boundaries so two characters on opposite sides of a noun cannot join.
    actions = action_text(text)
    names = {m for m in (*methods, *EXTRA_METHODS) if m in actions}
    # Power is explicit on these cards even where the sentence calls the act 加热.
    # A wrap, a microwave-safe container or an oil ripple is not an operation.
    if re.search("汆(?!水|烫)", actions):
        names.add("汆")
    names.discard("微波")
    if microwave_action(text, tools):
        names.add("微波")
    return sorted(names)


def traits(name):
    product = name in PRODUCT or name.endswith(("酱", "调料", "调味膏", "汤料", "汤粉", "调味粉", "面汁", "酱油", "蚝油"))
    return dict(product=product, facet=FACET.get(name))


def measured(raw):
    m = re.fullmatch(r"(\d+(?:[./]\d+)?)(?:-(\d+(?:[./]\d+)?))?([a-zA-Z一-龥]+)", raw)
    if m:
        lo, hi, unit = m.groups()
        numbers = [Fraction(v) for v in (lo,hi) if v]
        if min(numbers) <= 0 or numbers != sorted(numbers):
            raise ValueError(raw)
        if all(10**10 % v.denominator == 0 for v in numbers):
            values = [Decimal(v.numerator) / Decimal(v.denominator) for v in numbers]
            fields = (dict(quantityKind="Range", lower=values[0], upper=values[1])
                      if hi else dict(quantityKind="Exact", amount=values[0]))
            return dict(**fields, rawQuantityText=raw), unit
    # xsd:decimal cannot represent thirds exactly. Preserve the numerator,
    # denominator and unit together and prevent automatic summation.
    if not re.search(r"\d", raw):
        raise ValueError(f"无用量依据 {raw}")
    return dict(quantityKind="Qualitative", description=raw, rawQuantityText=raw), None
