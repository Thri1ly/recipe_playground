"""Public Python seam. Confirmation binds a full validation to exactly one authorized write."""
from functools import cached_property
import json
import re
import unicodedata
from urllib.parse import unquote

from rdflib import Graph
from rdflib.graph import ReadOnlyGraphAggregate
import pantry

from . import checks
from .build import ALIASES, Builder, put
from .catalog import ROOT, Catalog, P, R, digest, fast_enabled
from .contract import Draft
from .risk import assess
from .receipts import Receipts, STALE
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
        if url and (unquote(url).split("#")[0].endswith("/" + row["source_path"])
                    or unquote(url) == unquote(row.get("url",""))):
            return key
        if draft.title.text in (row["title"], row["dish"]):
            graph = catalog.corpus if key in catalog.versions else catalog.base
            steps = sorted(graph.objects(R[key], R.hasStep),
                           key=lambda s: int(graph.value(s, R.stepIndex)))
            if [normalized(s.text) for s in draft.steps] == [
                    normalized(str(graph.value(s, R.stepText))) for s in steps]:
                return key
    for row in snapshot.entries:
        src = json.loads(row.payload)["source"]
        if (signature == row.fingerprint or content == normalized(src["text"])
                or url and unquote(url) == unquote(src["url"] or "")):
            return row.key
    return None


