"""Only produce advisory data or stop a branch. Never mutate verbatim evidence."""
import re

from v13.food import action_text
from .ear import check_ear, EAR, instructions, raw_mix, unsafe_ear_step
from .extract import durations
from .knowledge import knowledge, lookup
from .optional import resolve, USE, OMIT

ANIMAL = {"生肉", "生禽", "生水产"}
CLEAN = "即食与待加热分板分盘。接触生肉禽蛋或水产后洗手，清洁刀、板、台面和容器再换组。"
RISK_TIME = r"隔夜|过夜|提前一天|一整?晚|通宵|一夜|前一[天晚]|明天|次日|翌日|第二天|整夜|晚.*早|上班前.*下班|睡前"
ROOM = r"室温|常温|桌上|台面|厨房外|室内"
RAW_WASH = r"(?:[鸡鸭猪羊牛鱼虾肉排骨腿翅瘦五花里脊]{1,6}[^，。；]{0,20}(?:冲洗|清洗|洗净|洗切|盐洗)|(?:洗净|冲洗|清洗).{0,4}[鸡鸭猪羊牛鱼虾肉排骨])"


def review(dish, answers):
    original = dish
    dish, questions, omitted = resolve(dish, answers)
    retained = {s["id"] for s in dish["steps"]}
    skipped = [s["id"] for s in original["steps"] if s["id"] not in retained]
    steps = dish["steps"]
    positive = [dict(s, text=instructions(s["text"])) for s in steps]
    ear_dish = dict(dish, steps=positive)
    directives = "。".join(s["text"] for s in positive)
    text = "。".join(s["text"] for s in steps)
    compact = re.sub(r"[\s*]", "", text)
    issues, reminders, profiles, cards = [], [], {}, []
    raw, holds, ear_evidence = [], [], {}
    for q in questions:
        if OMIT not in q["options"]:
            holds.append(dict(key=dish["key"], title=dish["title"], name=q["name"], line=q["line"],
                              message="无法核实木耳与其他动作的分界，请核对原谱或换菜。", sources=[], steps=[]))
    for u in dish["uses"]:
        k = lookup(u)
        if not k and EAR.search(u["name"]):
            k = knowledge()[0]["木耳"]
        if not k:
            continue
        profiles[u["binding"]] = k
        card = knowledge()[3].get(u["name"])
        if card and card not in cards:
            cards.append(card)
        if u["optional"] and not EAR.search(u["name"]):
            continue
        identifier, group, name = u["binding"], k["group"], u["name"]

        def report(target, message, refs=None, evidence=None):
            target.append(dict(key=dish["key"], title=dish["title"], binding=identifier,
                               line=u["line"], name=name, message=message,
                               sources=refs or k["sources"], steps=evidence or []))

        def ask(options, prompt):
            answer = answers.get(identifier)
            questions.append(dict(id=identifier, kind="初态", key=u["key"], title=u["title"], name=name,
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
            state = k["initial"]
            if EAR.search(name):
                selected = not u["optional"] or any(q["kind"]=="选用" and q["usage"]==u["usage"]
                                                     and q["answer"]==USE for q in questions)
                if re.search(r"(?:已泡发|泡发好)(?:的)?干?黑?木耳", u["evidence"]):
                    state = "已泡发"
                elif name.startswith("鲜") or re.search("鲜湿?黑?木耳", u["evidence"]):
                    state = "鲜木耳"
                elif name.startswith("干"):
                    state = "干"
                elif state != "干":
                    state = ask(["干","已泡发","鲜木耳"], "请区分干木耳、已泡发的干木耳和新鲜木耳。") if selected else None
                ear_evidence[identifier] = check_ear(ear_dish, u, state, answers, issues, holds, questions, reminders)
                if not selected:
                    questions[:] = [q for q in questions if q["kind"]!="熟透" or q["usage"]!=u["usage"]]
            else:
                if state == "干湿待核":
                    state = ask(["干", "鲜湿"], "核对干湿状态，决定是否需要泡发。")
                if state == "干":
                    report(reminders, "按包装核实泡发条件，少量现泡尽快烹煮，不隔夜。变质直接丢弃。")
                    if not re.search("泡|浸", action_text(text)):
                        report(holds, "原文缺少干制品泡发条件，请核实包装与原谱或换菜。")
    def stop(message, refs, affected, target=issues):
        target.append(dict(key=dish["key"], title=dish["title"], message=message, sources=refs,
                           steps=[s["line"] for s in affected]))

    # Scan even when an unsafe ingredient is optional, omitted from the list or embedded in prose.
    food_names = "".join(u["name"] for u in dish["uses"])
    for first, later in zip(steps, steps[1:]):
        if (re.search(r"油热(?:后)?放入", first["text"]) and
                re.search(r"锅.*(?:碗内|碗里|碗中).*油.*加热", later["text"])):
            stop("前一步已要求热油，后一步才把碗里的油入锅加热。原谱次序矛盾，请停用该方案并核对来源。",
                 [], [first, later], holds)
    fungus = re.search("木耳|银耳|雪耳|干香菇", compact + food_names)
    soaking = [s for s in steps if re.search("浸|泡|发制", s["text"])]
    if fungus and soaking and not ear_evidence:
        long_soak = any(d["high"] > 7200 and d["kind"] == "提前"
                        for s in soaking for d in durations(s["text"]))
        if (re.search(RISK_TIME, compact) or re.search("久泡|泡一[天早]|泡半天|长时间浸泡", compact)
                or (long_soak or re.search("十.{0,2}小时", compact))
                and ("冷藏" not in compact or re.search(ROOM, compact))):
            stop("禁止隔夜或不受控长时间浸泡，勿靠复煮补救，建议换菜。", ["soak"], soaking)
    if not ear_evidence and not omitted and EAR.search(compact):
        direct = raw_mix(ear_dish, {"name":""})
        if direct or unsafe_ear_step(ear_dish):
            stop("不能按生食方案执行，请更换熟制做法。", ["ear"], [direct] if direct else steps)
        else:
            stop("步骤中的木耳未与投料对齐，先核实食材和熟制条件。", ["ear"], steps, holds)
    if not ear_evidence and re.search("白木耳|银耳|雪耳", compact + food_names) and re.search("生吃|生食|直接凉拌|免煮", directives):
        stop("不能按生食方案执行，请更换熟制做法。", ["who", "soak"], steps)
    if (re.search(ROOM, compact) or ("冷藏" not in compact and re.search(RISK_TIME, compact))) and re.search("解冻|腌|化冻|退冰", compact):
        stop("原文出现室温解冻或腌制风险，改选可冷藏处理的方案。", ["clean"], steps)
    if re.search("吐沙.{0,10}(杀菌|生吃|除菌|消毒)", compact):
        stop("吐沙不能代替杀菌或熟制。", ["shell", "sea"], steps)
    if re.search(r"生吃|生食|生腌|半生不熟|刺身", directives) and raw:
        stop("未确认肉禽或水产熟制，建议换菜。", ["clean", "who"], steps)
    overrides = []
    for s in steps:
        # Mask just the fruit, preserving distances and any meat elsewhere in the step.
        wash_text = s["text"].replace("牛油果", "鳄梨果")
        if raw and (re.search(RAW_WASH, wash_text) or "盐洗" in wash_text) and "熟鸡" not in wash_text:
            overrides.append(dict(key=dish["key"], title=dish["title"], step=s["id"], line=s["line"],
                                  message="原文冲洗生肉禽或水产有飞溅风险。禁止执行冲洗动作，按包装核实处理方式。",
                                  sources=["clean"]))
    if issues or holds:
        questions = [q for q in questions if q["kind"] != "熟透"]
    excerpts = {s["id"]:s for s in steps if "original_text" in s}
    return dict(issues=issues, holds=holds, ear_evidence=ear_evidence, omitted=omitted, skipped=skipped, excerpts=excerpts,
                questions=questions, reminders=reminders, profiles=profiles,
                cards=cards, overrides=overrides)
