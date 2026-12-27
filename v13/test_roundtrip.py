"""Full subprocess drill. No mock validators, no writes to the real notebook."""
import json
import os
import subprocess
import sys

from rdflib import RDF, Literal

from .catalog import P, ROOT, R, T, FULL, FULL_SHA, digest
from .store import UserKB

EXAMPLE = ROOT / "skills/recipe-ingest/examples/fish.json"


def test_roundtrip(tmp_path):
    def cli(*args, fail=False):
        run = subprocess.run([sys.executable, "-B", "-m", "v13", "--kb", str(tmp_path), *args],
                             cwd=ROOT, env={**os.environ, "PYTHONUTF8": "1"}, capture_output=True)
        assert run.returncode == int(fail), run.stderr.decode("utf8", "replace")
        return json.loads(run.stderr if fail else run.stdout)

    db = UserKB(tmp_path)
    assert "重复" in cli("preview", EXAMPLE, fail=True)["error"]
    variant = tmp_path / "variant.json"
    body = json.loads(EXAMPLE.read_bytes())
    body["source"]["url"] = "https://example.org/fixture.md"
    body["source"]["text"] = body["source"]["text"].replace("昂刺鱼豆腐汤","试制昂刺鱼豆腐汤")
    body["title"]["text"] = "试制昂刺鱼豆腐汤"
    variant.write_text(json.dumps(body),"utf8")
    preview = cli("preview", variant, "--realize")
    print(preview["checks"], preview["pending"], flush=True)
    assert not db.file.exists()
    assert [v for v in preview["checks"]["FishSoupRecipe"] if v.startswith(str(P))] == [str(P[preview["key"]])]
    assert preview["pending"] == sorted(["试制昂刺鱼豆腐汤", "昂刺鱼", "豆腐", "料酒", "条"])
    assert preview["hash"] == digest(body["source"]["text"])
    confirm = ("--token", preview["token"], "--confirm")
    error = cli("confirm", variant, *confirm, fail=True)
    assert "待确认" in error["error"] and not db.file.exists()
    edit = tmp_path / "edit.json"
    data = json.loads(variant.read_bytes())
    data["ingredients"][0]["choice"] = "沙光鱼"
    edit.write_text(json.dumps(data), "utf8")
    assert "重新预览" in cli("confirm", edit, *confirm, "--accept-new", fail=True)["error"]
    assert not db.file.exists()
    saved = cli("confirm", variant, *confirm, "--accept-new")
    print(saved, flush=True)
    assert saved["saved"] == preview["key"]
    assert cli("list") == [dict(key=saved["saved"], hash=preview["hash"], title="试制昂刺鱼豆腐汤")]
    before = db.snapshot()
    assert "重复" in cli("preview", variant, fail=True)["error"]
    assert db.snapshot() == before
    g = before.graph()
    rec = P[saved["saved"]]
    assert set(g.subjects(RDF.type, R.Recipe)) == {rec}
    assert len(list(g.objects(rec, R.hasStep))) == 5
    assert len(list(g.objects(rec, R.hasIngredientUsage))) == 9
    assert (P[saved["saved"] + "_u7"], R.refersToIngredient, R.I04) in g
    assert (P[saved["saved"] + "_q1"], R.quantityKind, Literal("Exact")) in g
    assert (P[saved["saved"] + "_q7"], R.quantityKind, Literal("Range")) in g
    assert (P[saved["saved"] + "_q9"], R.quantityKind, Literal("Unknown")) in g
    assert (rec, R.ingredientListComplete, Literal(False)) in g
    assert (rec, P.sourceUrl, Literal(data["source"]["url"])) in g
    assert len(list(g.subjects(RDF.type, T.Fish))) == 1
    assert digest(FULL.read_bytes()) == FULL_SHA
