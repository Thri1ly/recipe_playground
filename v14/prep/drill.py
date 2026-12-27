"""Real loopback smoke test. No persistent server, external KB or notebook token in evidence."""
from contextlib import contextmanager
import csv
from pathlib import Path
import socket
import sys
import tempfile
from threading import Thread
from time import monotonic, sleep

import httpx
import uvicorn

from v13.catalog import ROOT
from v13.web import create_app
from .evaluate import write


@contextmanager
def server(directory, timeout=120):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1",0))
        port = sock.getsockname()[1]
        app = create_app(directory, port)
        uv = uvicorn.Server(uvicorn.Config(app, access_log=False, log_level="error", proxy_headers=False))
        thread = Thread(target=uv.run, kwargs=dict(sockets=[sock]), daemon=True)
        thread.start()
        try:
            deadline = monotonic()+90
            while not uv.started:
                assert thread.is_alive() and monotonic() < deadline
                sleep(.01)
            with httpx.Client(base_url=f"http://127.0.0.1:{port}", trust_env=False, timeout=timeout) as c:
                c.headers["X-Notebook"] = c.get("/api/session").raise_for_status().json()["token"]
                yield c, port
        finally:
            uv.should_exit = True
            thread.join(10)
            assert not thread.is_alive()


def drill(out):
    out.mkdir(parents=True, exist_ok=True)
    slot = "2026-12-29/晚餐"
    with (ROOT/"v14/final/menu/week.csv").open(encoding="utf-8-sig") as f:
        keys = [r["食谱"] for r in csv.DictReader(f) if r["餐位"] == slot]
    week = "/api/weeks/2026-12-28"
    with tempfile.TemporaryDirectory() as directory:
        with server(Path(directory)) as (c, port):
            revision = c.get(week).raise_for_status().json()["revision"]
            body = dict(action="batch", slot=slot, keys=keys, revision=revision)
            saved = c.post(week,json=body).raise_for_status().json()
            assert len(next(s for s in saved["slots"] if s["id"] == slot)["dishes"]) == 4
            log = dict(port=port, slot=slot, keys=keys)
            for burners in (1,2):
                query = dict(slot=slot, arrival="18:50",serve="19:30",burners=burners)
                view = c.get("/api/prep",params=query).raise_for_status().json()
                assert view["time"]["conflict"] and any(w["seconds"] == 2700 for w in view["waits"])
                write(out,f"meal-{burners}.json",view)
                log[str(burners)] = dict(query=query, time=view["time"], windows=view["opportunities"])
            task = view["preparation"][0]["id"]
            change = dict(slot=slot, revision=view["revision"], settings=view["settings"],checks={task:True})
            saved = c.post("/api/prep",json=change).raise_for_status().json()
            log["stale"] = c.post("/api/prep",json=change).status_code
            assert log["stale"] == 422
            log["attention"] = c.get("/api/prep/attention",params=dict(today="2026-12-28")).raise_for_status().json()
        with server(Path(directory)) as (c, port):
            log["restart_port"] = port
            again = c.get("/api/prep",params=dict(slot=slot)).raise_for_status().json()
            assert again["revision"] == saved["revision"] and again["preparation"][0]["done"]
            undo = dict(slot=slot,revision=again["revision"],checks={task:False})
            r = c.post("/api/prep",json=undo).raise_for_status().json()
            assert not r["preparation"][0]["done"]
            def garlic(data):
                return next(g for g in data["preparation"] if g["merge_opportunity"])

            q, = [q for q in r["questions"] if q["kind"]=="熟透"]
            assert q["line"] == 14 and len(garlic(r)["parts"]) == 1
            def answer(data, value):
                return c.post("/api/prep",json=dict(slot=slot,revision=data["revision"],
                              answers={q["id"]:value})).raise_for_status().json()
            confirmed = answer(r, q["options"][0])
            assert garlic(confirmed)["executable_merge"] and confirmed["time"]["conflict"]
            merged = garlic(confirmed)["id"]
            marked = c.post("/api/prep",json=dict(slot=slot,revision=confirmed["revision"],
                             checks={merged:True})).raise_for_status().json()
            reset = answer(marked, None)
            assert not garlic(reset)["merged"] and len(garlic(reset)["parts"]) == 1
            denied = c.post("/api/prep",json=dict(slot=slot,revision=reset["revision"],checks={merged:True}))
            assert denied.status_code == 422
            restored = answer(reset,q["options"][0])
            assert not garlic(restored)["done"] and len(garlic(restored)["completed"]) == 1
            log.update(question=q, revoked_merge_status=denied.status_code,
                       transition=[dict(state=state, pending=data["pending"], group=garlic(data))
                                   for state,data in zip(["待核","确认","勾选","撤回","重确认"],
                                                         [r,confirmed,marked,reset,restored])])
            log.update(restart=True, undo=True)
        write(out,"drill.json",log)
        print("OK", log["port"], log["restart_port"], log["stale"])


if __name__ == "__main__":
    drill(Path(sys.argv[1]))
