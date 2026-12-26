"""Public Python seam. Confirmation always rebuilds and revalidates from the source."""
import json
import re
import unicodedata
from urllib.parse import unquote

from rdflib import Graph
import pantry

from . import checks
from .build import ALIASES, Builder, put
from .catalog import ROOT, Catalog, P, R, digest
from .contract import Draft
from .store import Entry, UserKB, Snapshot


def normalized(text):
    return re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", text).casefold())


def fingerprint(draft):
    aliases = ALIASES[R.Ingredient]
    items = sorted((pantry.preferred(aliases.get(i.choice or i.text, i.choice or i.text)),
                    re.sub(r"\s+", "", i.amount or ""), i.optional) for i in draft.ingredients)
    return digest(json.dumps([items, [normalized(s.text) for s in draft.steps]], ensure_ascii=False))


def duplicate(catalog, snapshot, draft, signature):
    url = draft.source.url
    content = normalized(draft.source.text)
    for key, row in catalog.records.items():
        if content == normalized("\n".join(catalog.sources[key])):
            return key
        if url and unquote(url).endswith("/" + row["source_path"]):
            return key
        if draft.title.text in (row["title"], row["dish"]):
            steps = sorted(catalog.base.objects(R[key], R.hasStep),
                           key=lambda s: int(catalog.base.value(s, R.stepIndex)))
            if [normalized(s.text) for s in draft.steps] == [
                    normalized(str(catalog.base.value(s, R.stepText))) for s in steps]:
                return key
    for row in snapshot.entries:
        src = json.loads(row.payload)["source"]
        if (signature == row.fingerprint or content == normalized(src["text"])
                or url and unquote(url) == unquote(src["url"] or "")):
            return row.key
    return None


class Pipeline:
    def __init__(self, store: UserKB, catalog=None):
        self.store = store
        self.catalog = catalog or Catalog()

    def _stage(self, data, token=None, *, accept_new=False, realize=False, replace=None, revision=None,
               derivation=None):
        draft = Draft.model_validate(data.model_dump() if isinstance(data, Draft) else data)
        snapshot = self.store.snapshot()
        current = snapshot.revision
        if derivation is not None:
            if replace or current != revision:
                raise ValueError("底菜或个人库已变化，请重新预览")
        elif draft.source.text.startswith("【实验室改良稿】"):
            raise ValueError("改良稿请在创新实验室预览")
        if replace:
            if snapshot.graph().value(P[replace], P.derivedFrom):
                raise ValueError("派生食谱保留历史版本，请在实验室另建改良稿")
            if current != revision or not any(e.key == replace for e in snapshot.entries):
                raise ValueError("个人食谱已变化，重新打开后修改")
            snapshot = Snapshot(tuple(e for e in snapshot.entries if e.key != replace))
        signature = fingerprint(draft)
        conflict = duplicate(self.catalog, snapshot, draft, signature)
        if conflict:
            raise ValueError(f"已有同源或重复菜谱 {conflict}")
        source = digest(draft.source.text)
        key = "U" + source[:20]
        personal = snapshot.graph()
        builder = Builder(self.catalog, key, personal)
        form = builder.build(draft)
        if derivation is not None:
            parent = derivation["base"]
            put(builder.graph, P[key], P.derivedFrom, R[parent] if parent in self.catalog.records else P[parent])
            put(builder.graph, P[key], P.baseVersion, derivation["version"])
            put(builder.graph, P[key], P.derivation, json.dumps(derivation, ensure_ascii=False, sort_keys=True))
        triples = "\n".join(sorted(builder.graph.serialize(format="nt").rstrip("\n").split("\n"))) + "\n"
        delta = Graph().parse(data=triples, format="nt")
        if set(delta) != set(builder.graph):
            raise ValueError("个人图序列化不一致")
        entry = Entry(key, source, signature, draft.model_dump_json(), triples)
        pending = sorted({m["name"] for m in builder.matches if m["status"] == "待确认"})
        preview = dict(key=key, hash=source, revision=current, replace=replace,
                       draft=draft.model_dump(), form=form, matches=builder.matches, pending=pending)
        stamp = digest(json.dumps(preview, sort_keys=True) + triples)
        if token is not None:
            if token != stamp:
                raise ValueError("草稿或库版本已变化，请重新预览")
            if pending and accept_new is not True:
                raise ValueError("请先核对并明确接受所有待确认实体")
        staged = (self.catalog.base + self.catalog.staging_overlay(personal + delta) + Graph().parse(ROOT / "v13/personal.ttl")
                  + personal + delta)
        result = checks.check(staged, self.catalog.base, realize=realize)
        return dict(**preview, token=stamp, checks=result), entry

    def preview(self, data, *, realize=False, replace=None, revision=None):
        return self._stage(data, realize=realize, replace=replace, revision=revision)[0]

    def confirm(self, data, token: str, *, confirmed: bool, accept_new=False, replace=None, revision=None):
        if confirmed is not True or not isinstance(token, str) or not token:
            raise ValueError("需要预览摘要和显式确认")
        preview, entry = self._stage(data, token, accept_new=accept_new, replace=replace, revision=revision)
        self.store._append(entry, preview["revision"], replace)
        return dict(saved=entry.key, checks=preview["checks"])
