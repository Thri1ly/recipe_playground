"""Resolve a wood-ear option only when the source gives a separable branch."""
import re

from .ear import EAR
from .extract import token

OMIT = "本餐不选用"
USE = "选用"
FOOD = r"(?:干|湿|鲜|黑|生|已泡发的?)*木耳"
ABSENCE = r"(?:本餐|这次|本次|此处|本菜|今天)?(?:不放|不加|不选用|不使用|未选用|未使用|省略|不用)"
ABSENT = re.compile(rf"(?:{ABSENCE}{FOOD}|{FOOD}{ABSENCE})")
CONDITION = re.compile(r"^(?:若|如|如果)(?:要|有)?(?:选用|使用|加|放|用)" + FOOD + "[，,:：]")
ALTERNATIVE = re.compile(r"（(?:新鲜|鲜)?湿木耳免泡）")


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
        texts = [re.sub(r"^[\d.、\s]+|\s+", "", s["text"]) for s in steps]
        mentions = [i for i,t in enumerate(texts) if EAR.search(t)]
        clauses = [c for i in mentions for c in re.split("[，,；;。！？!?]", texts[i]) if EAR.search(c)]
        if clauses and all(ABSENT.fullmatch(c) for c in clauses):
            omitted.append(u["binding"])
            continue
        # Never drop a shared step or a predecessor of other operations.
        separate = (len(optional) == 1 and not required and len(steps) > 1 and
                    mentions == [len(steps)-1] and CONDITION.match(texts[-1]) and
                    not re.search("[；;。！？!?]", texts[-1].rstrip("。")) and
                    all(steps[-1]["id"] not in s.get("after", []) for s in steps) and
                    not any(v["name"] in texts[-1] for v in dish["uses"] if v != u))
        options = [USE]
        if separate or (not mentions and any(not v["optional"] for v in dish["uses"])):
            options.append(OMIT)
        identity = token("optional-ear", u["binding"])
        value = answers.get(identity)
        answer = value if value in options else None
        prompt = (f"不选用时排除 L{steps[-1]['line']} 整步，该分支不得执行。原谱仅供核对。" if separate else
                  "原谱没有单列该料。请核实本餐是否选用。" if not mentions else
                  "原谱无法安全拆开该料的步骤。不选用时请先修正原谱或换菜。")
        questions.append(dict(id=identity, kind="选用", key=u["key"], title=u["title"],
                              usage=u["usage"], line=u["line"], name=u["name"],
                              step=steps[-1]["id"] if separate else None, prompt=prompt,
                              options=options, answer=answer))
        if answer == OMIT:
            omitted.append(u["binding"])
            if separate:
                steps = steps[:-1]
    if not omitted:
        return dish, questions, []
    return dict(dish, steps=steps, uses=[u for u in dish["uses"] if u["binding"] not in omitted]), questions, omitted
