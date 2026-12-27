"""Wood ear evidence within a single usage, action and dependency path."""
import re

from .extract import durations, token
from .knowledge import knowledge

EAR = re.compile("(?<!白)木耳")
ACTION = re.compile("浸泡发?|浸发|泡发?|浸|焯烫?|炒(?!锅)|煮|炖|焖")
OVERNIGHT = re.compile("隔夜|过夜|一夜|一晚|整晚|通宵|前一天|第二天|次日|睡前|翌日|晚.*早")
ROOM = re.compile("常温|室温|台面|室内|桌上")
CONFIRM = "已核实本步木耳彻底熟透后才冷拌"
BOUNDARY = re.compile(r"([，,；;。！？!?：:\n]|但是|然而|不过|但|随后|然后|接着|却|仍然|照样)")
WARNING = re.compile(r"(?:切勿|请勿|勿|严禁|禁止|不允许|不应|不宜|不可|不能|不得|不要|不建议|避免|不准)(?!忘|漏)")
RAW = re.compile("生吃|生食|免煮|不煮|不用煮|免焯|无需煮|不焯|无需焯|直接生拌")
NEGATED = re.compile(r"(?:生食|生吃|直接凉拌|直接拌匀|直接生拌|免煮|免焯)(?:或(?:生食|生吃|直接凉拌|直接生拌|直接拌匀))*")
NOTE = re.compile(r"(?:警示|注意|提醒|提示|建议|警告)[：:]?[^。！？!?\n]*|[（(][^）)\n]*[）)]")


def instructions(text):
    """Remove warnings from the analysis copy only. Scope ends at the next instruction."""
    parts = BOUNDARY.split(re.sub(r"[ \t*]", "", text))
    for i in range(0, len(parts), 2):
        clause = parts[i]
        kept = []
        while warning := WARNING.search(clause):
            kept.append(clause[:warning.start()])
            # Keep a following instruction, even without a punctuation mark.
            end = NEGATED.search(clause, warning.end())
            if not end:
                clause = ""
                break
            clause = clause[end.end():]
        parts[i] = "，".join([*kept,clause])
    return "".join(parts)


def soak_only(match):
    # Never borrow a cooking duration from a note. Preserve potential unsafe soaks.
    if not re.search("泡|浸", match[0]) or "免泡" in match[0]:
        return "，"
    return "，" + re.sub("[焯煮炒炖焖]", "，", match[0]) + "，"


def events(dish):
    # Never inherit a subject across independent roots or a join of unrelated branches.
    contexts, ancestors = {}, {}
    foods = knowledge()[0].keys() | {u["name"] for u in dish["uses"]}
    other = {name for name in foods if not EAR.search(name) and name != "水"}
    for index, s in enumerate(dish["steps"]):
        parents = s.get("after", [])
        ancestors[s["id"]] = set(parents).union(*(ancestors.get(p, set()) for p in parents))
        subject = len(parents) == 1 and contexts.get(parents[0], False)
        if not index and all(EAR.search(u["name"]) or u["name"]=="水" for u in dish["uses"]):
            subject = True
        # Advice can still carry a risk. It cannot establish that a heat step is scheduled.
        text = re.sub(r"[\s*]", "", NOTE.sub(soak_only, s["text"]))
        text = re.sub(r"(?:一|1)个?半小时", "90分钟", text)
        text = text.replace("小时半","小时30分钟")
        boiling = False
        for clause in re.split("[，,；;。！？!?：:\n]", text):
            if not clause:
                continue
            boiling |= bool(re.search("沸水|水沸|水开|开水|煮沸|烧开", clause))
            ops = list(ACTION.finditer(clause))
            if not ops:
                if EAR.search(clause):
                    subject = True
                elif any(n in clause for n in other) or "另锅" in clause:
                    subject = False
            for i, op in enumerate(ops):
                before = clause[ops[i-1].end() if i else 0:op.start()]
                before = re.split("分钟|秒|小时",before)[-1]
                if EAR.search(before):
                    subject = True
                elif any(n in before for n in other) or "另锅" in before:
                    subject = False
                tail = clause[op.end():ops[i+1].start() if i+1 < len(ops) else None]
                if op[0] == "煮" and tail.startswith(("沸","开")) and not EAR.search(before):
                    continue
                if op[0].startswith("泡") and before.endswith(("已","已用","已提前")):
                    continue
                if op[0] == "泡发" and tail.startswith(("的","好","后")) and not list(durations(tail)):
                    continue
                # A named object following this verb takes precedence over a prior subject.
                target = re.split(r"[\d半一二三四五六七八九十两约至后再]", tail)[0]
                if EAR.search(target):
                    subject = True
                elif target and not re.fullmatch("水|烫|熟|匀|透|制|软|大火|小火|中火|片刻|至少|不少于|隔夜|冷水|温水|发", target):
                    subject = False
                if not subject:
                    continue
                times = list(durations(op[0] + tail))
                t = times[0] if times else {}
                high = sum(a["high"] for a in times) if times else None
                if re.match("泡|浸",op[0]) and not times:
                    prior = list(durations(before))
                    if prior:
                        t = prior[-1]
                        high = t["high"]
                yield dict(step=s["id"], line=s["line"], parents=sorted(ancestors[s["id"]]),
                           action=op[0], clause=clause, boiling=boiling,
                           low=t.get("low"), high=high,
                           certain=len(times)==1 and not t.get("conditional") and not re.search("或|可选|约|应当?|建议|例如", clause))
        contexts[s["id"]] = subject


