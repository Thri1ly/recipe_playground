"""Physical pans are distinct from burners. A lid doesn't supply a second pan."""
from collections import defaultdict
import re

POT = re.compile("带盖平底锅|带盖炒锅|带盖煮锅|不粘锅|平底锅|炒锅|蒸锅|砂锅|汤锅|煎锅|奶锅|铁锅|炖锅|酱汁锅|煮锅|小锅|锅型待定|锅")
UNKNOWN = {"锅", "锅型待定", "另锅待核"}


def vessel(name):
    return name in UNKNOWN or bool(POT.fullmatch(name))


def kind(name):
    return name.removeprefix("带盖")


def physical(step, name):
    return step.get("assigned", {}).get(kind(name), kind(name))


def assets(step):
    return {physical(step, d) for d in step["devices"] + step.get("release", []) if d not in {"通用灶", "冰箱"}}


def reserve(nodes, extra_pans=()):
    """Order shared vessel use before sorting. Do not change recipe dependencies.

    Keep one lane per physical pan until the last use or explicit transfer.
    In the absence of evidence of release, do not infer a usable gap from
    an intervening prep step. Dish rank is global to prevent lock cycles.
    """
    uses = defaultdict(lambda: defaultdict(list))
    for step in nodes:
        step.update(assigned={}, resource_after=[], release_after=[])
        if step.get("alternative"):
            continue
        for name in step["devices"] + step.get("release", []):
            if vessel(name):
                uses[kind(name)][step["key"]].append(step)
    shared = sorted(name for name, group in uses.items() if len(group) > 1 and name not in UNKNOWN)
    # Prioritize an unfinished dish with food already in a vessel. A checked
    # washing task alone does not reserve the pan.
    active = {key for groups in uses.values() for key, steps in groups.items()
              if any(s.get("done") for s in steps) and not steps[-1].get("done")}
    finished = {key for groups in uses.values() for key, steps in groups.items()
                if steps[-1].get("done")} - active
    lanes = defaultdict(list)
    for name, group in uses.items():
        owners = sorted(group, key=lambda k: (k not in finished, k not in active, group[k][0]["order_in_meal"]))
        slots = {key: 1+i % 2 for i, key in enumerate(group)}
        for key in owners:
            lane = name
            if name in shared and name in extra_pans:
                lane = f"{name} {slots[key]}"  # checking off a task does not swap pans
            for s in group[key]:
                s["assigned"][name] = lane
            lanes[lane].append((key, group[key]))
    for lane, group in lanes.items():
        for i, (_, after) in enumerate(group):
            if not i:
                continue
            predecessors = [steps for _, steps in group[:i]]
            for s in after:
                s["resource_after"].extend(t["id"] for steps in predecessors for t in steps)
                s["release_after"].extend(steps[-1]["id"] for steps in predecessors)
            title = predecessors[-1][-1].get("title", "前菜")
            after[0].setdefault("pan_notes", []).append(f"等{title}用完并清洁{lane}后再用。")
    return shared


def occupied_twice(nodes):
    """Saved progress can predate a kitchen edit or a lost second pan."""
    claims = defaultdict(lambda: defaultdict(list))
    for step in nodes:
        for lane in step["assigned"].values():
            claims[lane][step["key"]].append(step)
    conflicts = []
    for lane, group in claims.items():
        active = [key for key, steps in group.items() if any(s["done"] for s in steps) and not steps[-1]["done"]]
        if len(active) > 1:
            conflicts.append(lane)
    return sorted(conflicts)
