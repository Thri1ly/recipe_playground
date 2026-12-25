"""Offline verification of the distributed P3 snapshot. Uses Python 3.12 stdlib only."""
import hashlib
import json
from pathlib import Path, PurePosixPath
from zipfile import ZipFile

BASE = Path(__file__).resolve().parent


def read_json(path):
    return json.loads((BASE / path).read_text(encoding="utf-8-sig"))


def sha(data):
    return hashlib.sha256(data).hexdigest()


def check(ok, key):
    if not ok:
        raise ValueError(f"Snapshot mismatch: {key}")


def main():
    files = {}
    for line in (BASE / "SHA256SUMS").read_text("utf-8").splitlines():
        h, path = line.split("  ", 1)
        parts = PurePosixPath(path).parts
        check(path not in files and not path.startswith("/") and ".." not in parts
              and ":" not in path and "\\" not in path, path)
        file = BASE / path
        check(file.resolve().is_relative_to(BASE) and sha(file.read_bytes()) == h, path)
        files[path] = h

    pack = read_json("provenance/packaging.json")
    previous = read_json("provenance/p3_guard.original.json")
    current = read_json("reports/iterations/pre_p3/guard.json")
    zipped = "reports/iterations/pre_p3/baseline.zip"
    key = zipped.replace("/", "\\")
    check(len(previous) == 44 and previous[key] == pack["original_zip_sha256"], key)
    previous[key] = pack["public_zip_sha256"]
    check(current == previous, "guard delta")
    for path, h in current.items():
        check(files[path.replace("\\", "/")] == h, path)
    for path, item in pack["changes"].items():
        check(files[path] == item["public"], path)
    with ZipFile(BASE / zipped) as z:
        members = pack["unchanged_zip_members_sha256"]
        check(len(members) == 8 and sorted(z.namelist()) == sorted(members), zipped)
        for path, h in members.items():
            check(sha(z.read(path)) == h, path)

    g = read_json("review/g/review_meta.json")
    check(g["reviewer_kind"] == "ai" and g["strict_human_blind"] is False, "AI status")
    check(read_json("tests/gold/review.json")["state"] == "draft", "draft")
    for item in g["files"]:
        check(files[item["relative_path"]] == item["sha256"], item["relative_path"])
    with ZipFile(BASE / "review/blank.zip") as z:
        check(len(z.namelist()) == 37, "blank review package")
        for path in z.namelist():
            check(sha(z.read(path)) == files["review/blank/" + path], path)
    manifest = read_json("data/corpus_manifest.json")
    check(len(manifest["records"]) == 24 and manifest["commit_sha"] == g["corpus_commit_sha"], "corpus")
    for r in manifest["records"]:
        check(files["data/selected_recipes/" + r["source_path"]] ==
              files["review/blank/source/" + r["id"] + ".md"] == r["sha256"], r["id"])

    orig = read_json("provenance/p3_verification.original.json")
    checked = read_json("reports/p3_verification.json")
    for d in ("reports", "reports/pilot"):
        key = d.replace("/", "\\")
        record = checked[key]
        summary = read_json(d + "/summary.json")
        check(record["assessment"] == orig[key]["assessment"] == summary and
              summary["result"] == "PARTIAL" and summary["exit"] == 2, d)
        check(record["counts"] == orig[key]["counts"], d)
        for ext in ("md", "html"):
            path = d + "/evaluation_report." + ext
            check(files[path] == record[ext + "_sha256"] and
                  pack["changes"][path]["original"] == orig[key][ext + "_sha256"], path)
        for name, h in read_json(d + "/environment.json")["files"].items():
            name = name.replace("\\", "/")
            if name != ".tools/robot.jar":
                check(files[name] == h, name)
        print(d, summary["result"], summary["pytest"], record["counts"]["current"])
    print(f"Verified {len(files)} files. This checks the recorded snapshot only.")


if __name__ == "__main__":
    main()
