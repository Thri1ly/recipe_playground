"""Resource-aware topological order. No fabricated absolute start or end times."""
from collections import defaultdict
import re

from v13.food import action_text, microwave_action
from .extract import HEAT, actions, batches, durations, token
from .knowledge import knowledge, lookup
from .safety import CLEAN, review

PHASES = ["前置提醒", "洗切分装", "设备与下锅", "临上桌"]
OVENS = {"小烤箱", "烤箱", "空气炸锅", "三明治机"}
SPECIAL = re.compile("电压力锅|高压锅|压力锅|小烤箱|烤箱|三明治机|面包机|榨汁机|电饼铛|电锅|蒸柜|蒸箱|电蒸锅|微波炉|空气炸锅|电饭煲|电饭锅|电磁炉|料理机|破壁机|搅拌机|冰箱")
POT = re.compile("带盖平底锅|带盖炒锅|带盖煮锅|不粘锅|平底锅|炒锅|蒸锅|砂锅|汤锅|煎锅|奶锅|铁锅|炖锅|酱汁锅|煮锅|小锅|锅型待定|锅")
FRY = re.compile(r"爆香|煎|煸|炒|油锅|热锅|油烧热|(?<!耐)热(?:余下|首份|余|\d+汤匙)?"
                 r"(?:花生|橄榄|植物|色拉|芥花籽|芝麻|沙拉)?油")
BLANCH = re.compile("汆|焯|浸烫|烫透|沸水烫")
ATTEND = re.compile("煎|炸|热油|需不断|不停|反复|看火|边煮边|守看|防糊|防焦|上火烤|转动或翻拌")


def pots(text, known, actions, previous=()):
    """Resolve explicit cookware first. A second vessel cannot silently reuse the first."""
    another = re.search("另锅|另起锅|另用热锅", text)
    if another:
        known = known - set(previous)
    explicit = [p for p in POT.findall(text) if p != "锅"]
    if len(explicit) > 1 and re.search("锅或", text):
        explicit = explicit[:1]  # first of two alternative pans
    if not explicit and re.search("油烧热|烧热油", text) and re.search("蘸料|蘸汁", text):
        return ["另锅待核"]
    selected = [next((k for k in sorted(known) if k.endswith(p)), p) for p in explicit]
    if len(known) > 1:
        def matching(*types):
            choices = [p for t in types for p in sorted(known) if p.removeprefix("带盖") == t]
            if choices:
                selected.append(choices[0])

        if BLANCH.search(actions):
            matching("煮锅", "汤锅")
        if "蒸" in actions:
            matching("蒸锅")
        if not explicit:
            if FRY.search(actions):
                matching("炒锅", "煎锅", "平底锅", "不粘锅", "小锅", "汤锅", "煮锅")
            elif re.search("煮|沸|滚", actions) and (not selected or "蒸" in actions and "煮" in actions):
                if "汤" in actions or "汤锅" in previous and "面" not in actions:
                    matching("汤锅", "煮锅")
                else:
                    matching("煮锅", "汤锅")
    if selected:
        return selected
    if another and (len(known) != 1 or known == {"锅"}):
        return ["另锅待核"]
    if not known and re.search("油烧热|烧热油|另起", text):
        return ["另锅待核"]
    if len(known) == 1:
        return list(known)
    if "锅" in known:
        return ["锅"]
    return list(previous) or ["锅"]


