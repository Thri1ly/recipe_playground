"""Isolation, cheap rechecks and the classification boundary."""
import os
from pathlib import Path
import sqlite3
from unittest.mock import patch

import owlready2
import pytest
from fastapi.testclient import TestClient
from rdflib import Graph
from rdflib.graph import ReadOnlyGraphAggregate

from . import checks
from .catalog import Catalog, ROOT
from .contract import offline
from .ingest import Pipeline
from .library import Library, Request
from .store import UserKB, Kitchen, Snapshot
from .web import create_app


def sample():
    return offline("清爽试制汤\n食材：番茄 2个、盐 1克\n步骤：切块煮熟。")


def test_pinned_bytes_and_same_stat(tmp_path, monkeypatch):
    path = tmp_path / "rules.ttl"
    path.write_bytes(b"aaaa")
    stamp = path.stat().st_mtime_ns
    monkeypatch.setattr(checks, "RULES", (path,))
    old = checks.rules_version()
    with checks.pinned_hashes(True):
        assert checks.rules_version() == old
        if os.name == "nt":
            with pytest.raises(PermissionError):
                path.write_bytes(b"bbbb")
            replacement = tmp_path / "swap"
            replacement.write_bytes(b"bbbb")
            with pytest.raises(PermissionError):
                replacement.replace(path)
        assert checks.rules_version() == old
    path.write_bytes(b"bbbb")
    os.utime(path, ns=(stamp, stamp))
    assert path.stat().st_mtime_ns == stamp and path.stat().st_size == 4
    assert checks.rules_version() != old


def test_empty_generation_and_competing_writer(tmp_path):
    db = UserKB(tmp_path)
    db.save_kitchen(Kitchen())
    with db._transaction() as writer:
        writer.execute("DELETE FROM notebook_version")
        with pytest.raises(sqlite3.OperationalError, match="locked"):
            with sqlite3.connect(db.file, timeout=0) as blocked:
                blocked.execute("BEGIN IMMEDIATE")
    with pytest.raises(ValueError, match="版本"):
        db.state()
    assert not db.snapshot().entries


def test_views_across_updates(tmp_path, monkeypatch, edition):
    monkeypatch.setenv("RECIPE_INFERENCE_FAST", "1")
    c = Catalog()
    db = UserKB(tmp_path)
    pipe = Pipeline(db, c)
    empty = Library(c, Snapshot())
    assert len(empty.rows) == edition.total
    for amount in ("1克", "2克"):
        d = offline(sample().source.text.replace("1克", amount))
        snap = db.snapshot()
        replace = snap.entries[0].key if snap.entries else None
        _, row, *_ = pipe._prepare(d, snap, replace, snap.revision, None)
        db._append(row, snap.revision, replace)
        state = db.snapshot()
        with patch.object(Library, "project", autospec=True, side_effect=Library.project) as project:
            updated = Library(c, state)
            assert project.call_count == 1
        assert not any(isinstance(g, ReadOnlyGraphAggregate) for g in updated.graph.graphs)
        assert len(updated.rows) == edition.total + 1 and len(empty.rows) == edition.total
        with monkeypatch.context() as m:
            m.setenv("RECIPE_INFERENCE_FAST", "0")
            full = Library(c, state)
        assert full.rows == updated.rows
        assert updated.rows.keys() - empty.rows.keys() == {row.key}
        assert all(updated.rows[k] == item for k, item in empty.rows.items())
        assert set(full.graph) == set(updated.graph)
        assert len(full.graph) == len(updated.graph)
        for key in ("R09", row.key):
            profile = Kitchen(avoid=["盐"])
            assert updated.detail(key, profile) == full.detail(key, profile)
        assert updated.recommend(Request(text="汤"), profile) == full.recommend(Request(text="汤"), profile)
        updated.rows["R09"]["ingredients"].clear()
        old_title = c.records["R09"]["title"]
        detail = updated.detail("R09", Kitchen())
        detail["source"].clear()
        detail["lines"].clear()
        assert c.records["R09"]["title"] == old_title and c.sources["R09"]
        other = Library(c, UserKB(tmp_path / "other").snapshot())
        assert other.rows["R09"]["ingredients"] and row.key not in other.rows
    db.remove(row.key, db.snapshot().revision)
    assert Library(c, db.snapshot()).rows == empty.rows


