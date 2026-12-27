"""Reproducible localhost rehearsal with an ephemeral socket and an isolated empty notebook."""
import argparse
import csv
from fractions import Fraction
import json
from pathlib import Path
import socket
from statistics import median
from tempfile import TemporaryDirectory
from threading import Thread
from time import perf_counter, sleep

import httpx
import uvicorn

from v13.web import create_app

WEEK = "/api/weeks/2026-12-28"


def verify(w):
    previous = set()
    assert len(w["slots"]) == 14 and w["nutrition"]["valid_dishes"] == 56
    for slot in w["slots"]:
        dishes = slot["dishes"]
        names = {d["family"] for d in dishes}
        facts = [w["options"][d["key"]]["features"] for d in dishes]
        assert slot["complete"] and slot["valid"] and len(names) == 4 and not names & previous
        assert sum(f["soup"] for f in facts) == 1 and sum(f["side"] for f in facts) == 3
        assert any(f["protein"] for f in facts) and any(f["vegetable"] for f in facts)
        previous = names
    assert not w["repeated_soups"]
    assert len(w["pending"]) + sum(len(i["sources"]) for i in w["items"]) == w["nutrition"]["total"]


def record(path, w, times):
    path.mkdir(parents=True, exist_ok=False)
    with (path / "week.csv").open("w", encoding="utf-8-sig", newline="") as out:
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(["餐位", "角色", "食谱", "菜名", "主料及原文行", "汤液行", "加热行",
                         "评分", "提示", "系数", "份量口径", "已核投料", "投料数", "原谱可估投料", "肉类及水产等", "整桌能量下限", "整桌能量上限"])
        for slot in w["slots"]:
            for d in slot["dishes"]:
                f = w["options"][d["key"]]["features"]
                mains = "、".join(f"{m['name']} {m['amount']} ({m['role']} L{m['line']})" for m in f["mains"])
                subtotal = d["nutrition"]["subtotal"]
                energy = [round(float(Fraction(v)), 2) for v in subtotal["kcal"]] if subtotal else ["", ""]
                writer.writerow([slot["id"], d["role"], d["key"], d["title"], mains,
                                 [r["line"] for r in f["liquids"]], f["heat_lines"], d["reason"],
                                 "、".join(f["flags"]), d["scale_factor"], d["scale_basis"],
                                 d["nutrition"]["covered"], d["nutrition"]["total"], d["batch_nutrition"]["covered"],
                                 "、".join(f["animal"]), *energy])
    batches = [d["batch_nutrition"] for slot in w["slots"] for d in slot["dishes"]]
    references = dict(known_dishes=sum(bool(b["covered"]) for b in batches),
                      covered=sum(b["covered"] for b in batches), total=sum(b["total"] for b in batches))
    summary = dict(batch_reference_counts=references, times_ms=times, soup_pool=w["soup_pool"],
                   structure=w["structure"], nutrition=w["nutrition"],
                   items=len(w["items"]), pending=len(w["pending"]),
                   distinct=len({d["family"] for s in w["slots"] for d in s["dishes"]}),
                   soups={k: o["title"] for k, o in w["options"].items() if o["features"]["soup"]})
    (path / "summary.json").write_bytes((json.dumps(summary, indent=2, ensure_ascii=False) + "\n").encode())


def measure():
    times = {}
    with TemporaryDirectory(prefix="balanced-") as directory, socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        start = perf_counter()
        config = uvicorn.Config(create_app(Path(directory), port), log_level="warning", proxy_headers=False)
        server = uvicorn.Server(config)
        thread = Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            while not server.started:
                if not thread.is_alive() or perf_counter() - start > 120:
                    raise RuntimeError("临时服务未正常启动")
                sleep(0.01)
            times["startup"] = round((perf_counter() - start) * 1000, 1)
            with httpx.Client(base_url=f"http://127.0.0.1:{port}", trust_env=False, timeout=60) as c:
                c.headers["X-Notebook"] = c.get("/api/session").raise_for_status().json()["token"]
                start = perf_counter()
                w = c.get(WEEK).raise_for_status().json()
                times["cold_get"] = round((perf_counter() - start) * 1000, 1)
                assert not w["saved"]
                warm = []
                for i in range(8):
                    start = perf_counter()
                    w = c.post(WEEK, json={"revision": w["revision"], "action": "generate"}).raise_for_status().json()
                    ms = round((perf_counter() - start) * 1000, 1)
                    verify(w)
                    if i == 0:
                        first = w
                        times["first_generate"] = ms
                    else:
                        warm.append(ms)
                times.update(warm_generate=warm, median=median(warm), maximum=max(warm))
                assert c.get(WEEK).raise_for_status().json() == w
                return first, times
        finally:
            server.should_exit = True
            thread.join(10)
            if thread.is_alive():
                raise RuntimeError("临时服务未关闭")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, help="可选，须为新目录")
    args = parser.parse_args()
    week, timings = measure()
    print(timings, week["nutrition"])
    for s in week["slots"]:
        print(s["id"], " | ".join(d["title"] for d in s["dishes"]))
    if args.output:
        record(args.output, week, timings)