def resources(dish, step, previous=()):
    text = action_text(step["text"])
    listed = {n for p in dish["plans"] for n in p["names"]}
    devices = SPECIAL.findall(step["text"].replace("可使用微波炉加热的", ""))
    known = {p for p in listed if POT.fullmatch(p)}
    # A continuation can name only the action. Infer only from an unambiguous plan.
    if microwave_action(text, listed) or ("微波炉" in listed and re.search("继续加热|再热|续热", text)):
        devices.append("微波炉")
    if re.search("预热|烤", text) and len(OVENS & listed) == 1 and not OVENS.intersection(devices):
        devices.extend(OVENS & listed)
    if re.search("(?<!可)冷藏|腌制(?!好)", text):
        devices.append("冰箱")
    if "搅拌机" in listed and re.search("打泥|打成汤泥|打至冰粒|搅打", text):
        devices.append("搅拌机")
    if "烤盘" in listed and "烤盘" in step["text"] and not OVENS.intersection(devices):
        devices.append("烤盘")
    if "面包机" in listed and re.search("设置好档位|自动弹出", text):
        devices.append("面包机")
    if not known:
        automatic = listed & {"电饭锅", "电饭煲", "电锅"}
        steamers = listed & {"蒸柜", "蒸箱", "电蒸锅"}
        if len(automatic) == 1 and re.search("锅内煮|煮粥|煮饭|功率加热|关火", text):
            devices.extend(automatic)
        if len(steamers) == 1 and re.search("蒸(?!出来的)", text):
            devices.extend(steamers)
    devices = list(dict.fromkeys(devices))
    body = SPECIAL.sub(" ", text)
    hot = re.sub("出锅|起锅|蒸出来的|入锅前|锅铲|冲入?沸水|沸水(?=浸泡|浸没)|锅盖备用", " ", body)
    # Laying food in a cold pan reserves it but does not light a burner.
    bare = POT.sub(" ", hot)
    if not HEAT.search(hot) and not FRY.search(hot) and not re.search("调至?[大中小]+火", step["text"]):
        return devices
    loading = re.search("铺|竖排入锅|放入锅，加水", hot)
    if loading and not HEAT.search(bare) and not FRY.search(bare) and not re.search("热锅|锅热|上锅", hot):
        return devices + pots(body, known, bare, previous)
    standalone = set(devices) - {"冰箱", "高压锅", "压力锅", "搅拌机", "破壁机", "料理机"}
    separate_boiling = standalone & (OVENS | {"蒸柜", "电蒸锅"}) and re.search("煮|焖|沸水", bare)
    if standalone and not (BLANCH.search(bare) or FRY.search(bare) or separate_boiling or
                           re.search("另锅|灶|热锅|锅热|入锅|开火", hot)):
        return devices
    return list(dict.fromkeys(devices + ["通用灶", *pots(body, known, bare, previous)]))


def waits(dish, normalized=True):
    cooked = False
    for s in dish["steps"]:
        text = s["text"]
        if not normalized:
            for m in re.finditer(r"(泡|腌|静置|冷藏)(\d+)分钟", text):
                yield dict(key=dish["key"], line=s["line"], text=text, seconds=int(m[2])*60)
            continue
        # Post-cooking rest belongs after heating, never in the advance checklist.
        early = re.sub("结束后按说明静置|浸烫|浸拌|炒至解冻|浸汁稍凉", "", action_text(text))
        if cooked:
            early = early.replace("静置", "")
        cooked |= bool(HEAT.search(early) or microwave_action(text, {"微波炉"}))
        if not re.search(r"浸|泡|腌|静置|冷藏|解冻|醒面|发酵|吐沙", early):
            continue
        events = [d for d in durations(text) if d["kind"] == "提前"]
        if not events and re.search("腌制好的|泡好的|已泡发|泡沫|起泡|气泡|泡椒", text):
            continue
        for event in events or [None]:
            yield dict(key=dish["key"], title=dish["title"], line=s["line"], text=text,
                       seconds=event and event["low"], conditional=event and event["conditional"],
                       step=s["id"])


def topology(nodes):
    """Choose only from a ready set, even on branched graphs with independent roots."""
    pending = {s["id"]: s for s in nodes}
    seen = set()
    while pending:
        ready = [s for s in pending.values() if set(s["after"]) <= seen]
        if not ready:
            raise ValueError("步骤依赖不完整或存在循环，已停止排程")
        node = min(ready, key=lambda s: (min(s["phase"], 2), -s["lead"] if s["phase"] < 2 else 0,
                                        s["order_in_meal"], s["index"], s["id"]))
        seen.add(node["id"])
        del pending[node["id"]]
        yield node


