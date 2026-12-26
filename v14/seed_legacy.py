"""Seed a NEW demo using the archived v1.3 CLI and bundled public fish example."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import zipfile

ROOT = Path(__file__).resolve().parents[1]
BASE = "1ceda03b943b8dc4e888c92c6c7d23320103d314"


def seed(port):
    if port == 8731 or not 1024 <= port <= 65535:
        raise ValueError("Use a separate demo port")
    dest = ROOT / f".tools/demo-{port}"
    dest.mkdir(exist_ok=False)
    with TemporaryDirectory() as tmp:
        archive = Path(tmp) / "public.zip"
        subprocess.run(["git", "archive", "--format=zip", "-o", archive, BASE], cwd=ROOT, check=True)
        zipfile.ZipFile(archive).extractall(tmp)
        env = dict(os.environ, PYTHONUTF8="1", ROBOT_JAR=str(ROOT / ".tools/robot.jar"))

        def cli(*args):
            return json.loads(subprocess.check_output(
                [sys.executable, "-B", "-m", "v13", "--kb", dest, *args], cwd=tmp, env=env))

        sample = "skills/recipe-ingest/examples/fish.json"
        preview = cli("preview", sample)
        print(preview["key"], preview["checks"], flush=True)
        assert preview["key"] == "U7110103995849df347fa"
        print(cli("confirm", sample, "--token", preview["token"], "--confirm", "--accept-new"), flush=True)
        profile = Path(tmp) / "sample-kitchen.json"
        profile.write_text(json.dumps(dict(ingredients=["盐", "豆腐"])), "utf8")
        print(cli("kitchen", "--save", profile))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, required=True)
    seed(parser.parse_args().port)