def test_web_replay_and_restart(tmp_path, monkeypatch):
    monkeypatch.setenv("RECIPE_INFERENCE_FAST", "1")
    monkeypatch.setattr(checks, "runtime_version", lambda: "fixture")
    monkeypatch.setattr(checks, "check", lambda graph, *args, **kw: dict(
        SHACL=True, consistent=True, DL=True, unsatisfiable=[], triples=len(graph)))

    def client(folder):
        # In-process ASGI only.
        c = TestClient(create_app(folder, 49321), base_url="http://127.0.0.1:49321")
        c.headers.update({"X-Notebook": c.get("/api/session").json()["token"]})
        return c

    with client(tmp_path) as current:
        draft = sample().model_dump()
        preview = current.post("/api/preview", json={"draft": draft}).json()
        body = dict(draft=draft, token=preview["token"], confirmed=True, accept_new=True)
        for folder in (tmp_path, tmp_path / "other"):
            with client(folder) as other:
                assert other.post("/api/confirm", json=body).status_code == 422
                assert not UserKB(folder).snapshot().entries
        assert current.post("/api/confirm", json={**body, "checks": preview["checks"]}).status_code == 422
        assert current.post("/api/confirm", json={**body, "token": "0"*64}).status_code == 422
        assert current.post("/api/confirm", json=body).status_code == 200
        assert current.post("/api/confirm", json=body).status_code == 422
        assert len(UserKB(tmp_path).snapshot().entries) == 1


@pytest.mark.parametrize("extra", [
    ":C owl:equivalentClass [ a owl:Class ; owl:oneOf ( :x ) ] .",
    ":C owl:hasKey ( :p ) .",
    ":C rdfs:subClassOf [ a owl:Restriction ; owl:onProperty owl:topObjectProperty ; owl:someValuesFrom :C ] .",
])
def test_classifier_guard(tmp_path, extra):
    nt = tmp_path / "guard.nt"
    Graph().parse(data="""@prefix : <urn:example:> .
        @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
        @prefix owl: <http://www.w3.org/2002/07/owl#> .
        :C a owl:Class . :p a owl:ObjectProperty . :x a owl:NamedIndividual .
        """ + extra, format="turtle").serialize(nt, format="nt", encoding="utf-8")
    h = Path(owlready2.__file__).parent / "hermit"
    result = checks.run("-cp", os.pathsep.join(map(str, (h, h / "HermiT.jar"))),
                        str(ROOT / "v13/Classify.java"), nt.as_uri())
    assert result.strip() == "FALLBACK"


@pytest.mark.parametrize("prop,target", [
    ("owl:topObjectProperty", "[ a owl:Class ; owl:complementOf :C ]"),
    ("owl:topDataProperty", "rdfs:Literal"),
    (":p", "[ a owl:Class ; owl:complementOf :C ]"),
])
def test_nested_assertion_classification(monkeypatch, prop, target):
    # All objects are successors of :x via the top role, so C must be empty.
    # Force the split here, independent of the recipe builder's private_only guard.
    graph = checks.StagingGraph(Graph())
    graph.parse(data=f"""@prefix : <urn:example:> .
        @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
        @prefix owl: <http://www.w3.org/2002/07/owl#> .
        :C a owl:Class . :p a owl:ObjectProperty . :x a owl:NamedIndividual .
        :x a [ a owl:Restriction ; owl:onProperty {prop} ; owl:allValuesFrom {target} ] .
        """, format="turtle")
    calls = []
    run = checks.run

    def trace(*args):
        output = run(*args)
        if args[0] == "-cp":
            if "-U" in args:
                calls.append("full")
                if prop == "owl:topObjectProperty":
                    assert "<urn:example:C>" in output
            else:
                calls.append(output.strip())
        return output

    monkeypatch.setattr(checks, "run", trace)
    results = []
    for split in (False, True):
        graph.separate_classes = split
        if prop == "owl:topObjectProperty":
            with pytest.raises(ValueError, match="不可满足类"):
                checks.reason(graph)
        else:
            results.append(checks.reason(graph))
    if results:
        assert results[0] == results[1]
    assert calls == (["full", "CONSISTENT CLASSIFIED"] if prop == ":p"
                     else ["full", "FALLBACK", "full"])


def test_exact_roundtrip_detects_changed_list(tmp_path):
    graph = Graph().parse(data='@prefix : <urn:test:> . :s :p ( :x :y ) .', format="turtle")
    nt = tmp_path / "list.nt"
    graph.serialize(nt, format="nt", encoding="utf-8")
    assert checks.exact_roundtrip(nt, graph)
    nt.write_bytes(nt.read_bytes().replace(b"urn:test:y", b"urn:test:z"))
    assert not checks.exact_roundtrip(nt, graph)