def prepare_nodes(dishes, answers):
    for rank, dish in enumerate(dishes):
        previous, vessels = [], []
        cooked = False
        for i, source in enumerate(dish["steps"]):
            s = dict(source)
            s["devices"] = resources(dish, s, vessels)
            if "通用灶" in s["devices"]:
                vessels = [p for p in s["devices"] if POT.fullmatch(p)]
            s["alternative"] = bool(re.search(r"^(?:也可改用|另可用|或者改用|也可换成)", s["text"]))
            s["durations"] = list(durations(s["text"]))
            if cooked:
                for d in s["durations"]:
                    if d["action"] == "静置":
                        d["kind"] = "等待"
            cooked |= bool(HEAT.search(action_text(s["text"])) or "微波炉" in s["devices"])
            if "干菇" in s["text"] and any(u["name"] == "香菇" and answers.get(u["binding"]) == "鲜湿"
                                         for u in dish["uses"]):
                s["durations"] = [d for d in s["durations"] if d["action"] != "泡"]
            s["order_in_meal"] = rank
            s["lead"] = max((d["low"] for d in s["durations"] if d["kind"] == "提前" and not d["conditional"]), default=0)
            # Reserving a cold pan for staging is still preparation. Its first
            # heat step will additionally claim a burner.
            phase = 2 if any(d != "冰箱" and not POT.fullmatch(d) for d in s["devices"]) else 1
            if s["lead"] and not previous and phase == 1:
                phase = 0
            if i == len(dish["steps"])-1 and not s["devices"]:
                phase = 3
            s["phase"] = max([phase, *[p["phase"] for p in previous if p["id"] in s["after"]]])
            if s["parallel"] and previous:
                s["alongside"] = previous[-1]["id"]
                s["phase"] = previous[-1]["phase"]
            previous.append(s)
            yield s


def timing(ordered, burners, available):
    paths, hands, occupied, device_load = {}, 0, 0, defaultdict(float)
    for s in ordered:
        amounts = [d for d in s["durations"] if not d["conditional"] and not s["alternative"]]
        # Composite steps may contain overlapping sub-actions. Count only one in that case.
        if re.search("期间|同时|并行|另用|另锅|或者|也可", s["text"]):
            amounts = sorted(amounts, key=lambda d: -d["low"])[:1]
        duration = sum(d["low"] for d in amounts)
        paths[s["id"]] = max((paths[p] for p in s["after"]), default=0) + duration
        hands += sum(d["low"] for d in amounts if d["kind"] == "动手")
        # Account for each timed action once. A steam/boil/blend sentence
        # must not charge the blender (or every pan) for both cooking times.
        tools = set(s["devices"]) - {"通用灶", "冰箱"}
        for dev in sorted(tools):
            device_load[dev] += 0
        for d in amounts:
            if d["kind"] == "提前" or "关火" in d["clause"]:
                continue
            target = tools
            stove = "通用灶" in s["devices"]
            if len(tools) > 1:
                local = resources({"plans": [{"names": sorted(tools)}]}, {"text": d["clause"]})
                target = tools.intersection(local)
                if target:
                    stove = "通用灶" in local
                elif not set(local) - {"通用灶", "锅"}:
                    target = tools if "通用灶" not in s["devices"] else set()
            if stove:
                occupied += d["low"]
            for dev in target:
                device_load[dev] += d["low"]
    lower = max([hands, occupied / burners, *paths.values(), *device_load.values()])
    return dict(window_minutes=available, hands_lower_seconds=hands, elapsed_lower_seconds=lower,
                stove_load_seconds=occupied, device_load_seconds=dict(device_load),
                conflict=available is not None and lower > available*60,
                unknown=[s["id"] for s in ordered if not s["durations"] or
                         any(d["conditional"] for d in s["durations"])],
                note="仅计可辨认的明确时长下限，含原方案待核或阻断步骤。未标时动作只排序，不能推断能否准时开饭。")