def raw_mix(dish, usage, heat=()):
    """Trace an explicit raw-to-salad action, not just a missing cook time."""
    other = {u["name"] for u in dish["uses"] if not EAR.search(u["name"]) and u["name"] != "水"}
    subjects = {}
    heating = {(e["step"], e["clause"]) for e in heat}
    for index, step in enumerate(dish["steps"]):
        parents = step.get("after", [])
        previous = subjects.get(parents[0]) if len(parents)==1 else None
        subject, raw, heated = previous or (False, False, False)
        if not index and not other:
            subject = True
        for clause in re.split("[，,；;。！？!?：:\n]", re.sub(r"[\s*]", "", step["text"])):
            if EAR.search(clause):
                subject = True
            elif any(n in clause for n in other) and not clause.startswith(("直接", "捞出直接")):
                subject, raw = False, False
            if (step["id"], clause) in heating:
                heated, raw = True, False
            if subject and re.search("已熟|熟黑?木耳|煮熟|焯熟|蒸熟|熟制", clause):
                subject, raw = False, False
                continue
            if not subject or re.search("熟|焯|煮|(?<![无不免])加热|蒸|炒|炖", clause):
                continue
            direct = re.search("直接(?:将|把|用)?(?:生?黑?木耳)?(?:凉拌|冷拌|拌|加.{0,8}拌)", clause)
            raw = raw or bool(re.search("生黑?木耳|[无不免]加热", clause+usage["name"]))
            if (direct and not heated or
                    (raw or re.search("泡发后|浸泡后", clause)) and re.search("凉拌|冷拌|拌匀", clause)):
                return step
        subjects[step["id"]] = subject, raw, heated


def unsafe_ear_step(dish):
    """Exclude only a positively identified other food; unknown targets stay guarded."""
    other = {u["name"] for u in dish["uses"] if not EAR.search(u["name"]) and u["name"] != "水"}
    subjects = {}
    for step in dish["steps"]:
        parents = step.get("after", [])
        unrelated = len(parents) == 1 and subjects.get(parents[0], False)
        for clause in re.split("[，,；;。！？!?：:\n]", step["text"]):
            if EAR.search(clause) or re.search("一起|一同|混合|加入|加上|全部|所有|两者|都可", clause):
                unrelated = False
            elif any(name in clause for name in other):
                # A condiment or garnish mentioned inside a clause does not
                # establish another subject. Require an explicit food or object.
                subject = re.sub(r"^(?:\d+[.、])?(?:将|把|洗净|切好|直接|生吃|生食)*", "", clause)
                unrelated = any(subject.startswith(name) for name in other)
            if RAW.search(clause) and not unrelated:
                return step
        subjects[step["id"]] = unrelated


