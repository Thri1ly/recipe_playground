"""Only produce advisory data or stop a branch. Never mutate verbatim evidence."""
import re

from .extract import durations
from .knowledge import knowledge, lookup

ANIMAL = {"生肉", "生禽", "生水产"}
CLEAN = "即食与待加热分板分盘。接触生肉禽蛋或水产后洗手，清洁刀、板、台面和容器再换组。"
RISK_TIME = r"隔夜|过夜|提前一天|一整?晚|通宵|一夜|前一[天晚]|明天|次日|翌日|第二天|整夜|晚.*早|上班前.*下班|睡前"
ROOM = r"室温|常温|桌上|台面|厨房外|室内"
RAW_WASH = r"(?:[鸡鸭猪羊牛鱼虾肉排骨腿翅瘦五花里脊]{1,6}[^，。；]{0,20}(?:冲洗|清洗|洗净|洗切|盐洗)|(?:洗净|冲洗|清洗).{0,4}[鸡鸭猪羊牛鱼虾肉排骨])"


def review(dish, answers):
    steps = dish["steps"]
    text = "。".join(s["text"] for s in steps)
    compact = re.sub(r"[\s*]", "", text)
    issues, questions, reminders, profiles, cards = [], [], [], {}, []
    raw = []
    for u in dish["uses"]:
        k = lookup(u)
        if not k:
            continue
        profiles[u["binding"]] = k
        card = knowledge()[3].get(u["name"])
        if card:
            cards.append(card)
        if u["optional"]:
            continue
        identifier, group, name = u["binding"], k["group"], u["name"]

        def report(target, message, refs=None, evidence=None):
            target.append(dict(key=dish["key"], title=dish["title"], binding=identifier,
                               line=u["line"], name=name, message=message,
                               sources=refs or k["sources"], steps=evidence or []))

        def ask(options, prompt):
            answer = answers.get(identifier)
            questions.append(dict(id=identifier, key=u["key"], title=u["title"], name=name,
                                  usage=u["usage"], line=u["line"], options=options, prompt=prompt,
                                  answer=answer if answer in options else None))
            return questions[-1]["answer"]

        if group in ANIMAL:
            raw.append(name)
            explicit = u["evidence"] + " " + text
            if re.search(r"(?:冷冻|冻)" + name, explicit) or re.search("解冻|退冰|化冻", text):
                state = "冷冻"
            elif re.search(r"(?:鲜活?|活|冷藏|已解冻)" + name, explicit):
                state = "鲜或已解冻"
            else:
                state = ask(["鲜或已解冻", "冷冻"], "是否需要预留冷藏解冻时间？")
            if state == "冷冻":
                report(reminders, "提前按包装冷藏解冻，时间随规格变化。未解冻请换菜，不在室温解冻。")
            if "腌" in text:
                report(reminders, "在冰箱冷藏室腌制，生腌汁不得直接作蘸料。", ["clean"] +
                       (["marinate"] if group != "生水产" else []))
        elif group == "贝类":
            report(reminders, "提前核实净化状态。吐沙不能杀菌，仍须彻底煮熟。")
        elif group == "菌耳":
            ear = "木耳" in name
            state = k["initial"]
            if state == "干湿待核":
                state = ask(["干", "已泡发", "鲜湿"] if ear else ["干", "鲜湿"],
                            "核对干湿状态，决定是否需要泡发。")
            if state == "干":
                report(reminders, "按包装核实泡发条件，少量现泡尽快烹煮，不隔夜。变质直接丢弃。")
                if not re.search("泡|浸", text):
                    report(issues, "原文缺少干制品泡发条件，请核实包装与原谱或换菜。")
            if state == "已泡发":
                report(issues, "核实泡发时间与储存条件，情况不明请弃用，不重复泡发。")
            if ear and state == "鲜湿":
                report(issues, "不默认使用鲜湿木耳，需核实来源和处理方法，建议换菜。")
            if ear:
                cooking = [s for s in steps if re.search("炒|煮", s["text"])]
                if "焯" not in text or not any(any(d["low"] >= 600 and not d["conditional"] and re.search("炒|煮", d["clause"])
                               and ("木耳" in d["clause"] or len(steps) == 1)
                               for d in durations(s["text"])) for s in cooking):
                    report(issues, "未能确认木耳焯水并彻底煮熟。按北京指引焯1–3分钟，炒煮不少于10分钟。"
                           "阻断原方案，请换菜或复核熟制步骤；不自动改用鲜木耳。", ["ear"],
                           [s["line"] for s in cooking])
    def stop(message, refs, affected):
        issues.append(dict(key=dish["key"], title=dish["title"], message=message, sources=refs,
                           steps=[s["line"] for s in affected]))

    # Scan even when an unsafe ingredient is optional, omitted from the list or embedded in prose.
    food_names = "".join(u["name"] for u in dish["uses"])
    fungus = re.search("木耳|银耳|雪耳|干香菇", compact + food_names)
    soaking = [s for s in steps if re.search("浸|泡|发制", s["text"])]
    if fungus and soaking:
        long_soak = any(d["high"] > 7200 and d["kind"] == "提前"
                        for s in soaking for d in durations(s["text"]))
        if (re.search(RISK_TIME, compact) or re.search("久泡|泡一[天早]|泡半天|长时间浸泡", compact)
                or (long_soak or re.search("十.{0,2}小时", compact))
                and ("冷藏" not in compact or re.search(ROOM, compact))):
            stop("禁止隔夜或不受控长时间浸泡，勿靠复煮补救，建议换菜。", ["soak"], soaking)
    if re.search("木耳|银耳|雪耳", compact + food_names) and re.search("生吃|生食|直接凉拌|免煮", compact):
        stop("不能按生食方案执行，请更换熟制做法。", ["who", "soak"], steps)
    if (re.search(ROOM, compact) or ("冷藏" not in compact and re.search(RISK_TIME, compact))) and re.search("解冻|腌|化冻|退冰", compact):
        stop("原文出现室温解冻或腌制风险，改选可冷藏处理的方案。", ["clean"], steps)
    if re.search("吐沙.{0,10}(杀菌|生吃|除菌|消毒)", compact):
        stop("吐沙不能代替杀菌或熟制。", ["shell", "sea"], steps)
    if re.search(r"生吃|生食|生腌|半生不熟|刺身", compact) and raw:
        stop("未确认肉禽或水产熟制，建议换菜。", ["clean", "who"], steps)
    overrides = []
    for s in steps:
        if raw and (re.search(RAW_WASH, s["text"]) or "盐洗" in s["text"]) and "熟鸡" not in s["text"]:
            overrides.append(dict(key=dish["key"], title=dish["title"], step=s["id"], line=s["line"],
                                  message="原文冲洗生肉禽或水产有飞溅风险。禁止执行冲洗动作，按包装核实处理方式。",
                                  sources=["clean"]))
    return dict(issues=issues, questions=questions, reminders=reminders, profiles=profiles,
                cards=cards, overrides=overrides)
