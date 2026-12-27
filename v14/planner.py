"""Deterministic weekly planning. Persist decisions, re-evaluate all evidence on read."""
from collections import Counter
from datetime import date, timedelta
import json
import secrets
from typing import Literal

from pydantic import Field, model_validator

from v13.build import ALIASES
from v13.food import category
from v13.catalog import FULL_SHA, P, R, digest, label
from v13.risk import assess, canonical
from v13.store import Contract, Names
from .balance import GUIDE, features, role_for, score_meal, structure, vacancies
from .shopping import meal_list, portion, scale, summary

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
    modes: dict[Literal["早餐", "午餐", "晚餐"], Literal["balanced", "single"]] = {}
    minutes: int | None = Field(None, ge=1, le=1440)
    tools_ready: bool = False

    @model_validator(mode="after")
    def ordered(self):
        if len(set(self.meals)) != len(self.meals):
            raise ValueError("餐次不能重复")
        self.meals.sort(key=MEALS.index)
        return self


class Selection(Contract):
    revision: str = Field(min_length=64, max_length=64)
    slot: str = Field(min_length=1, max_length=20)
    ids: list[str] = Field(min_length=1, max_length=10000)


class Change(Contract):
    revision: str = Field(min_length=64, max_length=64)
    action: Literal["generate", "apply", "fill", "pick", "add", "batch", "remove", "swap",
                    "recheck", "lock", "unlock", "clear", "clear_meal"]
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
        saved = state.get("settings", {})
        # Older clients omit modes on apply. Never silently change an existing week's portions.
        modes = saved.get("modes", {meal: "single" for meal in MEALS} if state else {})
        self.settings = settings or Settings.model_validate(saved)
        if "modes" not in self.settings.model_fields_set:
            self.settings = self.settings.model_copy(update={"modes": modes})
        self.dates = {}
        self.roll = state.get("roll", 0)
        self.positions = {}
        for offset in range(7):
            day = (monday + timedelta(days=offset)).isoformat()
            for meal in self.settings.meals:
                self.dates[day + "/" + meal] = monday + timedelta(days=offset)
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
        # Library is immutable for one snapshot. Never cache restrictions or plan decisions.
        if not hasattr(lib, "_meal_features"):
            lib._meal_features = {k: features(lib, k, row) for k, row in lib.rows.items()}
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
                    features=self.lib._meal_features[key], kind=category(row), servings=size,
                    basis=basis, minutes=row["minutes"],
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

    def choose(self, pos, key, explanation, target=None, role=None):
        if key not in self.options:
            raise ValueError("找不到这道菜")
        errors = self.options[key][self.positions[pos]]
        if errors:
            raise ValueError("、".join(errors))
        dishes = self.picks.setdefault(pos, dict(locked=False, dishes=[]))["dishes"]
        if any(d is not target and (d["key"] == key or self.options.get(d["key"], {}).get("family")
                                    == self.options[key]["family"]) for d in dishes):
            raise ValueError("本餐已有这道菜")
        dish = dict(key=key, title=self.options[key]["title"],
                    version=self.versions.get(key, FULL_SHA), rules=RULES, reason=explanation)
        # Local to the saved pick. Removing and re-adding identical food starts new preparation.
        dish["instance"] = secrets.token_hex(16)
        if role:
            dish.update(automatic=True, role=role)
        if target is None:
            dishes.append(dish)
        else:
            dishes[dishes.index(target)] = dish

    def mode(self, pos):
        return self.settings.modes.get(pos.split("/")[1], "balanced")

    def arrange(self, pos, old=(), target=None):
        dishes = self.picks.get(pos, {}).get("dishes", [])
        current = [self.options[d["key"]] for d in dishes if d is not target and d["key"] in self.options]
        if self.mode(pos) == "single":
            if not target and dishes:
                return
            roles = ["单菜"]
        elif target:
            f = self.options.get(target["key"], {}).get("features")
            role = target.get("role")
            if not role or role == "单菜":
                if not f:
                    raise ValueError("原菜已删除，无法判断角色，请移除后补齐")
                role = role_for(f)
            roles = [role]
        else:
            if any(self.conflicts(pos, d) for d in dishes) or len(dishes) >= 4:
                return
            roles = vacancies([x["features"] for x in current])[:4 - len(dishes)]
        previous = {self.options[d["key"]]["family"] for d in old if d["key"] in self.options}
        choices = list(score_meal(self, pos, current, roles, previous, target))
        if target and not choices:
            raise ValueError("没有其他合规同角色菜，已保留原餐位")
        for key, role, reason in choices:
            self.choose(pos, key, reason, target, role)

    def change(self, data):
        action, pos = data.action, data.slot
        if action == "generate":
            old = self.picks
            self.picks = {}
            for p, meal in old.items():
                dishes = meal["dishes"]
                if meal["locked"]:
                    self.picks[p] = meal
                else:
                    # Pre-mode weeks have no automatic marker. Only the old single-pick
                    # ranker used the score prefix. Preserve unrecognized and multi-picks.
                    kept = [d for d in dishes if not d.get("automatic") and
                            (len(dishes) > 1 or "分 · " not in d["reason"])]
                    if kept:
                        self.picks[p] = dict(locked=False, dishes=kept)
            self.roll += 1
            for p in self.positions:
                self.arrange(p, old.get(p, {}).get("dishes", []))
        elif action != "apply":
            if pos not in self.positions:
                raise ValueError("无此餐位")
            meal = self.picks.get(pos)
            dishes = meal["dishes"] if meal else []
            if action in ("lock", "unlock"):
                if not meal or (action == "lock" and any(self.conflicts(pos, d) for d in dishes)):
                    raise ValueError("仅能锁定有效餐位")
                meal["locked"] = action == "lock"
            elif action == "fill" or (action == "swap" and not dishes and not data.key):
                self.arrange(pos)
            elif meal and meal["locked"]:
                raise ValueError("请先解锁该餐")
            elif action == "clear_meal":
                if not data.confirm_drop:
                    raise ValueError("请确认清空整餐")
                self.picks.pop(pos, None)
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
                    self.arrange(pos, [target], target)
                elif action == "recheck":
                    self.choose(pos, data.key, "重新选用当前版本", target)
                elif target:  # remove, or legacy clear on a single dish
                    dishes.remove(target)
                    if not dishes:
                        del self.picks[pos]
        # A changed portion starts a fresh preparation even if the old factor is later restored.
        for position, meal in self.picks.items():
            valid = [d for d in meal["dishes"] if not self.conflicts(position, d)]
            sides = sum(not self.options[d["key"]]["features"]["soup"] for d in valid)
            for d in valid:
                factor = scale({"mode":self.mode(position)}, self.options[d["key"]],
                               self.settings.people, sides)["scale_factor"]
                if d.get("prep_scale", factor) != factor:
                    d["instance"] = secrets.token_hex(16)
                d["prep_scale"] = factor
        # A remove followed by a re-add must invalidate an open shopping list too.
        return json.dumps(dict(settings=self.settings.model_dump(), picks=self.picks, roll=self.roll,
                               edit=secrets.token_hex(16)),
                          ensure_ascii=False, sort_keys=True)

    def missing_reason(self, pos, field, dishes, errors):
        if errors:
            return "先处理失效菜"
        if len(dishes) >= 4:
            return "已满，保留原菜"
        eligible = {x["family"] for x in self.options.values()
                    if not x[self.positions[pos]] and (not field or x["features"][field])}
        if not eligible:
            return "无合规候选，见本时段排除原因"
        positions = list(self.positions)
        here = positions.index(pos)
        for p, meal in self.picks.items():
            near = abs(positions.index(p) - here) <= 1
            too_soon = field == "soup" and abs((self.dates[p] - self.dates[pos]).days) < 2
            if near or too_soon:
                for d in meal["dishes"]:
                    if not self.conflicts(p, d):
                        eligible.discard(self.options[d["key"]]["family"])
        if not eligible:
            return "同汤须间隔至少2天，保留空位" if field == "soup" else "同餐或相邻餐已有，保留空位"
        return None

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
            valid = []
            for dish, pick in zip(dishes, selection.get("dishes", [])):
                if dish["valid"]:
                    opt = self.options[dish["key"]]
                    f = opt["features"]
                    dish.update(role=pick.get("role", role_for(f)), automatic=pick.get("automatic", False),
                                family=opt["family"])
                    valid.append(f)
            mode = self.mode(pos)
            missing = vacancies(valid) if mode == "balanced" else ([] if valid else ["单菜"])
            if mode == "balanced":
                for field, role in (("protein", "蛋白"), ("vegetable", "蔬菜")):
                    if role not in missing and not any(f[field] for f in valid):
                        missing.append(role)
            notes, open_roles = [], []
            for role in missing:
                field = {"蛋白":"protein", "蔬菜":"vegetable", "汤":"soup", "互补":"side"}.get(role)
                why = self.missing_reason(pos, field, dishes, errors)
                if why is None:
                    open_roles.append(role)
                else:
                    notes.append(f"缺{role} · {why}")
            slots.append(dict(id=pos, mode=mode, missing=missing, open_roles=open_roles,
                              notes=notes, structure=structure(valid),
                              date=day, meal=meal, period=period, dishes=dishes,
                              locked=selection.get("locked", False), errors=errors,
                              complete=not missing and not errors, valid=bool(dishes) and not errors,
                              key=first.get("key"),
                              title=first.get("title"), reason=first.get("reason")))
        public = [x for x in self.options.values() if not x["private"]]
        soups = [x for x in self.options.values() if x["features"]["soup"]]
        pool = {period: len({x["family"] for x in soups if not x[period]})
                for period in ("weekday", "weekend")}
        pool.update(total=len({x["family"] for x in soups}), recipes=len(soups))
        uses = {}
        for slot in slots:
            for d in slot["dishes"]:
                if d["valid"] and self.options[d["key"]]["features"]["soup"]:
                    uses.setdefault(d["family"], []).append(slot["id"])
        reused = {name: locations for name, locations in uses.items() if len(locations) > 1}
        for name, locations in reused.items():
            for slot in slots:
                if slot["id"] in locations[1:]:
                    slot["notes"].append(f"本周复用汤 · {name} · 请核对间隔，手选不受自动排期限制")
        return dict(guide=GUIDE, soup_pool=pool, repeated_soups=reused,
                    coverage=dict(reliable=sum(bool(x["servings"]) for x in public), total=len(public)),
                    start=self.monday.isoformat(), settings=self.settings.model_dump(), roll=self.roll,
                    kitchen=self.kitchen, slots=slots, options=self.options, excluded=excluded,
                    **summary(self.lib, slots, self.settings.people, self.stock, self.options,
                              self.kitchen.ingredients))


