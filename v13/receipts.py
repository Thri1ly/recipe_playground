"""Only same-process receipts carry validators' results. Never persist a bearer token."""
from contextlib import closing
from dataclasses import dataclass
import json
import secrets
import sqlite3
from threading import Lock
from time import monotonic, time

from .catalog import digest

TTL = 600
LIMIT = 32
STALE = "预览已失效或草稿、库版本已变化，请重新预览"


@dataclass(frozen=True)
class Receipt:
    binding: str
    realize: bool
    expires: float
    report: str | None = None


class Receipts:
    """Scoped to one Pipeline. CLI carries a binding across invocations, never a verdict."""
    def __init__(self, file=None):
        self.file = file
        self._memory = {}
        self._lock = Lock()

    def invalidate(self):
        # CLI has no cached verdict. The next invocation always runs all validators.
        with self._lock:
            self._memory.clear()

    def issue(self, binding, realize, result):
        token = secrets.token_hex(32)
        key = digest(token)
        if self.file is None:
            with self._lock:
                now = monotonic()
                self._memory = {k: r for k, r in self._memory.items() if r.expires > now}
                while len(self._memory) >= LIMIT:
                    del self._memory[next(iter(self._memory))]
                self._memory[key] = Receipt(binding, realize, now + TTL, json.dumps(result))
        else:
            self.file.parent.mkdir(exist_ok=True, parents=True)
            with closing(sqlite3.connect(self.file)) as db, db:
                db.execute("BEGIN IMMEDIATE")
                db.execute("""CREATE TABLE IF NOT EXISTS previews(
                    id TEXT PRIMARY KEY, binding TEXT, realize INTEGER, expires REAL)""")
                now = time()
                db.execute("DELETE FROM previews WHERE expires<=?", (now,))
                db.execute("INSERT INTO previews VALUES(?,?,?,?)", (key, binding, realize, now + TTL))
                db.execute("""DELETE FROM previews WHERE rowid IN (
                    SELECT rowid FROM previews ORDER BY rowid DESC LIMIT -1 OFFSET ?)""", (LIMIT,))
        return token

    def get(self, token, *, consume=False):
        key = digest(token)
        if self.file is None:
            with self._lock:
                receipt = self._memory.get(key)
                if receipt is None or receipt.expires <= monotonic():
                    raise ValueError(STALE)
                if consume:
                    del self._memory[key]
                return receipt
        if not self.file.is_file():
            raise ValueError(STALE)
        with closing(sqlite3.connect(self.file.as_uri() + "?mode=rw", uri=True)) as db, db:
            db.execute("BEGIN IMMEDIATE" if consume else "BEGIN")
            row = db.execute("SELECT binding,realize,expires FROM previews WHERE id=?", (key,)).fetchone()
            if row is None or not time() < row[2] <= time() + TTL:
                raise ValueError(STALE)
            if consume:
                db.execute("DELETE FROM previews WHERE id=?", (key,))
            return Receipt(row[0], bool(row[1]), row[2])
