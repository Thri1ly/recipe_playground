"""Serial full/fast matrix. Mutate test drafts only, never the release files."""
import argparse
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from time import perf_counter
from unittest.mock import patch

from rdflib import Literal, OWL, RDF
from v13 import checks
from v13.build import Builder
from v13.catalog import Catalog, P, R, T, digest
from v13.contract import offline
from v13.ingest import Pipeline
from v13.library import Library
from v13.store import Kitchen, UserKB
from .bench_ingest import instrument, ms, stages


def sample(title="核验鱼汤", amount=2):
    return offline(f"{title}\n食材：鲫鱼 1条、盐 {amount}克、家制山岚粉 1克\n步骤：\n1. 清洗。\n2. 加水。\n3. 煮熟。")


def corrupt(original, case):
    def build(self, draft):
        form = original(self, draft)
        g, rec = self.graph, P[self.key]
        if case == "missing":
            g.remove((rec, P.sourceHash, None))
        if case == "cycle":
            for i, j in [(1, 2), (2, 3), (3, 1)]:
                left, right = (P[f"{self.key}_s{n}"] for n in (i, j))
                g.add((left, R.directlyPrecedes, right))
                g.add((left, R.edgeEvidence, Literal(f"{right}|proof")))
        if case == "dl":
            g.add((R.usesIngredient, RDF.type, OWL.DatatypeProperty))
        if case == "disjoint":
            g.add((g.value(rec, R.realizesDish), RDF.type, T.StirFry))
        if case == "cross":
            # Published fish I50 is disjoint with vegetable. Must use full fallback.
            g.add((R.I50, RDF.type, T.Vegetable))
        return form
    return build


def negative(pipe, case):
    before = pipe.store.state()
    expected = {"missing": "SHACL", "cycle": "cycle", "dl": "DL", "disjoint": "Inconsistent",
                "cross": "Inconsistent", "tool": "ROBOT", "timeout": "timeout", "bad_output": "异常"}
    run = checks.run

    def fault(*args):
        if args[0] == "-cp":
            if case == "timeout":
                raise subprocess.TimeoutExpired("injected", 600)
            if case == "bad_output":
                return "incomplete"
        return run(*args)

    env = {"ROBOT_JAR": str(pipe.store.file.parent / "missing.jar")} if case == "tool" else {}
    with patch.dict(os.environ, env), patch.object(Builder, "build", corrupt(Builder.build, case)), \
            patch.object(checks, "run", fault):
        try:
            pipe.preview(sample())
        except subprocess.TimeoutExpired:
            assert case == "timeout"
        except ValueError as exc:
            msg = str(exc)
            if case == "dl":
                assert "DL" in msg or "Java 校验失败" in msg, msg
            elif case in ("cross", "disjoint"):
                assert any(k in msg for k in ("Inconsistent", "不一致", "inconsistent")), msg
            else:
                assert expected[case] in msg, msg
        else:
            raise AssertionError(f"accepted {case}")
    assert before == pipe.store.state() and not pipe.receipts._memory
    if case in ("disjoint", "cross"):
        fast = case == "disjoint" and os.environ["RECIPE_INFERENCE_FAST"] == "1"
        assert stages.get("classify_jvm" if fast else "hermit_jvm")
    if case == "dl":
        assert stages.get("robot_jvm") and not stages.get("hermit_jvm")
    return dict(rejected=True, unchanged=True, injection=case in ("timeout", "bad_output"))


def multi(pipe, realize=False):
    db = pipe.store
    for title, amount in [("旧稿汤", 3), ("家常鱼汤", 4)]:
        snap = db.snapshot()
        _, entry, *_ = pipe._prepare(sample(title, amount), snap, None, None, None)
        db._append(entry, snap.revision)
        if amount == 3:
            old = entry.key
    snap = db.snapshot()
    args = dict(replace=old, revision=snap.revision)
    draft = sample()
    pre = pipe.preview(draft, realize=realize, **args)
    if realize:
        assert str(P[pre["key"]]) in pre["checks"]["FishSoupRecipe"]
        assert stages.get("realize_jvm") and not stages.get("classify_jvm")
        assert db.snapshot() == snap
        return dict(classification=pre["checks"], unchanged=True)
    saved = pipe.confirm(draft, pre["token"], confirmed=True, accept_new=True, **args)
    current = db.snapshot()
    assert len(current.entries) == 2 and old not in {row.key for row in current.entries}
    lib = Library(pipe.catalog, current)
    detail = lib.detail(saved["saved"], Kitchen(allergens=["花生"]))
    assert detail["public_conservative"]["status"] == "未知"
    assert lib.detail(saved["saved"], Kitchen(avoid=["鱼"]))["personal_override"]["status"] == "冲突"
    g = current.graph()
    refs = [{g.value(u, R.refersToIngredient) for u in g.objects(P[e.key], R.hasIngredientUsage)}
            for e in current.entries]
    assert refs[0] == refs[1] and len(refs[0]) == 3
    return dict(revision=current.revision, shared=len(refs[0]), checks=saved["checks"],
                detail=digest(json.dumps(detail, sort_keys=True)), unknown=True, conflict=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("cases", nargs="*", default=["tool", "missing", "cycle", "dl", "disjoint",
                                                    "cross", "timeout", "bad_output", "multi", "realize"])
    parser.add_argument("--mode", choices=("0","1","both"), default="both")
    args = parser.parse_args()
    instrument()
    reference = {}
    for fast in (("0","1") if args.mode=="both" else (args.mode,)):
        os.environ["RECIPE_INFERENCE_FAST"] = fast
        catalog = Catalog()
        for case in args.cases:
            with TemporaryDirectory() as tmp:
                pipe = Pipeline(UserKB(Path(tmp)), catalog)
                stages.clear()
                start = perf_counter()
                outcome = multi(pipe, case == "realize") if case in ("multi", "realize") else negative(pipe, case)
                assert reference.setdefault(case, outcome) == outcome
                print(json.dumps(dict(fast=fast, case=case, ms=ms(start), outcome=outcome,
                                      stages=stages), ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
