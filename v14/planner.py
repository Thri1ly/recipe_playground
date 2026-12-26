"""Deterministic weekly planning. Persist decisions, re-evaluate all evidence on read."""
from collections import Counter
from datetime import date, timedelta
import json
from typing import Literal

from pydantic import Field, model_validator

from v13.build import ALIASES
from v13.food import category
from v13.catalog import FULL_SHA, P, R, digest, label
from v13.risk import assess, canonical
from v13.store import Contract, Names
from .shopping import portion, summary

MEALS = ("早餐", "午餐", "晚餐")
RULES = "1.4.1"
HINTS = {
    "忌口或过敏原冲突": "另选不冲突的菜",
    "忌口或过敏原未知": "核对原料清单和标签，未知过敏原不能放行",
    "无可核实厨具方案": "核实完整设备方案与厨房档案",
    "缺少厨具": "检查现有厨具或换做法",
    "总时长未知": "选择有明确总时长的菜",
    "超出工作日上限": "如时间允许可调整分钟上限",
}


class Settings(Contract):
    people: int = Field(2, ge=1, le=50)
    meals: list[Literal["早餐", "午餐", "晚餐"]] = Field(default=["午餐", "晚餐"], min_length=1, max_length=3)
    minutes: int | None = Field(None, ge=1, le=1440)
    tools_ready: bool = False

    @model_validator(mode="after")
    def ordered(self):
        if len(set(self.meals)) != len(self.meals):
            raise ValueError("餐次不能重复")
        self.meals.sort(key=MEALS.index)
        return self


class Change(Contract):
    revision: str = Field(min_length=64, max_length=64)
    action: Literal["generate", "apply", "pick", "add", "batch", "remove", "swap", "recheck", "lock", "unlock", "clear"]
    settings: Settings | None = None
    slot: str | None = Field(None, max_length=20)
    key: str | None = Field(None, min_length=1, max_length=64)
    keys: Names | None = None
    confirm_drop: bool = False

    @model_validator(mode="after")
    def check_action(self):
        if self.action == "batch":
            if not self.keys or len(set(self.keys)) != len(self.keys) or self.key is not None:
                raise ValueError("一次至少选一道菜，不能重复或混用单选")
        elif self.keys is not None:
            raise ValueError("多选需要使用批量添加")
        global_action = self.action in ("apply", "generate")
        if global_action == bool(self.slot) or (not global_action and self.settings is not None):
            raise ValueError("请分别修改周设置和餐位")
        if self.action != "swap" and (self.action in ("pick", "add", "remove", "recheck")) != bool(self.key):
            raise ValueError("请核对操作和食谱编号")
        return self


def monday_of(start):
    monday = date.fromisoformat(start)
    if monday.weekday() or start != monday.isoformat() or monday.year >= 9999:
        raise ValueError("请选择周一作为起始日期")
    return monday


def family(lib, rec):
    g = lib.graph
    dish = g.value(rec, R.realizesDish)
    return label(g, g.value(dish, P.alignedDish) or dish)


