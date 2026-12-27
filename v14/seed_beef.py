"""Create only a fresh local demo, with the source-linked beef note."""
from pathlib import Path
import sys

from v13.catalog import ROOT
from v13.contract import offline, Source
from v13.ingest import Pipeline
from v13.store import UserKB


def beef():
    draft = offline(Path(__file__).with_name("beef.txt").read_text("utf8"))
    if draft.steps[-1].text.startswith("来源说明"):
        draft.steps.pop()
    draft.source = Source(text=draft.source.text, url="https://home.meishichina.com/recipe-150393.html",
                          fetched_at="2026-12-26T09:17:15Z")
    return draft


if __name__ == "__main__":
    port = int(sys.argv[1])
    if not 8800 <= port <= 65535:
        raise ValueError("请选择独立演练端口")
    folder = ROOT / f".tools/demo-{port}"
    folder.mkdir(exist_ok=False)
    pipeline = Pipeline(UserKB(folder))
    draft = beef()
    preview = pipeline.preview(draft)
    print(preview["checks"], flush=True)
    print(pipeline.confirm(draft, preview["token"], confirmed=True, accept_new=True))
