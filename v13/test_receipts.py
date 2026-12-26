"""Control-flow and transaction tests. Real validators run separately."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import sqlite3
from threading import Barrier

import pytest
from rdflib import RDF

from . import checks, receipts
from .catalog import Catalog, P, R
from .contract import offline
from .ingest import Pipeline
from .store import UserKB, Kitchen


def dish(name="家常试作汤"):
    return offline(f"{name}\n食材：番茄 2个、家制山岚粉 1克\n步骤：\n1. 加水煮熟。")


def save(pipe, token, data=None, **kw):
    return pipe.confirm(data or dish(), token, confirmed=True, accept_new=True, **kw)


@pytest.fixture(scope="module")
def catalog():
    return Catalog()


@pytest.fixture
def pipe(tmp_path, catalog, monkeypatch):
    calls = []

    def validate(graph, base, **kw):
        calls.append(len(graph))
        return dict(SHACL=True, DL=True, consistent=True, unsatisfiable=[], triples=len(graph))

    monkeypatch.setenv("RECIPE_INFERENCE_FAST", "1")
    monkeypatch.setattr(checks, "check", validate)
    monkeypatch.setattr(checks, "runtime_version", lambda: "test-tools")
    result = Pipeline(UserKB(tmp_path), catalog)
    result.calls = calls
    return result


def test_binding_and_single_use(pipe):
    one = pipe.preview(dish())
    two = pipe.preview(dish())
    assert one["token"] != two["token"] and len(pipe.calls) == 2
    one["pending"].clear()
    one["checks"]["DL"] = False
    with pytest.raises(ValueError, match="待确认"):
        pipe.confirm(dish(), one["token"], confirmed=True)
    edited = dish()
    edited.ingredients[0].amount = None  # same source and recipe key
    for token, data in [(one["token"], edited), (one["token"], dish("改名汤")), ("0"*64, dish())]:
        with pytest.raises(ValueError):
            save(pipe, token, data)
    assert not pipe.store.snapshot().entries
    saved = save(pipe, one["token"])
    assert saved["checks"]["DL"] and len(pipe.calls) == 2
    pipe.store.remove(saved["saved"], pipe.store.snapshot().revision)
    for item in (one, two):
        with pytest.raises(ValueError):
            save(pipe, item["token"])
    assert not pipe.store.snapshot().entries


def test_expiry_and_eviction(pipe, monkeypatch):
    monkeypatch.setattr(receipts, "LIMIT", 1)
    first = pipe.preview(dish())["token"]
    second = pipe.preview(dish())["token"]
    with pytest.raises(ValueError):
        save(pipe, first)
    now = receipts.monotonic()
    monkeypatch.setattr(receipts, "monotonic", lambda: now + receipts.TTL + 1)
    with pytest.raises(ValueError):
        save(pipe, second)
    assert not pipe.store.snapshot().entries


def test_restart_cross_store_and_profile(pipe, tmp_path):
    token = pipe.preview(dish())["token"]
    with pytest.raises(ValueError):
        save(Pipeline(pipe.store, pipe.catalog), token)
    old = pipe.store
    pipe.store = UserKB(tmp_path / "other")
    with pytest.raises(ValueError):
        save(pipe, token)
    assert not pipe.store.snapshot().entries
    pipe.store = old
    old.save_kitchen(Kitchen(avoid=["番茄"]))
    with pytest.raises(ValueError):
        save(pipe, token)
    old.save_kitchen(Kitchen())
    with pytest.raises(ValueError):
        save(pipe, token)
    assert not old.snapshot().entries


def test_tools_rules_and_switch(pipe, monkeypatch):
    token = pipe.preview(dish())["token"]
    with monkeypatch.context() as m:
        m.setattr(checks, "runtime_version", lambda: "other-jar")
        with pytest.raises(ValueError):
            save(pipe, token)
    with monkeypatch.context() as m:
        m.setattr(checks, "rules_version", lambda: "modified-shapes")
        with pytest.raises(ValueError):
            save(pipe, token)
    token = pipe.preview(dish())["token"]
    with monkeypatch.context() as m:
        m.setenv("RECIPE_INFERENCE_FAST", "0")
        with pytest.raises(ValueError):
            save(pipe, token)
    def missing():
        raise OSError("missing tool")
    monkeypatch.setattr(checks, "runtime_version", missing)
    with pytest.raises(OSError):
        save(pipe, token)
    monkeypatch.setattr(checks, "runtime_version", lambda: "test-tools")
    with pytest.raises(ValueError):
        save(pipe, token)
    assert not pipe.store.snapshot().entries


@pytest.mark.parametrize("part", ["SHACL", "DL", "consistent", "unsatisfiable", "triples"])
def test_incomplete_never_issues(pipe, monkeypatch, part):
    def incomplete(graph, *args, **kw):
        result = dict(SHACL=True, DL=True, consistent=True, unsatisfiable=[], triples=len(graph))
        result.pop(part)
        return result
    monkeypatch.setattr(checks, "check", incomplete)
    with pytest.raises(ValueError):
        pipe.preview(dish())
    assert not pipe.store.file.exists()


def test_concurrent_replay_and_noop_edit(pipe):
    key = save(pipe, pipe.preview(dish())["token"])["saved"]
    scope = dict(replace=key, revision=pipe.store.snapshot().revision)
    token = pipe.preview(dish(), **scope)["token"]
    with pytest.raises(ValueError):
        save(pipe, token)
    gate = Barrier(2)

    def attempt():
        gate.wait(timeout=10)
        try:
            return save(pipe, token, **scope)["saved"]
        except ValueError:
            return None
    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(lambda _: attempt(), range(2)))
    assert results.count(key) == 1 and results.count(None) == 1
    assert pipe.store.snapshot().revision == scope["revision"]
    with pytest.raises(ValueError):
        save(pipe, token, **scope)
    assert len(pipe.calls) == 2


def test_transaction_recheck_and_rollback(pipe, monkeypatch):
    token = pipe.preview(dish())["token"]
    original = pipe.store._transaction

    @contextmanager
    def race():
        with original() as db:
            db.execute("INSERT INTO kitchen VALUES(1, ?)", (Kitchen(allergens=["花生"]).model_dump_json(),))
            yield db

    monkeypatch.setattr(pipe.store, "_transaction", race)
    with pytest.raises(ValueError):
        save(pipe, token)
    assert not pipe.store.snapshot().entries and pipe.store.kitchen() == Kitchen()

    # Even a rolled-back first BEGIN can create a new, empty SQLite file.
    token = pipe.preview(dish())["token"]

    @contextmanager
    def rollback():
        with original() as db:
            yield db
            assert db.execute("SELECT count(*) FROM recipes").fetchone()[0] == 1
            raise sqlite3.OperationalError("commit interrupted")

    monkeypatch.setattr(pipe.store, "_transaction", rollback)
    with pytest.raises(sqlite3.OperationalError):
        save(pipe, token)
    assert not pipe.store.snapshot().entries


def test_edit_preserves_original_on_failure(pipe, monkeypatch):
    key = save(pipe, pipe.preview(dish())["token"])["saved"]
    before = pipe.store.snapshot()
    scope = dict(replace=key, revision=before.revision)
    change = dish("改名汤")
    token = pipe.preview(change, **scope)["token"]
    original = pipe.store._transaction

    @contextmanager
    def rollback():
        with original() as db:
            db.execute("""CREATE TEMP TRIGGER fail BEFORE INSERT ON recipes
                           BEGIN SELECT RAISE(ABORT, 'interrupted'); END""")
            yield db

    monkeypatch.setattr(pipe.store, "_transaction", rollback)
    with pytest.raises(sqlite3.IntegrityError):
        save(pipe, token, change, **scope)
    assert pipe.store.snapshot() == before


def test_full_recheck_when_disabled_or_cli(pipe, monkeypatch):
    monkeypatch.setenv("RECIPE_INFERENCE_FAST", "0")
    normal = Pipeline(pipe.store, pipe.catalog)
    token = normal.preview(dish())["token"]
    save(normal, token)
    assert len(pipe.calls) == 2
    monkeypatch.setenv("RECIPE_INFERENCE_FAST", "1")
    other = UserKB(pipe.store.file.parent / "cli")
    token = Pipeline(other, pipe.catalog, cli=True).preview(dish())["token"]
    assert not other.file.exists()
    with pytest.raises(ValueError):
        save(Pipeline(other, pipe.catalog), token)
    save(Pipeline(other, pipe.catalog, cli=True), token)
    assert len(pipe.calls) == 4
    assert (P[other.snapshot().entries[0].key], RDF.type, R.Recipe) in other.snapshot().graph()
    with pytest.raises(ValueError):
        save(Pipeline(other, pipe.catalog, cli=True), token)
