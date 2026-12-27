"""Local SQLite storage for personal recipes, kitchen and weekly plans."""
import json
import secrets
import sqlite3
from contextlib import closing, contextmanager
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from rdflib import Graph

from .catalog import ROOT, digest


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64,
                                        pattern=r"^[^\x00-\x1f<>]+$")]
Names = Annotated[list[Name], Field(max_length=300)]


class Kitchen(Contract):
    enabled: bool = True
    ingredients: Names = []
    equipment: Names = []
    avoid: Names = []
    allergens: Names = []
    # Manually checked label claims, keyed by the exact seasoning identity.
    contains: dict[Name, Names] = Field(default_factory=dict, max_length=100)
    absent: dict[Name, Names] = Field(default_factory=dict, max_length=100)

    @property
    def revision(self):
        return digest(self.model_dump_json())


@dataclass(frozen=True)
class Entry:
    key: str
    source: str
    fingerprint: str
    payload: str
    triples: str


@dataclass(frozen=True)
class Snapshot:
    entries: tuple[Entry, ...] = ()

    @cached_property
    def revision(self):
        return digest(json.dumps([vars(e) for e in self.entries], sort_keys=True))

    def graph(self):
        result = Graph()
        for row in self.entries:
            result.parse(data=row.triples, format="nt")
        return result


@dataclass(frozen=True)
class State:
    snapshot: Snapshot
    kitchen: Kitchen
    generation: str
    identity: tuple