def interleave(ordered, burners):
    """One serial hands-on sequence. Windows are conditional, never a second active timeline."""
    opportunities, contention = [], []
    def canonical(step):
        return {v.removeprefix("带盖") for v in step["devices"]}

    def allocate(host, task, note):
        shared = canonical(host) & canonical(task)
        stove = "通用灶" in shared
        same = shared - {"通用灶", "冰箱"}
        uncertain = {"锅", "锅型待定", "另锅待核"} & (canonical(host) | canonical(task))
        # Only an explicit parallel instruction can request a distinct spare pot.
        spare = uncertain == {"另锅待核"} and task["key"] == host["key"] and "另锅待核" in task["devices"]
        if same or stove and (burners == 1 or uncertain and not spare):
            contention.append(dict(resource=sorted(same) or ["通用灶"], first=host["id"], next=task["id"], note=note))
            return None
        if stove:
            task["burner"] = 2
        return stove

    busy = {}
    for i, s in enumerate(ordered):
        if s["alternative"]:
            continue
        devices = s["devices"]
        if "通用灶" in devices:
            s.setdefault("burner", 1)
        for dev in devices:
            if dev in ("通用灶", "冰箱"):
                continue
            dev = dev.removeprefix("带盖")
            other = busy.get(dev)
            if other and other["key"] != s["key"]:
                contention.append(dict(resource=dev, first=other["id"], next=s["id"],
                                       note="共用器具，等前菜释放并清洁后再用"))
            busy[dev] = s
        explicit = s.get("alongside")
        if explicit:
            host = next((n for n in ordered[:i] if n["id"] == explicit), None)
            if not host or ATTEND.search(action_text(host["text"])) or not any(d["kind"] in ("等待", "提前") and not d["conditional"]
                                   for d in host["durations"]):
                continue
            group = [s]
            for n in ordered[i+1:]:
                if n["key"] == s["key"] and n["after"] == [group[-1]["id"]]:
                    group.append(n)
            for n in group:
                stove = allocate(host, n, "共用器具或单灶，顺延至释放后")
                if stove is None:
                    break
                opportunities.append(dict(host=host["id"], task=n["id"], evidence=s["parallel"],
                                          note=("须另有干净的锅，未确认则顺延。" if stove else "") +
                                          "原文明确并行。仅在等候时依次动手，火候优先，来不及则顺延。"))
    booked = {o["task"] for o in opportunities} | {o["host"] for o in opportunities}
    for s, n in zip(ordered, ordered[1:]):
        if not any(d["kind"] in ("提前", "等待") and not d["conditional"] and d["low"] >= 60
                   for d in s["durations"]):
            continue
        if ATTEND.search(action_text(s["text"])) or len(set(s["devices"]) - {"通用灶", "冰箱"}) > 1:
            continue
        if s["id"] in booked or s["alternative"]:
            continue
        # Only use an independent, immediately following task, never leapfrog a prerequisite.
        if n["key"] == s["key"] or n["id"] in booked or n["alternative"] or n["phase"] == 3:
            continue
        if allocate(s, n, "共用设备，前项结束后再开始") is None:
            continue
        booked.update((s["id"],n["id"]))
        opportunities.append(dict(host=s["id"], task=n["id"], evidence=[(s["line"], s["text"])],
                                  note="仅在明确等待段穿插下一项，先清洁，需照看时顺延。"))
    return opportunities, contention


