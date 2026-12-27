"""Run only against the dedicated, disposable demo notebook in this worktree."""
import argparse
import csv
from datetime import date, timedelta
import socket

import uvicorn

from v13.catalog import Catalog, ROOT
from v13.library import Library
from v13.store import UserKB
from v13.web import create_app
from v14.planner import Change, weekly
from .api import meal, Update, Settings

SAMPLE = "2026-12-29/晚餐"
START = "2026-12-28"
URL = "/?prep=2026-12-29/晚餐#week"


def seed(directory, today=None):
    db = UserKB(directory)
    today = today or date.today()
    current = (today - timedelta(days=today.weekday())).isoformat()
    catalog = Catalog()
    lib = Library(catalog, db.snapshot())
    for start in sorted({current, START}):
        if db.week_context(start)[2] is not None:
            continue
        def apply(change=None):
            return weekly(db, lambda snapshot: lib, start, change)
        view = apply()
        view = apply(Change(action="generate", revision=view["revision"]))
        if start == START:
            with (ROOT/"v14/final/menu/week.csv").open(encoding="utf-8-sig") as f:
                keys = [r["食谱"] for r in csv.DictReader(f) if r["餐位"] == SAMPLE]
            dinner = next(s for s in view["slots"] if s["id"] == SAMPLE)
            if [d["key"] for d in dinner["dishes"]] != keys:
                raise RuntimeError("示例餐与原评测不同，请先核对菜单与约束")
            dinner = meal(db, lambda s: lib, SAMPLE)
            config = Settings(arrival="18:50", serve="19:30")
            meal(db, lambda s: lib, SAMPLE, Update(slot=SAMPLE, revision=dinner["revision"], settings=config))
        print("已生成", start, len(view["slots"]), "餐", flush=True)


def run(port):
    directory = ROOT / ".tools" / "prep-demo-v1"
    if directory.resolve() != directory:
        raise RuntimeError("演示目录不能重定向")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", port))
        marker = directory / ".prep-demo"
        if not directory.exists():
            directory.mkdir(parents=True)
            marker.touch(exist_ok=False)
        if not marker.is_file() or (directory/"notebook.sqlite3").is_symlink():
            raise RuntimeError("拒绝复用未知演示库")
        if not (directory/"notebook.sqlite3").exists():
            seed(directory)
        print(f"http://127.0.0.1:{port}{URL}", flush=True)
        config = uvicorn.Config(create_app(directory, port), proxy_headers=False, access_log=False)
        uvicorn.Server(config).run(sockets=[sock])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8756, choices=range(1024,65536), metavar="PORT")
    try:
        run(parser.parse_args().port)
    except KeyboardInterrupt:
        pass
