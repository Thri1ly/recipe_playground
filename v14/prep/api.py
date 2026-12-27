"""A full-slot read model, sparse two-day attention feed and revisioned sparse updates."""
from datetime import date, timedelta
import json
import secrets
from typing import Annotated

from pydantic import Field

from v13.store import Contract
from v14.planner import load_plan

Clock = Annotated[str, Field(pattern=r"^(?:[01]\d|2[0-3]):[0-5]\d$")]
Id = Annotated[str, Field(pattern="^[a-f0-9]{64}$")]
RULES = "prep-5"  # Reject pre-upgrade writes without resetting unaffected task progress.


class Settings(Contract):
    burners: int = Field(2, ge=1, le=2)
    extra_pans: list[str] = Field(default_factory=list, max_length=16)
    arrival: Clock | None = None
    serve: Clock | None = None
    active_minutes: int | None = Field(None, ge=1, le=1440)

    def available(self):
        def minute(t):
            return int(t[:2])*60 + int(t[3:])
        if self.arrival and self.serve:
            value = minute(self.serve) - minute(self.arrival)
            if value < 0:
                raise ValueError("请填写同日到家和开饭时间")
            return value
        return None


class Update(Contract):
    slot: str = Field(max_length=20)
    revision: Id
    settings: Settings | None = None
    answers: dict[Id, str | None] = Field(default_factory=dict, max_length=300)
    checks: dict[Id, bool] = Field(default_factory=dict, max_length=2000)


def locate(day):
    d = date.fromisoformat(day)
    if day != d.isoformat() or d.year >= 9999:
        raise ValueError("请使用有效日期 YYYY-MM-DD")
    return (d - timedelta(days=d.weekday())).isoformat()


def build(store, planner, context, week, rev, slot, update=None, override=None):
    from .extract import dishes, token
    from .schedule import plan_meal

    pos, monday = slot["id"], week["start"]
    previous = store.prep(monday, pos, context)
    state = json.loads(previous or "{}")
    cfg = Settings.model_validate(state.get("settings", {}))
    if override:
        cfg = Settings.model_validate({**cfg.model_dump(), **override})
    data = list(dishes(planner, week, slot, rev))
    # Kitchen names don't encode counts. A second physical pan requires a
    # separate, meal-local confirmation, invalidated on equipment/menu edits.
    scope = token(planner.kitchen.enabled, planner.kitchen.equipment, planner.picks.get(pos))
    if state.get("pan_scope") != scope:
        cfg.extra_pans = []
    revision = token(RULES, pos, rev, previous)
    if update:
        if update.revision != revision or not data:
            raise ValueError("备菜清单失效或本餐无有效菜，请刷新")
        cfg = update.settings or cfg
    answers = state.get("answers", {})
    done = set(state.get("done", []))
    result = plan_meal(data, answers, cfg.burners, cfg.available(), done, cfg.extra_pans)
    if update:
        if update.settings and (len(set(cfg.extra_pans)) != len(cfg.extra_pans) or
                                not set(cfg.extra_pans) <= set(result["shared_pans"])):
            raise ValueError("请只确认本餐需要的第二口同型锅")
        if update.answers and update.checks:
            raise ValueError("修改食材状态后，请按新清单勾选")
        allowed = {q["id"]: q["options"] for q in result["questions"]}
        answers = {k:v for k,v in answers.items() if v in allowed.get(k, [])}
        for k,v in update.answers.items():
            if k not in allowed or v is not None and v not in allowed[k]:
                raise ValueError("请核对本餐投料和初态选项")
            if v is None:
                answers.pop(k, None)
            else:
                answers[k] = v
        if update.answers:
            result = plan_meal(data, answers, cfg.burners, cfg.available(), done, cfg.extra_pans)
            # Forget dependent confirmations as soon as their prerequisites change.
            visible = {q["id"] for q in result["questions"]}
            answers = {k:v for k,v in answers.items() if k in visible}
        eligible = {d["key"] for d in data} - set(result["blocked"]) - set(result["pending"])
        tasks = {t["task"]:t for t in result["order"] if t["task"] and t["key"] in eligible}
        tasks.update({t["id"]:t for t in result["preparation"] if t["id"] and t["parts"]
                      and all(a["source"]["key"] in eligible for a in t["parts"])})
        if not update.checks.keys() <= tasks.keys():
            raise ValueError("只能勾选本餐当前可执行任务")
        atoms = {k:t.get("portions", [k]) for k,t in tasks.items()}
        done.intersection_update({x for values in atoms.values() for x in values})
        for k,v in update.checks.items():
            tasks[k]["done"] = v
            (done.update if v else done.difference_update)(atoms[k])
            if "portions" in tasks[k]:
                tasks[k]["completed"] = atoms[k] if v else []
        # Validate the final checkbox state in dependency order. Undoing a parent
        # clears downstream completion in dishes with a retained mandatory clause.
        completed = set()
        by_id = {s["id"]: s for s in result["order"]}
        for step in result["order"]:
            if not step["done"]:
                continue
            if update.checks.get(step["task"]):
                for end in step["release_after"]:
                    waiting = by_id[end]
                    occupied = any(by_id[i]["done"] and by_id[i]["key"] == waiting["key"]
                                   for i in step["resource_after"])
                    if occupied and end not in completed:
                        raise ValueError("同一口锅还在使用，请先完成前菜并清洁锅具")
            if result["knowledge"][step["key"]]["excerpts"] and not set(step["after"]) <= completed:
                if update.checks.get(step["task"]):
                    raise ValueError("请先完成本菜的前置步骤，再勾选后续步骤")
                step["done"] = False
                done.discard(step["task"])
            else:
                completed.add(step["id"])
        if update.checks:
            # A newly loaded pan remains assigned to that dish even after
            # changes to another recipe. Keep the POST and next GET identical.
            result = plan_meal(data, answers, cfg.burners, cfg.available(), done, cfg.extra_pans)
            if result["pan_conflicts"] and any(update.checks.get(s["task"]) and
                    set(s["assigned"].values()).intersection(result["pan_conflicts"]) for s in result["order"]):
                raise ValueError("同一口锅存在多份进行中的记录，请先核对进度和锅具")
        saved = json.dumps(dict(answers=answers, done=sorted(done), settings=cfg.model_dump(), pan_scope=scope,
                                nonce=secrets.token_hex(16)), sort_keys=True)
        store.save_prep(monday, pos, context, previous, saved)
        revision = token(RULES, pos, rev, saved)
    clock = result["time"]
    clock["active_conflict"] = (cfg.active_minutes is not None and
                                clock["hands_lower_seconds"] > cfg.active_minutes * 60)
    excluded = [d for d in slot["dishes"] if not d["valid"]]
    checks = {d["key"]: {k:planner.options[d["key"]][k] for k in ("public","personal","evidence")}
              for d in slot["dishes"] if d["key"] in planner.options}
    return dict(slot=pos, mode=slot["mode"], revision=revision, week_revision=rev,
                settings=cfg.model_dump(), assumptions=f"单人，默认双灶，本次{cfg.burners}灶。"
                "同型锅默认一口，带盖不另算。第二口需在本餐确认。设备未核全时须先确认。时长不明仅排顺序。",
                kitchen_enabled=planner.kitchen.enabled, checks=checks, excluded=excluded,
                dishes=data, **result)