def load_plan(store, library, start, expected, change=None):
    monday = monday_of(start)
    context = store.week_context(start)
    snapshot, kitchen, saved, generation = context

    def revision(data):
        return digest(json.dumps([RULES, start, snapshot.revision, kitchen.model_dump(), generation, data],
                                 sort_keys=True))

    if expected is not None and expected != revision(saved):
        raise ValueError("档案、食谱或本周已变化，请刷新后重试")
    planner = Planner(library(snapshot), kitchen, monday, json.loads(saved or "{}"),
                      change and change.settings, change and change.confirm_drop)
    return planner, context, revision


def weekly(store, library, start, change=None):
    planner, context, revision = load_plan(store, library, start, change and change.revision, change)
    saved = planner.change(change) if change else context[2]
    result = dict(**planner.render(), revision=revision(saved), saved=saved is not None,
                  kitchen_revision=planner.kitchen.revision)
    if change:
        store.save_week(start, saved, context)
    return result


def shopping(store, library, start, slot, revision, ids=None):
    planner, context, _ = load_plan(store, library, start, revision)
    if slot not in planner.positions:
        raise ValueError("请选择本周已启用的餐次")
    rows = meal_list(planner.render(), slot, revision)
    if ids is None:
        return rows
    allowed = {row["id"]: row["name"] for row in rows["items"] + rows["pending"]}
    if not ids or len(set(ids)) != len(ids) or not set(ids) <= allowed.keys():
        raise ValueError("请重新勾选本餐清单中的有效食材")
    added = store.add_ingredients(start, context, [allowed[i] for i in ids])
    return dict(added=added, skipped=len(ids)-len(added))