class UserKB:
    def __init__(self, directory: Path = ROOT / "user_kb"):
        self.file = Path(directory).resolve() / "notebook.sqlite3"

    @contextmanager
    def _transaction(self):
        self.file.parent.mkdir(exist_ok=True, parents=True)
        with closing(sqlite3.connect(self.file)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("""CREATE TABLE IF NOT EXISTS recipes(
                key TEXT PRIMARY KEY, source TEXT UNIQUE, fingerprint TEXT UNIQUE,
                payload TEXT NOT NULL, triples TEXT NOT NULL)""")
            db.execute("CREATE TABLE IF NOT EXISTS kitchen(id INTEGER PRIMARY KEY, data TEXT NOT NULL)")
            yield db

    def _put_kitchen(self, db, profile):
        data = Kitchen.model_validate(profile.model_dump()).model_dump_json()
        db.execute("INSERT OR REPLACE INTO kitchen VALUES(1, ?)", (data,))
        self._advance(db)

    def save_kitchen(self, profile: Kitchen, expected=None):
        with self._transaction() as db:
            if expected is not None and self._state(db).kitchen.revision != expected:
                raise ValueError("厨房已变化，请刷新后重新编辑")
            self._put_kitchen(db, profile)

    @staticmethod
    def _advance(db):
        # Content hashes alone cannot detect an edit followed by its inverse.
        db.execute("CREATE TABLE IF NOT EXISTS notebook_version(id INTEGER PRIMARY KEY, nonce TEXT)")
        db.execute("INSERT OR REPLACE INTO notebook_version VALUES(1, ?)", (secrets.token_hex(16),))

    @contextmanager
    def _reader(self):
        with closing(sqlite3.connect(self.file.as_uri() + "?mode=ro", uri=True)) as db:
            db.execute("BEGIN")
            yield db

    @staticmethod
    def _value(db, table, column, key):
        # Table/column pairs are fixed by callers, never taken from the request.
        if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone():
            row = db.execute(f"SELECT data FROM {table} WHERE {column}=?", (key,)).fetchone()
            if row:
                return row[0]

    def _kitchen(self, db):
        raw = self._value(db, "kitchen", "id", 1)
        return Kitchen.model_validate_json(raw) if raw is not None else Kitchen()

    def _state(self, db):
        generation = ""
        if db.execute("SELECT 1 FROM sqlite_master WHERE name='notebook_version'").fetchone():
            record = db.execute("SELECT nonce FROM notebook_version WHERE id=1").fetchone()
            if not record or not isinstance(record[0], str) or not record[0]:
                raise ValueError("库版本记录缺失，请检查个人库")
            generation = record[0]
        try:
            stat = self.file.stat()
        except FileNotFoundError as error:
            raise ValueError("个人库已变化，请重新预览") from error
        return State(self._snapshot(db), self._kitchen(db), generation, (str(self.file), stat.st_dev, stat.st_ino))

    def state(self):
        if not self.file.exists():
            return State(Snapshot(), Kitchen(), "", (str(self.file),))
        with self._reader() as db:
            return self._state(db)

    def _week_context(self, db, monday):
        state = self._state(db)
        saved = self._value(db, "weeks", "monday", monday)
        return state.snapshot, state.kitchen, saved, state.generation

    def week_context(self, monday):
        if not self.file.exists():
            return Snapshot(), Kitchen(), None, ""
        with self._reader() as db:
            return self._week_context(db, monday)

    def save_week(self, monday, data, expected):
        with self._transaction() as db:
            if self._week_context(db, monday) != expected:
                raise ValueError("档案、食谱或本周已变化，请刷新后重试")
            db.execute("CREATE TABLE IF NOT EXISTS weeks(monday TEXT PRIMARY KEY, data TEXT NOT NULL)")
            db.execute("INSERT OR REPLACE INTO weeks VALUES (?,?)", (monday, data))

    def prep(self, monday, slot, expected):
        if not self.file.exists():
            if expected[2] is not None:
                raise ValueError("周计划已变化，请刷新")
            return None
        with self._reader() as db:
            if self._week_context(db, monday) != expected:
                raise ValueError("档案或周计划已变化，请刷新")
            return self._value(db, "meal_prep", "slot", slot)

    def save_prep(self, monday, slot, expected, previous, data):
        with self._transaction() as db:
            if self._week_context(db, monday) != expected or self._value(db, "meal_prep", "slot", slot) != previous:
                raise ValueError("备菜、档案或周计划已变化，请刷新")
            db.execute("CREATE TABLE IF NOT EXISTS meal_prep(slot TEXT PRIMARY KEY, data TEXT NOT NULL)")
            db.execute("INSERT OR REPLACE INTO meal_prep VALUES (?,?)", (slot, data))

    def add_ingredients(self, monday, expected, names):
        from .risk import canonical

        with self._transaction() as db:
            current = self._week_context(db, monday)
            if current != expected:
                raise ValueError("档案、食谱或本周已变化，请刷新后重试")
            profile = current[1]
            known = {canonical(name) for name in profile.ingredients}
            added = []
            for name in names:
                key = canonical(name)
                if key not in known:
                    known.add(key)
                    added.append(name)
            if added:
                if len(profile.ingredients) + len(added) > 300:
                    raise ValueError("现有食材最多 300 项，请整理厨房后再加入")
                profile.ingredients.extend(added)
                self._put_kitchen(db, profile)
            return added

    def kitchen(self):
        if not self.file.exists():
            return Kitchen()
        with self._reader() as db:
            return self._kitchen(db)

    @staticmethod
    def _snapshot(db):
        # The initial CREATE TABLE is rolled back too if the first write fails.
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name='recipes'").fetchone():
            return Snapshot()
        rows = db.execute("SELECT key,source,fingerprint,payload,triples FROM recipes ORDER BY key")
        return Snapshot(tuple(Entry(*row) for row in rows))

    def snapshot(self):
        if not self.file.exists():
            return Snapshot()
        with self._reader() as db:
            return self._snapshot(db)

    def remove(self, key, revision):
        self._write(None, revision, key)

    def _append(self, entry: Entry, revision: str, replace=None, *, kitchen=None, guard=None):
        self._write(entry, revision, replace, kitchen, guard)

    def _write(self, entry, revision, replace, kitchen=None, guard=None):
        with self._transaction() as db:
            current = self._state(db)
            if kitchen is not None and current.kitchen != kitchen:
                raise ValueError("厨房已变化，请重新预览")
            if current.snapshot.revision != revision:
                raise ValueError("个人库已变化，请重新预览")
            if guard is not None:
                guard(current)
            self._advance(db)
            if replace:
                if db.execute("DELETE FROM recipes WHERE key=?", (replace,)).rowcount != 1:
                    raise ValueError("个人食谱不存在")
            if entry is None:
                return
            db.execute("INSERT INTO recipes VALUES(?,?,?,?,?)",
                       (entry.key, entry.source, entry.fingerprint, entry.payload, entry.triples))
