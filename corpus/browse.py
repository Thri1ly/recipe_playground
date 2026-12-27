"""Run from either checkout, fresh local TestClient, no user's data."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from fastapi.testclient import TestClient
from v13.web import create_app


with TemporaryDirectory() as tmp, TestClient(create_app(Path(tmp)), base_url="http://127.0.0.1:8731") as c:
    c.headers["X-Notebook"] = c.get("/api/session").json()["token"]
    rows = c.get("/api/recipes").raise_for_status().json()["rows"]
    print(os.environ["RECIPE_INFERENCE_FAST"], len(rows))
    for i in range(3):
        t = perf_counter()
        results = c.post("/api/recommend",json={"text":"鱼汤"}).raise_for_status().json()["results"]
        ms = round((perf_counter()-t)*1000, 2)
        url = f"/api/weeks/2027-01-{4+i*7:02d}"
        rev = c.get(url).raise_for_status().json()["revision"]
        t = perf_counter()
        week = c.post(url,json={"revision":rev, "action":"generate"}).raise_for_status().json()
        print("fish",len(results),ms,"generate",round((perf_counter()-t)*1000, 2),"ms",
              sum(len(s["dishes"]) for s in week["slots"]))