def check_ear(dish, u, state, answers, issues, holds, questions, reminders):
    traces = list(events(dish))
    common = dict(key=dish["key"], title=dish["title"], binding=u["binding"], name=u["name"])
    text = "。".join(s["text"] for s in dish["steps"])

    def flag(target, message, trace=None, refs=("ear",)):
        target.append(dict(common, line=u["line"], message=message, sources=list(refs),
                           steps=[trace["line"]] if trace else []))

    primary = re.sub("（[^）]*免泡[^）]*）","",text)
    if state == "鲜木耳" or re.search("(?:新鲜|鲜)黑?木耳",primary):
        flag(issues, "北京指引提示慎食鲜木耳。本产品保守阻断鲜木耳自动备菜。")
    if state == "已泡发":
        flag(reminders, "已泡发的干木耳不重复泡。核实时间和储存条件，情况不明或有异味请弃用。")
    if state == "干":
        flag(reminders, "先洗净再少量现泡，冷水不超过2小时，温水不超过1小时，尽快熟制，不建议隔夜。",
             refs=("ear","earSoak"))
    soaks = [e for e in traces if re.match("泡|浸", e["action"])]
    if state == "已泡发" and soaks:
        flag(holds,"已泡发干木耳与原文再次浸泡的步骤不一致，请核对原料和做法。")
    if state == "干" and not soaks:
        flag(holds, "未识别到本份干木耳的泡发步骤，请核对原料和原谱。")
    for event in soaks:
        line = next(s["text"] for s in dish["steps"] if s["id"] == event["step"])
        context = event["clause"]
        refrigerated = "冷藏" in context and not ROOM.search(context)
        mode = ("温水" if "温水" in context else "冷藏" if refrigerated else
                "冷水" if re.search("冷水|凉水", context) else "室温" if ROOM.search(context) else "未知")
        limit = {"温水":3600, "冷水":7200, "室温":7200, "冷藏":86400}.get(mode)
        event.update(mode=mode, limit=limit)
        high = event["high"]
        refs = ("earSoak","ear","soak")
        if high and (high > 86400 or limit and high > limit):
            flag(issues, f"木耳{mode}浸泡时长超过适用上限，停止该方案。", event, refs)
        elif refrigerated and (not high or high > 7200 or OVERNIGHT.search(text)):
            if "密封" not in line:
                flag(holds, "长时冷藏未说明密封条件，先核实，勿自动安排。", event, refs)
            else:
                flag(holds, "二月指引限定密封冷藏不超过24小时，四月指引倡导不隔夜，产品不自动安排隔夜泡发。", event, refs)
        elif not high or not event["certain"] or mode == "未知" and high > 3600:
            flag(holds, "泡发水温或时长未核清，不能默认冷水或密封冷藏。", event, refs)
    if OVERNIGHT.search(text) and re.search("泡|浸",text) and (
            ROOM.search(text) or not any(e.get("mode") == "冷藏" for e in soaks)):
        flag(issues, "禁止常温或无冷藏依据的隔夜泡发，不能靠煮沸补救。", refs=("ear","earSoak"))
    unsafe = unsafe_ear_step(dish)
    if unsafe:
        flag(issues, "原文出现生食或免煮，不可执行。", unsafe)
    if sum(bool(EAR.search(v["name"])) for v in dish["uses"]) > 1:
        flag(holds, "同菜多份木耳，无法确认各步对应的投料。")

    heat = [e for e in traces if e not in soaks]
    precooked = re.search("熟(?:制)?(?:的)?黑?木耳|黑?木耳[（(]?已熟", u["evidence"])
    if (state in ("干", "已泡发") or u["optional"]) and not precooked:
        direct = raw_mix(dish, u, heat)
        if direct:
            flag(issues, "原谱明确用未熟木耳直接拌食，禁止生食，请换菜或修正原谱。", direct)
    cold = dish.get("form") == "凉拌" or re.search("冷拌|凉拌|拌匀|拌汁", text)
    def follows(first, later):
        return first["step"] == later["step"] or first["step"] in later["parents"]

    def short(e):
        return e["certain"] and 60 <= e["low"] <= e["high"] <= 180

    def hydrated(e):
        return state != "干" or any(follows(a,e) and traces.index(a)<traces.index(e) for a in soaks)

    if cold and not heat:
        if not any(i.get("binding")==u["binding"] for i in issues):
            flag(holds, "未找到本份木耳冷拌前彻底熟制的步骤证据，请核对原料和原谱。")
    elif cold and len(heat)==1 and heat[0]["action"] in ("焯","焯烫","煮"):
        e = heat[0]
        if short(e) and (e["boiling"] or e["action"].startswith("焯")) and hydrated(e):
            if state and not issues and not holds:
                identity = token("cooked", u["binding"], state, e)
                answer = answers.get(identity)
                questions.append(dict(common, id=identity, kind="熟透", usage=u["usage"],
                                      line=e["line"], step=e["step"], sources=["ear"],
                                      options=[CONFIRM], answer=answer if answer == CONFIRM else None,
                                      prompt=f"{dish['title']} L{e['line']} 仅有短时焯煮。须核实木耳内部彻底熟透后才可冷拌，不能仅按分钟判断。"))
        else:
            flag(holds, "冷拌前木耳的沸水焯煮条件或时长待核。", e)
    else:
        blanch = [e for e in heat if e["action"].startswith("焯") and short(e) and hydrated(e)]
        cooked = [e for e in heat if e["action"] in ("炒","煮","炖","焖")]
        if not blanch:
            flag(holds, "未找到本份木耳焯水1–3分钟的明确证据。")
        if not any(e["certain"] and e["low"]>=600 and follows(b,e) and heat.index(b)<heat.index(e)
                   for b in blanch for e in cooked):
            flag(holds, "未确认本份木耳经焯后继续炒煮至少10分钟，需核对对象、次序与熟制时长。")
    return traces
