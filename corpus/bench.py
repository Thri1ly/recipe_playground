"""Run with python -B -m corpus.bench from either checkout."""
from time import perf_counter
start = perf_counter()
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from fastapi.testclient import TestClient
from v13.web import create_app


def mark(event):
    global start
    print(json.dumps([os.environ['RECIPE_INFERENCE_FAST'], event, round(perf_counter()-start, 3)]), flush=True)
    start = perf_counter()


with TemporaryDirectory() as tmp, TestClient(create_app(Path(tmp)), base_url="http://127.0.0.1:8731") as client:
    client.headers["X-Notebook"] = client.get("/api/session").json()["token"]
    mark("cold")
    for path in ("recipes", "recipes", "weeks/2026-12-28"):
        client.get("/api/"+path).raise_for_status()
        mark(path)
    for i, food in enumerate(["番茄", "土豆"]):
        draft = client.post("/api/parse", json=dict(text=f"测试{food}汤\n食材：{food} 150克、鸡蛋 2个、盐 2克\n步骤：\n1. 切块。\n2. 加水煮熟。")).raise_for_status().json()
        start = perf_counter()
        r = client.post("/api/preview", json=dict(draft=draft))
        assert r.is_success, r.text
        mark(f"preview{i}")
        r = client.post("/api/confirm", json=dict(draft=draft, confirmed=True, accept_new=True, token=r.json()["token"]))
        assert r.is_success, r.text
        mark(f"save{i}")
