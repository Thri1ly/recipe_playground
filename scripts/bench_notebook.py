"""Run as python -m scripts.bench_notebook, once per independent trial."""
import hashlib
import json
from pathlib import Path
import re
import tempfile
from time import perf_counter

import psutil


def output_digest(key, value):
    # A prep profile dictionary is keyed by volatile bindings. Masking the
    # keys after sorting would randomize the order and create duplicate keys.
    payload = json.dumps(value, sort_keys=True)
    if key == "prep":
        usage = {u["binding"]:u["usage"] for d in value["dishes"] for u in d["uses"]}
        payload = re.sub(r'"([a-f0-9]{64})"', lambda m: json.dumps(usage.get(m[1], m[1])), payload)
        payload = json.dumps(json.loads(payload), sort_keys=True)
    return hashlib.sha256(re.sub(r'"[a-f0-9]{64}"', '"<digest>"', payload).encode()).hexdigest()


def run(client, started, *, family=False):
    metrics = {}
    outputs = {}

    def log(key, t, value):
        metrics[key] = round((perf_counter()-t)*1000, 2)
        # Compare content independently of capability, revision and task nonces.
        outputs[key] = output_digest(key, value)
        return value

    def request(key, url, body=None):
        t = perf_counter()
        response = client.get(url) if body is None else client.post(url, json=body)
        return log(key, t, response.raise_for_status().json())

    log("startup", started, None)
    rows = request("book", "/api/recipes")["rows"]
    if family:
        assert len(rows) == len({r["key"] for r in rows}) == 400
        assert sum(r["photo"] for r in rows) == 168
        assert all(r["photo"] or r["supplement"] for r in rows)
    else:
        assert len(rows) == 168 and all(r["photo"] for r in rows)
    for key, raw in (
        ("cold","鲜香番茄汤\n食材：番茄 150克、鸡蛋 2个、盐 2克\n步骤：\n1. 切块。\n2. 加水煮熟。"),
        ("fresh","家常土豆丝\n食材：土豆 200克、姜 3片、盐 1克\n步骤：\n1. 切丝。\n2. 翻炒至熟。"),
        ("pending","试制拌面\n食材：面条 200克、酱油 1勺、山岚试味粉 2克\n步骤：\n1. 煮面。\n2. 拌匀。")):
        draft = request("parse_"+key, "/api/parse", dict(text=raw))
        preview = request(key, "/api/preview", dict(draft=draft))
        checks = preview["checks"]
        assert checks["SHACL"] and checks["DL"] and checks["consistent"] and not checks["unsatisfiable"]
        if key == "pending":
            assert "山岚试味粉" in preview["pending"]
            break
        t = perf_counter()
        saved = request("confirm_"+key, "/api/confirm", dict(draft=draft, token=preview["token"],
                                                             accept_new=True, confirmed=True))
        book = client.get("/api/recipes").raise_for_status().json()
        log("visible_"+key, t, book)
        assert saved["saved"] in {r["key"] for r in book["rows"]}
    request("directory", "/api/ingredients?q=豆")
    for key, text in [("search","想吃鱼"), ("allergy","对花生过敏"), ("all","")]:
        request(key, "/api/recommend", dict(text=text))
    week = "/api/weeks/2026-12-28"
    initial = request("empty", week)
    plan = request("generate", week, dict(revision=initial["revision"], action="generate"))
    assert len(plan["slots"]) == 14 and plan["items"] and plan["nutrition"]["covered"]
    request("read", week)
    slot = "2026-12-29/晚餐"
    request("shopping", week+"/shopping?slot="+slot+"&revision="+plan["revision"])
    view = request("prep", "/api/prep?slot="+slot)
    assert view["dishes"]
    print(json.dumps(dict(ms=metrics, peak_mib=round(psutil.Process().memory_info().peak_wset/2**20, 1),
                          outputs=outputs)), flush=True)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--family", action="store_true", help="检查当前 400 篇版")
    args = parser.parse_args()
    start = perf_counter()
    from v14.prep.drill import server
    with tempfile.TemporaryDirectory() as tmp, server(Path(tmp)) as (client, port):
        run(client, start, family=args.family)