class Planner:
    def __init__(self, lib, kitchen, monday, state, settings=None, confirm_drop=False):
        self.lib, self.kitchen, self.monday = lib, kitchen, monday
        self.settings = settings or Settings.model_validate(state.get("settings", {}))
        self.roll = state.get("roll", 0)
        self.positions = {}
        for offset in range(7):
            day = (monday + timedelta(days=offset)).isoformat()
            for meal in self.settings.meals:
                self.positions[day + "/" + meal] = "weekday" if offset < 5 else "weekend"
        self.picks = {}
        for pos, meal in state.get("picks", {}).items():
            # Older weeks stored a single dish and its lock together. Upgrade in memory only.
            if "dishes" not in meal:
                meal = dict(locked=meal["locked"], dishes=[{k: v for k, v in meal.items() if k != "locked"}])
            if pos in self.positions:
                self.picks[pos] = meal
            elif meal["locked"]:
                raise ValueError("取消该餐次前，请先解锁其中的锁餐")
            elif not confirm_drop:
                raise ValueError("取消餐次会移除其中的菜，请先确认")
        self.stock = {canonical(i) for i in kitchen.ingredients} if kitchen.enabled else set()
        self.tools = {ALIASES[R.Equipment].get(i, i) for i in kitchen.equipment} if kitchen.enabled else set()
        self.foods = {}
        self.options = {}
        self.versions = {**lib.catalog.versions}
        self.versions.update({e.key: digest(e.triples + e.payload) for e in lib.snapshot.entries})
        for key, row in lib.rows.items():
            self.options[key] = self.inspect(key, row)

    def inspect(self, key, row):
        rec = P[key] if row["private"] else R[key]
        self.foods[key] = {canonical(i["name"]) for i in row["ingredients"] if not i["optional"]}
        checks = assess(self.lib.graph, rec, self.kitchen)
        effective = checks["personal_override" if self.kitchen.enabled else "public_conservative"]
        errors = []
        if effective["status"] in ("冲突", "未知"):
            errors.append("忌口或过敏原" + effective["status"])
        if self.settings.tools_ready:
            complete = [set(p["names"]) for p in row["plans"] if p["complete"] and p["names"]]
            if not complete or not self.tools:
                errors.append("无可核实厨具方案")
            elif not any(names <= self.tools for names in complete):
                errors.append("缺少厨具")
        weekday = errors.copy()
        if self.settings.minutes is not None:
            if not row["minutes"]:
                weekday.append("总时长未知")
            elif row["minutes"] > self.settings.minutes:
                weekday.append("超出工作日上限")
        size, basis = portion(self.lib.graph, rec)
        return dict(key=key, title=row["title"], family=family(self.lib, rec), private=row["private"],
                    kind=category(row), servings=size, basis=basis, minutes=row["minutes"],
                    public=checks["public_conservative"]["status"], personal=checks["personal_override"]["status"],
                    weekday=weekday, weekend=errors, evidence=(effective["hits"] + effective["unknown"])[:3])

    def conflicts(self, pos, pick):
        key = pick["key"]
        if key not in self.options:
            return ["食谱已删除或替换"]
        errors = self.options[key][self.positions[pos]].copy()
        if pick["version"] != self.versions.get(key, FULL_SHA):
            errors.append("食谱已修改，请重新选择")
        if pick["rules"] != RULES:
            errors.append("规则已更新，请重新选择")
        return errors

    def choose(self, pos, key, explanation, target=None):
        if key not in self.options:
            raise ValueError("找不到这道菜")
        errors = self.options[key][self.positions[pos]]
        if errors:
            raise ValueError("、".join(errors))
        dishes = self.picks.setdefault(pos, dict(locked=False, dishes=[]))["dishes"]
        if any(d["key"] == key and d is not target for d in dishes):
            raise ValueError("本餐已有这道菜")
        dish = dict(key=key, title=self.options[key]["title"],
                    version=self.versions.get(key, FULL_SHA), rules=RULES, reason=explanation)
        if target is None:
            dishes.append(dish)
        else:
            dishes[dishes.index(target)] = dish

    def best(self, pos, previous=None, swap=False, target=None):
        chosen = {d["key"] for d in self.picks.get(pos, {}).get("dishes", [])}
        valid = [(p, self.options[d["key"]]) for p, meal in self.picks.items() for d in meal["dishes"]
                 if d is not target and not self.conflicts(p, d)]
        families = Counter(x["family"] for _, x in valid)
        kinds = Counter(x["kind"] for _, x in valid)
        positions = list(self.positions)
        adjacent = [x for p, x in valid if abs(positions.index(p) - positions.index(pos)) == 1]
        shared = set().union(*(self.foods[x["key"]] for _, x in valid)) - {"盐", "水", "食用油", "油"}
        ranked = []
        for key, opt in self.options.items():
            if opt[self.positions[pos]] or key in chosen:
                continue
            kind, dish = opt["kind"], opt["family"]
            stock = sorted(self.foods[key] & self.stock)
            reuse = sorted(self.foods[key] & shared)
            scores = {
                "类别轮换": (12 if kind in ("荤菜", "蔬菜", "汤", "主食") else
                         -60 if kind == "点心饮品或调料" else 0) - 4 * kinds[kind],
                "相邻同类": -6 * sum(x["kind"] == kind for x in adjacent),
                "份数明确": 4 if opt["servings"] else 0,
                "库存 " + "、".join(stock): min(len(stock), 3) * 3,
                "共用 " + "、".join(reuse): min(len(reuse), 3) * 2,
                "本周同菜": -100 * families[dish],
                "相邻同菜": -10000 if any(x["family"] == dish for x in adjacent) else 0,
                "原餐位同菜": -40 if previous in self.options and self.options[previous]["family"] == dish else 0,
            }
            score = sum(scores.values())
            why = " · ".join(f"{k} {v:+}" for k, v in scores.items() if v)
            tie = digest(f"{pos}|{self.roll}|{key}")
            ranked.append((score, tie, key, f"{score} 分 · {kind} · {why or '基础分'}"))
        if not ranked:
            if swap:
                raise ValueError("没有其他合规菜，已保留原餐位")
            return
        _, _, key, reason = max(ranked)
        self.choose(pos, key, reason, target)

    def change(self, data):
        action, pos = data.action, data.slot
        if action == "generate":
            old = self.picks
            self.picks = {p: x for p, x in old.items() if x["locked"] or len(x["dishes"]) > 1}
            self.roll += 1
            for p in self.positions:
                if p not in self.picks:
                    self.best(p, old[p]["dishes"][0]["key"] if p in old else None)
        elif action != "apply":
            if pos not in self.positions:
                raise ValueError("无此餐位")
            meal = self.picks.get(pos)
            dishes = meal["dishes"] if meal else []
            if action in ("lock", "unlock"):
                if not meal or (action == "lock" and any(self.conflicts(pos, d) for d in dishes)):
                    raise ValueError("仅能锁定有效餐位")
                meal["locked"] = action == "lock"
            elif meal and meal["locked"]:
                raise ValueError("请先解锁该餐")
            elif action == "batch":
                # Work on a separate list, publish only after every normal check.
                if any(self.conflicts(pos,d) for d in dishes):
                    raise ValueError("请先重核或移除本餐待处理的菜")
                self.picks[pos] = dict(locked=False,dishes=list(dishes))
                try:
                    for key in data.keys:
                        self.choose(pos,key,"手动选菜")
                except ValueError:
                    if meal:
                        self.picks[pos] = meal
                    else:
                        del self.picks[pos]
                    raise
            elif action in ("pick", "add"):
                self.choose(pos, data.key, "手动选菜")
            else:
                if not data.key and len(dishes) > 1:
                    raise ValueError("本餐有多道菜，请指定其中一道")
                target = next((d for d in dishes if not data.key or d["key"] == data.key), None)
                if data.key and not target:
                    raise ValueError("本餐没有这道菜")
                if action == "swap":
                    self.best(pos, target and target["key"], swap=True, target=target)
                elif action == "recheck":
                    self.choose(pos, data.key, "重新选用当前版本", target)
                elif target:  # remove, or legacy clear on a single dish
                    dishes.remove(target)
                    if not dishes:
                        del self.picks[pos]
        return json.dumps(dict(settings=self.settings.model_dump(), picks=self.picks, roll=self.roll),
                          ensure_ascii=False, sort_keys=True)

    def render(self):
        slots, excluded = [], {}
        for period in ("weekday", "weekend"):
            counts = Counter(e for x in self.options.values() for e in x[period])
            excluded[period] = dict(available=sum(not x[period] for x in self.options.values()),
                                    reasons=[dict(name=e, count=n, hint=HINTS[e]) for e, n in sorted(counts.items())])
        for pos, period in self.positions.items():
            day, meal = pos.split("/")
            selection = self.picks.get(pos, {})
            dishes = []
            for pick in selection.get("dishes", []):
                errors = self.conflicts(pos, pick)
                dishes.append(dict(key=pick["key"], title=pick["title"], reason=pick["reason"],
                                   valid=not errors, errors=errors))
            # Keep first-dish fields for existing readers of single-dish weeks.
            first = dishes[0] if dishes else {}
            errors = list(dict.fromkeys(e for d in dishes for e in d["errors"]))
            slots.append(dict(id=pos, date=day, meal=meal, period=period, dishes=dishes,
                              locked=selection.get("locked", False), errors=errors,
                              valid=bool(dishes) and not errors, key=first.get("key"),
                              title=first.get("title"), reason=first.get("reason")))
        public = [x for x in self.options.values() if not x["private"]]
        return dict(coverage=dict(reliable=sum(bool(x["servings"]) for x in public), total=len(public)),
                    start=self.monday.isoformat(), settings=self.settings.model_dump(), roll=self.roll,
                    kitchen=self.kitchen, slots=slots, options=self.options, excluded=excluded,
                    **summary(self.lib, slots, self.settings.people, self.stock))


def weekly(store, library, start, change=None):
    monday = monday_of(start)
    context = store.week_context(start)
    snapshot, kitchen, saved = context

    def revision(data):
        return digest(json.dumps([RULES, start, snapshot.revision, kitchen.model_dump(), data], sort_keys=True))

    if change and change.revision != revision(saved):
        raise ValueError("档案、食谱或本周已变化，请刷新后重试")
    planner = Planner(library(snapshot), kitchen, monday, json.loads(saved or "{}"),
                      change and change.settings, change and change.confirm_drop)
    if change:
        saved = planner.change(change)
    result = dict(**planner.render(), revision=revision(saved), saved=saved is not None)
    if change:
        store.save_week(start, saved, context)
    return result
