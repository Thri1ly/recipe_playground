"""One fresh process per round. Run from the checkout with -B -m scripts.bench_ingest."""
from time import perf_counter, sleep
START = perf_counter()
from contextlib import contextmanager
from threading import Thread
import socket
import httpx
import uvicorn
import functools
import hashlib
import json
import os
import platform
import sqlite3
import subprocess
import sys
import tempfile
from importlib.metadata import version
from pathlib import Path

import owlready2
import pantry
from rdflib import Graph, RDF
from v13 import web, checks, ingest
from v13.catalog import Catalog, digest, ROOT
from v13.store import UserKB, Kitchen, Snapshot
from v14 import lab

stages, size = {}, {}


@contextmanager
def server(directory, timeout=120):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1",0))
        port = sock.getsockname()[1]
        app = web.create_app(directory, port)
        uv = uvicorn.Server(uvicorn.Config(app, access_log=False, log_level="error", proxy_headers=False))
        thread = Thread(target=uv.run, kwargs=dict(sockets=[sock]), daemon=True)
        thread.start()
        try:
            deadline = perf_counter()+180
            while not uv.started:
                assert thread.is_alive() and perf_counter() < deadline
                sleep(.01)
            with httpx.Client(base_url=f"http://127.0.0.1:{port}", trust_env=False, timeout=timeout) as c:
                c.headers["X-Notebook"] = c.get("/api/session").raise_for_status().json()["token"]
                yield c, port
        finally:
            uv.should_exit = True
            thread.join(10)
            assert not thread.is_alive()


def ms(start):
    return round((perf_counter() - start) * 1000, 3)


def trace(obj, method, name=None):
    original = getattr(obj, method)

    @functools.wraps(original)
    def measured(*args, **kwargs):
        tag = name or method
        if method == "run":
            tag = ("extension_jvm" if "--guarded-extension" in args else
                   "realize_jvm" if len(args) == 7 and args[2].endswith(".java") else
                   "robot_jvm" if args[0] == "-jar" else (
                "classify_jvm" if args[2].endswith(".java") else "hermit_jvm"))
        if method == "parse":
            tag += "_" + str(kwargs.get("format", "file"))
        t = perf_counter()
        try:
            value = original(*args, **kwargs)
            if obj is Catalog and method == "__init__":
                c = args[0]
                size.update(base=len(c.base), taxonomy=len(c.taxonomy), directory=len(c.directory),
                            entries=len(set(c.directory.subjects(RDF.type, pantry.NS.Entry))))
            return value
        finally:
            stages.setdefault(tag, []).append(ms(t))

    setattr(obj, method, measured)


def instrument():
    for obj, methods in (
        (Catalog, ["__init__", "staging_overlay"]), (ingest.Builder, ["__init__", "build"]),
        (Graph, ["parse", "serialize", "__add__"]), (web.Library, ["__init__"]),
        (UserKB, ["snapshot", "kitchen", "_write"]), (Snapshot, ["graph"]),
        (checks.incremental, ["encode","restrict","partition"]),
        (checks, ["check", "shacl", "shapes", "validate", "reason", "isomorphic", "run"]),
        (ingest, ["duplicate", "fingerprint"]), (ingest.Pipeline, ["_stage"]),
        (web, ["offline"]), (lab, ["inspect"]), (pantry, ["graph", "index"])):
        for method in methods:
            trace(obj, method, getattr(obj, "__name__").split(".")[-1] + "." + method)
    if hasattr(UserKB, "state"):
        trace(UserKB, "state")
    for name in ("exact_roundtrip", "runtime_version", "rules_version"):
        if hasattr(checks, name):
            trace(checks, name)


def log(case, api, elapsed, **more):
    print(json.dumps(dict(round=int(sys.argv[1]), case=case, api=api, ms=elapsed,
                          stages=stages, **more), ensure_ascii=False), flush=True)
    stages.clear()


def requests(client, kb):
    t = perf_counter()
    session = client.get("/api/session").json()
    assert session["pid"] == os.getpid()
    client.headers["X-Notebook"] = session["token"]
    log("startup", "session", ms(t))

    def post(route, data, expected=200):
        stages.clear()
        start = perf_counter()
        response = client.post("/api/" + route, json=data)
        result = response.json()
        elapsed = ms(start)
        assert response.status_code == expected, (case, route, response.status_code, result.get("detail"))
        public = {k: v for k, v in result.items() if k != "token"}
        details = dict(status=expected, response=digest(json.dumps(public, sort_keys=True)))
        if "checks" in result:
            c = result["checks"]
            assert c["SHACL"] and c["DL"] and c["consistent"] and not c["unsatisfiable"]
            details.update(checks=c)
        if route.endswith("confirm") and expected == 200:
            commit_stages = stages.copy()
            snap = kb.snapshot()
            assert len(snap.entries) == 1 and snap.entries[0].key == result["saved"]
            details.update(verified_ms=ms(start), persisted=snap.revision)
            stages.clear()
            stages.update(commit_stages)
        log(case, route, elapsed, **details)
        return result

    plain = "鲜香番茄汤\n食材：番茄 150克、鸡蛋 2个、盐 2克\n步骤：\n1. 切块。\n2. 加水煮熟。"
    for case, raw in [
        ("cold", plain), ("repeat", plain),
        ("fresh", "家常土豆丝\n食材：土豆 200克、姜 3片、盐 1克\n步骤：\n1. 切丝。\n2. 翻炒至熟。"),
        ("compound", "试制拌面\n食材：面条 200克、酱油 1勺、山岚试味粉 2克\n步骤：\n1. 煮面。\n2. 拌匀。"),
        ("lab", None)]:
        assert kb.snapshot() == Snapshot() and kb.kitchen() == Kitchen()
        route = "" if raw else "lab/"
        if raw:
            body = dict(draft=post("parse", dict(text=raw)))
        else:
            q = dict(base="R09", goal="增甜")
            data = post("lab/options", q)
            body = dict(**q, context=data["context"], pair="P04", title="家常试作", amount="8g", before=2)
            post("lab/draft", body)
        preview = post(route + "preview", body)
        commit = dict(**body, token=preview["token"], confirmed=True, accept_new=True)
        if case == "compound":
            assert "山岚试味粉" in preview["pending"]
            post("confirm", {**commit, "accept_new": False}, 422)
            assert not kb.snapshot().entries
        saved = post(route + "confirm", commit)
        if case == "fresh":
            post("preview", body, 422)
        kb.remove(saved["saved"], kb.snapshot().revision)
    assert not kb.snapshot().entries


def main():
    assert ROOT == Path.cwd()
    instrument()
    with tempfile.TemporaryDirectory() as tmp:
        kb = UserKB(Path(tmp))
        kb.save_kitchen(Kitchen())
        with server(Path(tmp), timeout=1200) as (client, port):
            assert port > 10000
            log("startup", "ready", ms(START), graph=size)
            requests(client, kb)
        stages.clear()
        log("environment", "versions", 0, platform=platform.platform(), cpu=platform.processor(),
            logical=os.cpu_count(), python=platform.python_version(), sqlite=sqlite3.sqlite_version,
            java=subprocess.run(["java", "-version"], capture_output=True).stderr.decode().splitlines()[0],
            packages={p: version(p) for p in ("fastapi", "httpx", "uvicorn", "rdflib", "owlready2", "pyshacl", "pydantic")},
            robot=digest(Path(os.environ["ROBOT_JAR"]).read_bytes()),
            hermit=digest((Path(owlready2.__file__).parent / "hermit/HermiT.jar").read_bytes()))


if __name__ == "__main__":
    main()