def meal(store, library, pos, update=None, override=None):
    start = locate(pos.partition("/")[0])
    p, context, revision = load_plan(store, library, start, None)
    if pos not in p.positions:
        raise ValueError("请选择已启用的餐次")
    week = p.render()
    slot = next(s for s in week["slots"] if s["id"] == pos)
    return build(store, p, context, week, revision(context[2]), slot, update, override)


def upcoming(store, library, today=None):
    day = today or date.today().isoformat()
    locate(day)
    dates = (day, (date.fromisoformat(day) + timedelta(days=1)).isoformat())
    result = []
    for start in dict.fromkeys(map(locate, dates)):
        if store.week_context(start)[2] is None:
            continue
        for attempt in range(3):
            p, ctx, revision = load_plan(store, library, start, None)
            try:
                week = p.render()
                views = [build(store, p, ctx, week, revision(ctx[2]), s)
                         for s in week["slots"] if s["date"] in dates and s["dishes"]]
                break
            except ValueError:
                # Only replay a read invalidated by a concurrent kitchen or menu edit.
                if attempt == 2 or store.week_context(start) == ctx:
                    raise
        for view in views:
            if not view["dishes"] and not view["excluded"]:
                continue
            attention = {k:view[k] for k in ("issues","holds","reminders","excluded","replace")}
            attention["time_alert"] = view["time"]["active_conflict"] or view["time"]["conflict"]
            attention["questions"] = [q for q in view["questions"] if not q["answer"]]
            attention["waits"] = [{k:w[k] for k in ("title","key","line","seconds","conditional","conflict")}
                                  for w in view["waits"] if not w["blocked"] and
                                  (w["seconds"] is None or w["seconds"] >= 600)]
            if any(attention.values()):
                result.append(dict(slot=view["slot"], **attention))
    return dict(today=day, slots=result)
