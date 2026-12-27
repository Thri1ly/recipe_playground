"""Loopback-only application. No remote retrieval, no executable user templates."""
import argparse
import os
import secrets
import sqlite3
import subprocess
from pathlib import Path
from threading import Lock

from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import Field
import uvicorn
import pantry

from .catalog import ROOT
from .contract import Draft, offline, Text
from .ingest import Pipeline
from .library import Library, Request as Query
from .store import Contract, Kitchen, UserKB
from v14.planner import Change, Selection, shopping, weekly
from v14 import lab
from v14.prep import api as prep

STATIC = ROOT / "v13/static"


class Paste(Contract):
    text: Text


class Save(Contract):
    draft: Draft
    token: str = Field("", max_length=64)
    replace: str | None = None
    revision: str | None = None
    confirmed: bool = False
    accept_new: bool = False


class Delete(Contract):
    revision: str
    confirmed: bool


def create_app(directory=ROOT / "user_kb", port=8731):
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    host = f"127.0.0.1:{port}"
    token = secrets.token_hex(32)
    store = UserKB(directory)
    pipeline = Pipeline(store)
    lock, validating = Lock(), Lock()
    cache = None

    def library(snapshot=None):
        nonlocal cache
        with lock:
            if snapshot is None:
                snapshot = store.snapshot()
            if not cache or cache.snapshot != snapshot:
                cache = Library(pipeline.catalog, snapshot)
            return cache

    @app.middleware("http")
    async def local(req: Request, call_next):
        if req.headers.get("host") != host or req.client.host not in ("127.0.0.1", "testclient"):
            return JSONResponse({"detail":"仅限本机"}, 403)
        if req.headers.get("origin", "http://" + host) != "http://" + host or req.headers.get(
                "sec-fetch-site", "none") not in ("none", "same-origin"):
            return JSONResponse({"detail":"拒绝跨站访问"},403)
        if req.method != "GET":
            if (not secrets.compare_digest(req.headers.get("x-notebook","").encode(), token.encode())
                    or req.headers.get("content-type","").split(";")[0] != "application/json"):
                return JSONResponse({"detail":"请刷新页面后重试"},403)
            size = req.headers.get("content-length","")
            if not size.isdecimal() or len(size)>7 or int(size)>1000000 or "transfer-encoding" in req.headers:
                return JSONResponse({"detail":"请求需小于 1 MB"},413)
        response = await call_next(req)
        response.headers.update({"Content-Security-Policy": "default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
                                 "X-Content-Type-Options":"nosniff","Referrer-Policy":"no-referrer",
                                 "Cache-Control":"no-store" if not req.url.path.startswith("/static/") else "no-cache"})
        return response

    @app.exception_handler(ValueError)
    async def invalid(_, error):
        return JSONResponse({"detail": str(error).split(" [type=")[0][:350]},422)

    @app.get("/")
    def home():
        return FileResponse(STATIC / "index.html")

    @app.get("/favicon.ico")
    def icon():
        return FileResponse(STATIC / "bowl.svg",media_type="image/svg+xml")

    @app.get("/api/session")
    def session():
        return dict(token=token,pid=os.getpid(),app="recipe-v13",port=port)

    @app.get("/api/ingredients")
    def ingredients(q: str = ""):
        if len(q) > 64:
            raise HTTPException(422, "检索词过长")
        return pantry.search(q)

    @app.get("/api/recipes")
    def listing():
        lib = library()
        profile = store.kitchen()
        return dict(rows=list(lib.rows.values()), kitchen=profile, kitchen_revision=profile.revision,
                    revision=lib.snapshot.revision, batch=True)

    @app.get("/api/recipes/{key}")
    def detail(key:str):
        lib = library()
        if key not in lib.rows:
            raise HTTPException(404,"找不到这份食谱")
        return lib.detail(key,store.kitchen())

    @app.get("/api/kitchen")
    def current_kitchen():
        return store.kitchen()

    @app.post("/api/kitchen")
    def kitchen(data: Kitchen, req: Request):
        store.save_kitchen(data, req.headers.get("x-kitchen-revision"))
        return data

    @app.post("/api/recommend")
    def recommend(data: Query):
        return library().recommend(data, store.kitchen())

    @app.get("/api/weeks/{start}")
    def week(start: str):
        return weekly(store, library, start)

    @app.post("/api/weeks/{start}")
    def change_week(start: str, data: Change):
        return weekly(store, library, start, data)

    @app.get("/api/weeks/{start}/shopping")
    def meal_list(start: str, slot: str, revision: str):
        return shopping(store, library, start, slot, revision)

    @app.post("/api/weeks/{start}/shopping")
    def add_to_kitchen(start: str, data: Selection):
        return shopping(store, library, start, data.slot, data.revision, data.ids)

    @app.get("/api/prep")
    def preparation(slot: str, burners: int | None = None, arrival: str | None = None,
                    serve: str | None = None, active_minutes: int | None = None):
        params = dict(burners=burners, arrival=arrival, serve=serve, active_minutes=active_minutes)
        return prep.meal(store, library, slot, override={k:v for k,v in params.items() if v is not None})

    @app.post("/api/prep")
    def update_preparation(data: prep.Update):
        return prep.meal(store, library, data.slot, data)

    @app.get("/api/prep/attention")
    def attention(today: str | None = None):
        return prep.upcoming(store, library, today)

    @app.post("/api/parse")
    def parse(data: Paste):
        return offline(data.text)

    def trial(data, mode):
        if mode in ("options", "draft"):
            return lab.experiment(pipeline, library(), store.kitchen(), data, mode)
        if not validating.acquire(blocking=False):
            raise HTTPException(409, "正在校验其他草稿，请稍后重试")
        try:
            return lab.experiment(pipeline, library(), store.kitchen(), data, mode)
        except (OSError, subprocess.TimeoutExpired, sqlite3.Error):
            raise HTTPException(503, "校验工具或存储不可用")
        finally:
            validating.release()

    @app.post("/api/lab/availability")
    def lab_availability(data: lab.Criteria):
        return lab.availability(library(), store.kitchen(), data)

    @app.post("/api/lab/options")
    def lab_options(data: lab.Query):
        return trial(data, "options")

    @app.post("/api/lab/draft")
    def lab_draft(data: lab.Trial):
        return trial(data, "draft")

    @app.post("/api/lab/preview")
    def lab_preview(data: lab.Trial):
        return trial(data, "preview")

    @app.post("/api/lab/confirm")
    def lab_confirm(data: lab.Confirm):
        return trial(data, "confirm")

    def validate(data, commit):
        if not validating.acquire(blocking=False):
            raise HTTPException(409,"有一份草稿正在校验，请稍后重试")
        try:
            kw = dict(replace=data.replace, revision=data.revision)
            if commit:
                return pipeline.confirm(data.draft, data.token, confirmed=data.confirmed,
                                        accept_new=data.accept_new, **kw)
            return pipeline.preview(data.draft, **kw)
        except (OSError, subprocess.TimeoutExpired, sqlite3.Error):
            raise HTTPException(503,"校验工具或存储不可用，请检查 Java、ROBOT 和本地目录")
        finally:
            validating.release()

    @app.post("/api/preview")
    def preview(data: Save):
        return validate(data,False)

    @app.post("/api/confirm")
    def confirm(data: Save):
        return validate(data,True)

    @app.post("/api/delete/{key}")
    def delete(key:str,data: Delete):
        if not data.confirmed or not key.startswith("U"):
            raise HTTPException(403,"仅可确认删除个人菜")
        store.remove(key,data.revision)
        return dict(deleted=key)

    @app.get("/static/app.js")
    def javascript():
        return FileResponse(STATIC / "app.js",media_type="text/javascript")

    @app.get("/static/week.js")
    def week_javascript():
        return FileResponse(STATIC / "week.js", media_type="text/javascript")

    @app.get("/static/prep.js")
    def prep_javascript():
        return FileResponse(STATIC / "prep.js", media_type="text/javascript")

    @app.get("/static/lab.js")
    def lab_javascript():
        return FileResponse(STATIC / "lab.js", media_type="text/javascript")

    app.mount("/static",StaticFiles(directory=STATIC))
    return app


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port",type=int,default=8731)
    parser.add_argument("--kb",type=Path,default=ROOT / "user_kb")
    args = parser.parse_args()
    uvicorn.run(create_app(args.kb,args.port),host="127.0.0.1",port=args.port,
                proxy_headers=False, access_log=False)
