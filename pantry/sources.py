"""Check the reviewed observations against local archives. Optional acquisition is
limited to public reusable bulk sources. No network is used at build or runtime.
"""
import argparse
import csv
import hashlib
import html
import io
import json
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path
from zipfile import ZipFile

from opencc import OpenCC
import openpyxl

from . import HERE, norm
from .build import reviewed


def names(key, path):
    if key == "co":
        with path.open("rb") as f:
            book = openpyxl.load_workbook(f, read_only=True)
            for row in book["1.3 Proximates"].values:
                if re.fullmatch(r"\d+-\d+", str(row[0])):
                    yield row[0], row[1].strip()
            book.close()
    elif key == "foodon":
        for _, element in ET.iterparse(path):
            if not element.tag.endswith("}Class"):
                continue
            code = element.get("{http://www.w3.org/1999/02/22-rdf-syntax-ns#}about", "").split("/")[-1]
            if code.startswith("FOODON_"):
                for text in element.findall("{http://www.w3.org/2000/01/rdf-schema#}label"):
                    if text.text:
                        yield code, norm(text.text)
            element.clear()
    else:
        with ZipFile(path) as z:
            if key == "fdj":
                member, = [n for n in z.namelist() if n.endswith(".json")]
                for row in json.loads(z.read(member))["FoundationFoods"]:
                    yield str(row["fdcId"]), row["description"].strip()
                return
            member, = [n for n in z.namelist() if n.split("/")[-1] == (
                "20_2.csv" if key == "tfda" else "food.csv")]
            with io.TextIOWrapper(z.open(member), encoding="utf-8-sig", newline="") as text:
                for row in csv.DictReader(text):
                    if key == "tfda":
                        yield row["整合編號"], row["樣品名稱"]
                    elif row["data_type"] == "sr_legacy_food":
                        yield row["fdc_id"], row["description"].strip()


def page(path):
    text = re.sub(r"<(script|style).*?</\1>", "", path.read_text("utf8"), flags=re.S)
    return norm(OpenCC("t2s").convert(html.unescape(re.sub(r"<[^>]+>", " ", text))))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("--fetch", action="store_true", help="download missing bulk archives only")
    parser.add_argument("--pages", action="store_true", help="also verify locally archived reference pages")
    args = parser.parse_args()
    args.directory.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((HERE / "sources.json").read_bytes())
    selections = defaultdict(list)
    for row in reviewed():
        selections[row["source"]].append((row["key"], row["witness"]))
        if row["foodon_label"]:
            selections["foodon"].append((row["foodon_label"], norm(row["en"])))
    for key, info in manifest["sources"].items():
        path = args.directory / key
        bulk = "records" in info
        if not bulk and not args.pages:
            continue
        if args.fetch and bulk and not path.exists():
            with tempfile.TemporaryDirectory(dir=args.directory) as folder:
                temp = Path(folder) / "download"
                subprocess.run(["curl", "--proto", "=https", "--proto-redir", "=https", "-fsSL",
                                "--max-time", "240", "-o", str(temp), info["url"]], check=True)
                if hashlib.sha256(temp.read_bytes()).hexdigest() != info["sha256"]:
                    raise ValueError(f"{key} 来源已变，需另存新版本并复核")
                temp.rename(path)
        if hashlib.sha256(path.read_bytes()).hexdigest() != info["sha256"]:
            raise ValueError(f"{key} 来源摘要不符")
        if bulk:
            by_id = defaultdict(set)
            count = 0
            for code, value in names(key, path):
                by_id[code].add(value)
                count += 1
            for code, value in selections[key]:
                if by_id[code] != {value}:
                    raise ValueError((key, code, value, by_id[code]))
            if (len(by_id) if key == "tfda" else count) != info["records"]:
                raise ValueError(f"{key} 记录数不符")
            print(key, "records", count, "IDs", len(by_id), "selected", len(selections[key]))
        else:
            text = page(path)
            convert = OpenCC("t2s").convert
            for code, value in selections[key]:
                if norm(convert(value)) not in text or code != value:
                    raise ValueError((key, code, value))
            print(key, "terms", len(selections[key]))


if __name__ == "__main__":
    main()
