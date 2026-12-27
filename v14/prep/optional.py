"""Resolve a wood-ear option only when the source gives a separable branch."""
import re

from .ear import EAR
from .extract import token

OMIT = "本餐不选用"
USE = "选用"
FOOD = r"(?:干|湿|鲜|黑|生|已泡发的?)*木耳"
ABSENCE = r"(?:本餐|这次|本次|此处|本菜|今天)?(?:不放|不加|不选用|不使用|未选用|未使用|省略|不用)"
ABSENT = re.compile(rf"(?:{ABSENCE}{FOOD}|{FOOD}{ABSENCE})")
ALTERNATIVE = re.compile(r"（(?:新鲜|鲜)?湿木耳免泡）")
SEP = r"[，,；;。:：.!！]"
CONDITION = rf"(?:若|如|如果)(?:要|有)?(?:选用|使用|加|放|用){FOOD}{SEP}?"
OBJECT = rf"(?:将|把)?{FOOD}"
CUT = r"(?:洗净后?)?切(?:成)?(?:细丝|丝|片|块|碎)"
# Only a complete, single-object expression can be removed. No open-ended tails.
ACTION = rf"(?:{OBJECT}(?:{CUT}|洗净|(?:直接)?(?:拌匀|凉拌|冷拌|生吃|生食)|沸水焯\d+分钟后凉拌)|(?:(?:将|把)其)?{CUT})"
OPTION = CONDITION + ACTION
PREFIX = re.compile(rf"{OPTION}{SEP}*(?P<rest>.+)")
SUFFIX = re.compile(rf"(?P<rest>.+?){SEP}+{OPTION}")
UNCONDITIONAL = re.compile(
    rf"(?:无论|不论|不管)(?:是否(?:选用|使用|加|放|用)|选不选用?|如何)(?:{FOOD})?{SEP}*")
REQUIRED_ACTION = re.compile(r"煮|炒|炖|焖|蒸|煎|烤|加热|冷藏|装盘|盛出|洗净|切片|切丝")
UNCLEAR = re.compile(r"若|如果|可选|否则|视情况|也可|不用|不必|无需|可以|任选|仅在|它|将其|把其|该料|上述"
                     r"|一起|一同|二者|两者|全部|耳丝|耳片|混合|该食材")


def remaining(step, terminal):
    """None = unresolved, empty = optional-only leaf, otherwise a required excerpt."""
    text = step.rstrip("。.!！")
    if terminal and re.fullmatch(OPTION, text):
        return ""
    first = PREFIX.fullmatch(text)
    match = first or SUFFIX.fullmatch(text)
    if not match:
        return None
    rest = match["rest"].lstrip("，,；;。:：.!！")
    # An omitted subject after a condition may still belong to the optional branch.
    # Only a definite return to a required operation can end that scope.
    scope = UNCONDITIONAL.match(rest)
    if first and not scope:
        return None
    if scope and EAR.search(scope[0]):
        rest = rest[scope.end():]
    if not REQUIRED_ACTION.search(rest) or EAR.search(rest) or UNCLEAR.search(rest):
        return None
    return rest


def resolve(dish, answers):
    required = [u for u in dish["uses"] if not u["optional"] and EAR.search(u["name"])]
    optional = [u for u in dish["uses"] if u["optional"] and EAR.search(u["name"])]
    if not optional:
        return dish, [], []
    questions, omitted = [], []
    steps = dish["steps"]
    for u in optional:
        # A dry recipe's parenthetical soaking exception does not select the wet substitute.
        if (required and u["name"] == "湿木耳" and "替代" in u["evidence"]
                and any(ALTERNATIVE.search(s["text"]) for s in steps)
                and not any("湿木耳" in ALTERNATIVE.sub("",s["text"]) for s in steps)):
            omitted.append(u["binding"])
            continue
        texts = [re.sub(r"^\d+[.、]\s*|\s+", "", s["text"]) for s in steps]
        mentions = [i for i,t in enumerate(texts) if EAR.search(t)]
        clauses = [c for i in mentions for c in re.split("[，,；;。！？!?]", texts[i]) if EAR.search(c)]
        if clauses and all(ABSENT.fullmatch(c) for c in clauses):
            omitted.append(u["binding"])
            continue
        rest = None
        if len(optional) == 1 and not required and len(mentions) == 1:
            index = mentions[0]
            step = steps[index]
            leaf = (index == len(steps)-1 and index > 0 and
                    all(step["id"] not in s.get("after", []) for s in steps))
            rest = remaining(texts[index], leaf)
            if rest and any(v["optional"] and v["name"] in rest for v in dish["uses"]):
                rest = None
        options = [USE]
        unmentioned = (not mentions and any(not v["optional"] for v in dish["uses"]) and
                       not any(UNCLEAR.search(t) or re.search("选用|配料|如用|如加", t) for t in texts))
        if rest is not None or unmentioned:
            options.append(OMIT)
        identity = token("optional-ear", u["binding"])
        value = answers.get(identity)
        answer = value if value in options else None
        prompt = (f"不选用时只排除木耳动作，L{step['line']} 的必做部分仍须完成。" if rest else
                  f"不选用时排除 L{step['line']} 整步，该分支不得执行。原谱仅供核对。" if rest == "" else
                  "原谱没有单列该料。请核实本餐是否选用。" if unmentioned else
                  "原谱无法安全拆开该料的步骤。不选用时请先修正原谱或换菜。")
        questions.append(dict(id=identity, kind="选用", key=u["key"], title=u["title"],
                              usage=u["usage"], line=u["line"], name=u["name"],
                              step=step["id"] if rest is not None else None, prompt=prompt,
                              options=options, answer=answer))
        if answer == OMIT:
            omitted.append(u["binding"])
            if rest == "":
                steps = steps[:-1]
            elif rest:
                steps = list(steps)
                steps[index] = dict(step, original_text=step["text"], text=rest)
    if not omitted:
        return dish, questions, []
    return dict(dish, steps=steps, uses=[u for u in dish["uses"] if u["binding"] not in omitted]), questions, omitted
