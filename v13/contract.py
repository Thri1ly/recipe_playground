"""One extraction contract for the host, the offline parser and future API clients."""
import re
from datetime import datetime, timezone
from typing import Annotated, Literal
from urllib.parse import urlsplit

from pydantic import Field, StringConstraints, model_validator
import pantry

from .store import Contract, Name

Line = Annotated[int, Field(ge=1)]
Text = Annotated[str, StringConstraints(min_length=1, max_length=100_000,
                                        pattern=r"^[^\x00-\x08\x0b\x0c\x0e-\x1f\x7f]+$")]


class Source(Contract):
    text: Text
    url: str | None = Field(None, max_length=2048)
    fetched_at: str | None = Field(None, max_length=48)

    @model_validator(mode="after")
    def provenance(self):
        if self.url is None and self.fetched_at is None:
            return self
        if not self.url or not self.fetched_at:
            raise ValueError("URL 和带时区的获取时间须成对提供")
        # Metadata only. No HTTP, file or DNS resolution in the pipeline.
        u = urlsplit(self.url)
        host = u.hostname or ""
        if (not self.url.startswith("https://") or u.netloc.lower() != host or u.query or u.fragment
                or not re.fullmatch(r"(?:[a-z0-9][a-z0-9-]{0,62}\.)+[a-z]{2,63}", host)
                or host.endswith((".internal", ".local", ".localhost", ".lan", ".home", ".arpa"))
                or re.search(r"[\s\\<>\x00-\x1f]", self.url)):
            raise ValueError("仅保存公开 HTTPS 网址，不接受认证、参数、端口、IP 或本地域名")
        stamp = datetime.fromisoformat(self.fetched_at)
        if stamp.tzinfo is None or stamp > datetime.now(timezone.utc):
            raise ValueError("获取时间需要时区且不能在未来")
        return self


class Ref(Contract):
    line: Line
    text: Name


class Ingredient(Ref):
    amount: Name | None = None
    choice: Name | None = None
    optional: bool = False


class Step(Contract):
    line: Line
    text: str = Field(min_length=1, max_length=2000)


def clean_step(s):
    s = re.sub(r"^\s*(做法|操作|步骤)\s*[:：]\s*", "", s)
    return re.sub(r"^\s*(?:(?:步骤\s*)?\d+\s*[.、）):：]\s*|[-*]\s+)", "", s).strip()


def options(s):
    return re.split(r"\s*(?:或者|或|/|二选一)\s*", s)


class Draft(Contract):
    extractor: Literal["host-llm", "local-rule", "manual"]
    source: Source
    title: Ref
    ingredients: list[Ingredient] = Field(min_length=1, max_length=100)
    equipment: list[Ref] = Field(default_factory=list, max_length=50)
    steps: list[Step] = Field(min_length=1, max_length=100)

    @model_validator(mode="after")
    def evidence(self):
        lines = self.source.text.splitlines()
        for ref in [self.title, *self.ingredients, *self.equipment, *self.steps]:
            if ref.line > len(lines) or ref.text not in lines[ref.line-1] or not ref.text.strip():
                raise ValueError(f"L{ref.line} 未找到逐字原文")
        if self.title.text != title_text(lines[self.title.line-1]):
            raise ValueError("请单列菜名，不能从标题截取局部词")
        for event in self.ingredients:
            raw = lines[event.line-1]
            if event.optional and not re.search("可选|可省|可不加|按需", raw):
                raise ValueError(f"L{event.line} 未找到可选标记")
            term = re.escape(event.text)
            amount = re.escape(event.amount) if event.amount else None
            if amount:
                term = rf"(?:{term}\s*[:：]?\s*{amount}|{amount}\s*{term})"
            if (event.line == self.title.line or event.line in {s.line for s in self.steps} or
                    not re.search(rf"(?<![\w.]){term}(?![\w.])", raw)):
                raise ValueError(f"L{event.line} 需完整食材词及紧邻的原量，请勿从菜名或其他词截取")
            choices = options(event.text)
            if len(choices) > 1 and event.choice not in choices:
                raise ValueError(f"L{event.line} 需从原文明确选择一项")
            if len(choices) == 1 and event.choice is not None:
                raise ValueError("没有备选项时不得改名")
        if len({(i.line, i.text) for i in self.ingredients}) != len(self.ingredients):
            raise ValueError("同一行的投料重复")
        prev = 0
        for step in self.steps:
            if (step.line <= prev or step.line == self.title.line
                    or clean_step(lines[step.line-1]) != step.text):
                raise ValueError("步骤须按原文行序逐行保留正文")
            prev = step.line
        return self


def title_text(line):
    return re.sub(r"^#*\s*(?:菜名[：:]\s*)?", "", line.strip()).removesuffix("的做法").strip()


# Narrow grammar. Fail visibly instead of silently treating a paragraph as ingredients.
QTY = r"(?:\d+(?:\.\d+)?(?:\s*[-~至]\s*\d+(?:\.\d+)?)?|[一二两三四五六七八九十半])\s*(?:克|千克|毫升|升|kg|g|ml|L|片|瓣|块|根|条|个|斤|勺|颗|份)|适量|少许"
SECTION = re.compile(r"^(食材|原料|用料|厨具|工具|做法|操作|步骤)\s*[:：]?\s*(.*)$")


def offline(text: str):
    """Parse a pasted, sectioned list. Same evidence validation as the LLM path."""
    data = dict(source=Source(text=text), extractor="local-rule", ingredients=[], equipment=[], steps=[])
    section = ""
    for n, line in enumerate(text.splitlines(), 1):
        s = line.strip().lstrip("#").strip()
        if not s:
            continue
        if "title" not in data:
            data["title"] = Ref(line=n, text=title_text(s))
            continue
        if m := SECTION.fullmatch(s):
            section, s = m.groups()
            if not s:
                continue
        if section in ("做法", "操作", "步骤"):
            # A labelled citation remains in the raw extract with its line number.
            if re.match(r"^(?:来源说明|出处|来源)\s*[:：]",s):
                continue
            data["steps"].append(Step(line=n, text=clean_step(line)))
            continue
        if not section:
            raise ValueError(f"L{n} 请使用食材、厨具、步骤分段或改用结构化提取")
        for part in re.split(r"[,，、;；]", s.lstrip("-* ")):
            part = part.strip()
            if section in ("工具", "厨具"):
                data["equipment"].append(Ref(line=n, text=part))
                continue
            m = re.fullmatch(rf"([一-鿿]+?)\s*({QTY})?", part)
            if not m:
                match = re.fullmatch(rf"(.+?)\s*({QTY})?", part)
                if match and (pantry.lookup(match[1]) or pantry.norm(match[1]) in pantry.ambiguous()):
                    m = match
            if not m or re.search("或者|可选|适量.+|少许.+", part):
                raise ValueError(f"L{n} 无法可靠拆分用料，请人工修订")
            data["ingredients"].append(Ingredient(line=n, text=m[1], amount=m[2]))
    return Draft.model_validate(data)
