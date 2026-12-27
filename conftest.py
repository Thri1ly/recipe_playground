"""Run edition-sensitive tests on both sets of data with today's implementation."""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from shutil import copyfile

import pytest


@dataclass(frozen=True)
class Edition:
    total: int
    fish_soups: frozenset

    @property
    def legacy(self):
        return self.total == 168


SOUPS = frozenset({"昂刺鱼豆腐汤", "鲫鱼豆腐汤", "宋嫂鱼羹", "奶白鱼汤"})


@pytest.fixture(params=[Edition(168, SOUPS), Edition(400, SOUPS | {"白菜豆腐鱼头汤"})],
                ids=["v1.0.0", "family-400"])
def edition(request, monkeypatch, tmp_path):
    """Select inputs only. Never swap the application, validator or inference code."""
    import corpus
    from v14.prep import knowledge

    version = request.param
    # Both versions use unchanged, locked base recipes and the original first volume.
    assert sha256((corpus.HERE / "lock.json").read_bytes()).hexdigest() == (
        "f8244f74eaa52b1bbb8a9a3f369f19ec5f9118d9ea1a9feedf11a2a86a7b3c4a")
    if version.legacy:
        def attach_first(catalog):
            corpus.attach_volume(catalog, corpus.HERE, 114)

        monkeypatch.setattr(corpus, "attach", attach_first)
        # Only this graph changed. Cards and source references are unchanged.
        data = tmp_path / "prep-v1"
        data.mkdir()
        old = Path(__file__).parent / "tests/fixtures/v1.0.0/handling.ttl"
        assert sha256(old.read_bytes()).hexdigest() == (
            "fcfaf2055170c12663d2829e0eae68d01214edd9f79ec6b0cb3ba5467b092774")
        copyfile(old, data / old.name)
        for name in ("sources.tsv", "cards.tsv"):
            copyfile(knowledge.HERE / name, data / name)
        monkeypatch.setattr(knowledge, "HERE", data)
    knowledge.knowledge.cache_clear()
    try:
        yield version
    finally:
        knowledge.knowledge.cache_clear()


@pytest.fixture
def edition_library(edition):
    from v13.catalog import Catalog
    from v13.library import Library
    from v13.store import Snapshot

    return Library(Catalog(), Snapshot())


@pytest.fixture
def edition_api(edition, tmp_path):
    from fastapi.testclient import TestClient
    from v13.web import create_app

    with TestClient(create_app(tmp_path / "notebook"), base_url="http://127.0.0.1:8731") as client:
        client.headers["X-Notebook"] = client.get("/api/session").json()["token"]
        yield client
