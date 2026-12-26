"""Local-only CLI. JSON on stdout, failures on stderr. No source fetching."""
import argparse
import json
import sqlite3
import subprocess
import sys
from pathlib import Path

from .catalog import Catalog, ROOT
from .checks import check_extension, check
from .contract import Draft, offline
from .ingest import Pipeline
from .store import UserKB, Kitchen


def unique(pairs):
    obj = dict(pairs)
    if len(pairs) != len(obj):
        raise ValueError("JSON 有重复字段")
    return obj


def main():
    parser = argparse.ArgumentParser(prog="python -m v13")
    parser.add_argument("--kb", type=Path, default=ROOT / "user_kb")
    cmd = parser.add_subparsers(dest="action", required=True)
    cmd.add_parser("schema")
    audit = cmd.add_parser("audit")
    audit.add_argument("--validate", action="store_true")
    cmd.add_parser("list")
    cmd.add_parser("kitchen").add_argument("--save", type=Path)
    for action in ("parse", "preview", "confirm"):
        task = cmd.add_parser(action)
        task.add_argument("file", type=Path)
        if action == "preview":
            task.add_argument("--realize", action="store_true")
        if action == "confirm":
            task.add_argument("--token", required=True)
            task.add_argument("--confirm", action="store_true", required=True)
            task.add_argument("--accept-new", action="store_true")
    args = parser.parse_args()
    store = UserKB(args.kb)
    if args.action == "kitchen":
        if args.save:
            store.save_kitchen(Kitchen.model_validate(json.loads(
                args.save.read_text("utf-8-sig"), object_pairs_hook=unique)))
        return store.kitchen().model_dump()
    if args.action == "schema":
        return Draft.model_json_schema()
    if args.action == "list":
        return [dict(key=e.key, title=json.loads(e.payload)["title"]["text"], hash=e.source)
                for e in store.snapshot().entries]
    if args.action == "audit":
        c = Catalog()
        result = dict(records=list(c.audit()))
        if args.validate:
            result.update(extension=check_extension(), baseline=check(c.base + c.overlay, c.base, realize=True))
        return result
    if args.file.stat().st_size > 1_000_000:
        raise ValueError("文件超过 1 MB")
    raw = args.file.read_text("utf-8-sig")
    if args.action == "parse":
        return offline(raw).model_dump()
    draft = Draft.model_validate(json.loads(raw, object_pairs_hook=unique))
    pipeline = Pipeline(store, cli=True)
    if args.action == "preview":
        return pipeline.preview(draft, realize=args.realize)
    return pipeline.confirm(draft, args.token, confirmed=args.confirm, accept_new=args.accept_new)


if __name__ == "__main__":
    try:
        print(json.dumps(main(), ensure_ascii=False, indent=2))
    except (ValueError, OSError, sqlite3.Error, subprocess.TimeoutExpired) as error:
        print(json.dumps({"error": str(error)}, ensure_ascii=False), file=sys.stderr)
        sys.exit(1)