def plan_meal(dishes, answers, burners, available, done=()):
    analysis = {d["key"]: review(d, answers) for d in dishes}
    def selected(d):
        r = analysis[d["key"]]
        return dict(d, steps=[r["excerpts"].get(s["id"], s) for s in d["steps"] if s["id"] not in r["skipped"]],
                    uses=[u for u in d["uses"] if u["binding"] not in r["omitted"]])
    def gather(attr):
        return [v for r in analysis.values() for v in r[attr]]
    warnings = gather("issues")
    blocked = {w["key"] for w in warnings}
    pending = ({q["key"] for q in gather("questions") if not q["answer"]} |
               {h["key"] for h in gather("holds")}) - blocked
    unavailable = blocked | pending
    current = {d["key"]: token([u["binding"] for u in d["uses"]],
                               [(q["id"], q["answer"]) for q in analysis[d["key"]]["questions"]])
               for d in dishes}
    # A previously truncated plan must not transfer its "complete" steps or portions.
    for key, r in analysis.items():
        if r["excerpts"]:
            current[key] = token(current[key], {k:s["text"] for k,s in r["excerpts"].items()})
    dishes = [selected(d) for d in dishes]
    all_nodes = list(topology(prepare_nodes(dishes, answers)))
    candidates = [a for dish in dishes for a in actions(dish)]
    groups, refused = batches(candidates)
    prep, by_step = [], defaultdict(list)
    for group in groups:
        parts = group["parts"]
        _, name, cut, hygiene = group["match"]
        active = [a for a in parts if a["source"]["key"] not in unavailable]
        excluded = [dict(key=a["source"]["key"], step=a["step"], title=a["source"]["title"],
                         status="阻断" if a["source"]["key"] in blocked else "待核")
                    for a in parts if a["source"]["key"] in unavailable]
        # Bind progress to the approved state. A legacy pending portion cannot become complete.
        portions = []
        for a in active:
            source = a["source"]
            key = source["key"]
            # Preserve the old identity for dishes that never needed an answer.
            approval = [current[key]] if analysis[key]["questions"] else []
            portions.append(token("cut", cut, hygiene, source["binding"], *approval))
        task_id = token("batch", sorted(portions))
        for a in active:
            by_step[a["step"]].append(task_id)
        profile = lookup(parts[0]["source"])
        wash = "未预洗时先用流水洗净，" if profile["action"].endswith("#流水洗") else ""
        label = f"{name} · {cut} · {hygiene}"
        if active:
            label += "，" + wash + ("按菜分装" if len(active)>1 else "单份处理")
        prep.append(dict(id=task_id if active else None, done=bool(active) and all(x in done for x in portions),
                         portions=portions, completed=[x for x in portions if x in done],
                         label=label, parts=active, excluded=excluded,
                         executable=[a["source"]["binding"] for a in active],
                         note="、".join(e["title"]+" "+e["status"]+"，暂不处理" for e in excluded),
                         merge_opportunity=len(parts)>1, executable_merge=len(active)>1,
                         merged=len(active)>1, phase=1))
    source_waits = [w for d in dishes for w in waits(d)
                    if not ("干菇" in w["text"] and any(u["name"] == "香菇" and
                            answers.get(u["binding"]) == "鲜湿" for u in d["uses"]))]
    for w in source_waits:
        w["conflict"] = (available is not None and "可冷藏" not in w["text"] and
                         bool(w["seconds"] and w["seconds"] > available*60))
        w["blocked"] = w["key"] in blocked
        w["pending"] = w["key"] in pending
    clock = timing(all_nodes, burners, available)
    windows, conflicts = interleave(all_nodes, burners)
    skip = {w["step"]: w["message"] for w in gather("overrides")}
    for n, s in enumerate(all_nodes):
        key = s["key"]
        s["seq"] = n + 1
        s["prep"] = by_step[s["id"]]
        s["task"] = None if key in blocked | pending or s["alternative"] else token(current[key], s["id"], s["text"])
        s["done"] = s["task"] in done
        s["instruction"] = ("阻断，换菜或复核原谱" if key in blocked else "待核，先查看本菜食材或熟制条件" if key in pending
                            else skip.get(s["id"], "按原步骤，已分装的食材勿重复处理"))
        if "original_text" in s and s["task"] and s["id"] not in skip:
            s["instruction"] = "已排除木耳，只执行本行保留的必做部分。"
        if s["alternative"]:
            s["instruction"] = "替代方案，仅作参考，不能与主方案叠加执行。"
        if s["id"] in skip and s["task"]:
            s["instruction"] += " 仅完成其余安全操作。"
    for o in windows:
        o["preview_only"] = any(s["key"] in blocked | pending and s["id"] in (o["host"], o["task"])
                                for s in all_nodes)
    notes = gather("reminders")
    replace = sorted(blocked | {w["key"] for w in source_waits if w["conflict"] and not w["conditional"]})
    if clock["conflict"] and not replace:
        cost = {d["key"]: sum(a["low"] for s in all_nodes if s["key"] == d["key"]
                              for a in s["durations"] if not a["conditional"]) for d in dishes}
        replace.append(max(cost, key=cost.get))
    return dict(phases=PHASES, preparation=prep, order=all_nodes, cuts=candidates, refused=refused,
                opportunities=windows, resources=conflicts, time=clock, waits=source_waits,
                questions=gather("questions"), holds=gather("holds"), reminders=notes, issues=warnings, overrides=gather("overrides"),
                blocked=sorted(blocked), pending=sorted(pending), cleaning=CLEAN, knowledge=analysis,
                sources=knowledge()[4], replace=[dict(key=d["key"], title=d["title"],
                message="换成无需长时间等待且符合厨房限制的菜，或调整开饭时间。"
                if d["key"] not in blocked else "存在安全冲突，请换菜或复核原谱。")
                for d in dishes if d["key"] in replace])