class Pipeline:
    def __init__(self, store: UserKB, catalog=None, *, cli=False):
        self.store = store
        self.catalog = catalog or Catalog()
        self.cli = cli
        self._audit = None
        self.receipts = Receipts(store.file.with_name("previews.sqlite3") if cli else None)

    @cached_property
    def _templates(self):
        # Only immutable triples and namespace bindings survive a request.
        def freeze(g):
            return tuple(g.namespaces()), tuple(g)
        return freeze(Graph().parse(ROOT / "v13/personal.ttl")), freeze(checks.shapes(self.catalog.base))

    def _validate(self, personal, delta, realize, fast, version):
        base = self.catalog.base
        if fast:
            schema, rules = self._templates
            shape_graph = Graph()
            for prefix, uri in rules[0]:
                shape_graph.bind(prefix, uri)
            shape_graph += rules[1]
            staged = checks.StagingGraph(shape_graph)
            staged.separate_classes = all(self.catalog.private_only(g) for g in (personal, delta))
            if staged.separate_classes and not realize:
                staged.version = (version[0],version[1],id(checks.validate),id(checks.shacl),
                                  id(checks.exact_roundtrip),id(checks.run),id(checks.check),id(checks.reason))
                staged.previous = self._audit
                staged.static_seed = lambda: frozenset(base).union(
                    self.catalog.staging_overlay(Graph()),schema[1])
            self.catalog.staging_overlay(ReadOnlyGraphAggregate([personal,delta]),into=staged)
            for graph in (base, personal, delta):
                for prefix, uri in graph.namespaces():
                    staged.bind(prefix, uri)
                staged += graph
            for prefix, uri in schema[0]:
                staged.bind(prefix, uri)
            staged += schema[1]
        else:
            overlay = self.catalog.staging_overlay(personal + delta)
            staged = base + overlay + Graph().parse(ROOT / "v13/personal.ttl") + personal + delta
        size = len(staged)
        try:
            result = checks.check(staged, base, realize=realize)
            checks.require_complete(result, size, realize)
            if not fast or staged.audit is not None:
                self._audit = staged.audit if fast else None
        except Exception:
            self._audit = None
            self.receipts.invalidate()
            raise
        return result

    def _version(self):
        try:
            if checks.rules_version() != checks.LOADED_RULES:
                raise ValueError("图或规则已变化，请重启并重新预览")
            runtime = checks.runtime_version()
        except Exception:
            self._audit = None
            self.receipts.invalidate()
            raise
        return [checks.LOADED_RULES, runtime, sorted(self.catalog.versions.items()), fast_enabled(), self.cli,
                None if self.cli else [id(f) for f in (checks.check, checks.shacl, checks.validate,
                                                       checks.reason, checks.run)]]

    def _prepare(self, draft, snapshot, replace, revision, derivation):
        current = snapshot.revision
        if derivation is not None:
            if replace is not None or current != revision:
                raise ValueError("底菜或个人库已变化，请重新预览")
        elif draft.source.text.startswith("【实验室改良稿】"):
            raise ValueError("改良稿请在创新实验室预览")
        if replace is not None:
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
        return preview, entry, personal, delta

    def _stage(self, data, token=None, *, accept_new=False, realize=False, replace=None, revision=None,
               derivation=None, lab_context=None):
        draft = Draft.model_validate(data.model_dump() if isinstance(data, Draft) else data)
        state = self.store.state()
        receipt = self.receipts.get(token) if token is not None else None
        if receipt:
            realize = receipt.realize
        if lab_context and (state.snapshot, state.kitchen) != lab_context[:2]:
            raise ValueError("厨房或底菜已变化，请重新预览")
        fast = fast_enabled()
        initial = self._prepare(draft, state.snapshot, replace, revision, derivation)
        if receipt and initial[0]["pending"] and accept_new is not True:
            raise ValueError("请先核对并明确接受所有待确认实体")
        with checks.pinned_hashes(receipt is not None and fast and not self.cli):
            version = self._version()

            def prepare(current, initial=None):
                preview, entry, personal, delta = initial or self._prepare(
                    draft, current.snapshot, replace, revision, derivation)
                if receipt and preview["pending"] and accept_new is not True:
                    raise ValueError("请先核对并明确接受所有待确认实体")
                graph = ReadOnlyGraphAggregate([delta, personal, self.catalog.base, self.catalog.overlay])
                risk = assess(graph, P[entry.key], current.kitchen)
                scope = "derive" if derivation is not None else "edit" if replace is not None else "add"
                binding = digest(json.dumps([
                    scope, revision, derivation, preview, entry.fingerprint, entry.triples, risk,
                    state.identity, current.generation, current.kitchen.model_dump(), version, realize,
                ], sort_keys=True))
                if receipt and binding != receipt.binding:
                    raise ValueError(STALE)
                return preview, entry, personal, delta, binding

            preview, entry, personal, delta, binding = prepare(state, initial)
            if receipt and fast and not self.cli:
                result = json.loads(receipt.report)
            else:
                result = self._validate(personal, delta, realize, fast, version)
            if not receipt:
                if self.store.state() != state or self._version() != version:
                    raise ValueError(STALE)
                token = self.receipts.issue(binding, realize, result)
                return dict(**preview, token=token, checks=result)

            def guard(locked):
                # BEGIN IMMEDIATE has locked writers. A first insert may have just created the file.
                if (locked.identity[:len(state.identity)] != state.identity or locked.snapshot != state.snapshot
                        or locked.generation != state.generation or locked.kitchen != state.kitchen):
                    raise ValueError(STALE)
                if lab_context:
                    lab_context[2](locked.kitchen)
                if prepare(locked)[1] != entry or self._version() != version:
                    raise ValueError(STALE)
                if self.receipts.get(token, consume=True) != receipt:
                    raise ValueError(STALE)

            self.store._append(entry, preview["revision"], replace, kitchen=state.kitchen, guard=guard)
            return dict(saved=entry.key, checks=result)

    def preview(self, data, *, realize=False, replace=None, revision=None):
        return self._stage(data, realize=realize, replace=replace, revision=revision)

    def confirm(self, data, token: str, *, confirmed: bool, accept_new=False, replace=None, revision=None):
        if confirmed is not True or not isinstance(token, str) or not token:
            raise ValueError("需要预览凭据和显式确认")
        return self._stage(data, token, accept_new=accept_new, replace=replace, revision=revision)
