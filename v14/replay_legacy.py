"""Run the writing v1.2 rebuild only inside a temporary Git export."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    env = dict(os.environ, PYTHONUTF8="1", PATH=str(root / ".tools") + os.pathsep + os.environ["PATH"])
    with tempfile.TemporaryDirectory() as d:
        archive = Path(d) / "snapshot.zip"
        subprocess.run(["git", "archive", "--format=zip", "-o", archive,
                        "19af4cb6a1f973fa3596e04a925d9e686b898ee6"], cwd=root, check=True)
        zipfile.ZipFile(archive).extractall(d)
        subprocess.run([sys.executable, "-B", "v12/rebuild.py"], cwd=d, env=env, check=True)
        print((Path(d) / "v12/out/execution.json").read_text("utf8"))
