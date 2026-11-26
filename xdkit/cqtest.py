"""Competency-question tests: one directory per test under `<tests root>/cq/`
(and error-provocation tests under `<tests root>/provoke/`).

Each directory holds `test.yaml`, plus `query.rq` and `expected.tsv` when the
kind needs them. Kinds:

  select        query.rq returns the rows in expected.tsv   (VCQ)
  ask           query.rq returns expect.ask                 (inference, negative, FCQ, RCQ)
  scope         every term of the answer maps to a declared,
                labelled term                               (SCQ)
  metaproperty  OntoClean tags of a class match              (MpCQ)
  inconsistent  data.ttl added to the TBox must make it
                inconsistent or a class unsatisfiable        (error provocation)
"""
from __future__ import annotations

import csv
from dataclasses import dataclass, field
from pathlib import Path

import yaml
from rdflib import RDF, RDFS, Graph, URIRef
from rdflib.namespace import OWL, SKOS

from . import ontoclean
from .config import Config
from .graph import consistent_with
from .sparql import compact, expand, iris, prepare, shape

KINDS = {"select", "ask", "scope", "metaproperty", "inconsistent"}
DECLARED = {OWL.Class, RDFS.Class, OWL.ObjectProperty, OWL.DatatypeProperty, OWL.AnnotationProperty,
            OWL.NamedIndividual, SKOS.Concept, SKOS.ConceptScheme, RDF.Property}


@dataclass
class Spec:
    dir: Path
    id: str
    kind: str
    cq: str | None
    question: str
    reasoning: str
    status: str
    blocked: str
    requires: list[str]
    expect: dict
    budget: dict
    data: list[Path]

    @property
    def query_file(self) -> Path:
        return self.dir / "query.rq"


@dataclass
class Result:
    id: str
    kind: str
    cq: str | None
    status: str  # pass | fail | blocked | error
    detail: str = ""
    shape: dict | None = None
    over_budget: list[str] = field(default_factory=list)
    iris: list[str] = field(default_factory=list)


def load_specs(cfg: Config) -> list[Spec]:
    specs = []
    for base in (cfg.cq_dir, cfg.provoke_dir):
        if not base.is_dir():
            continue
        for d in sorted(p for p in base.iterdir() if (p / "test.yaml").is_file()):
            raw = yaml.safe_load((d / "test.yaml").read_text(encoding="utf-8")) or {}
            kind = raw.get("kind", "select")
            if kind not in KINDS:
                raise SystemExit(f"{d}/test.yaml: unknown kind {kind!r} (one of {sorted(KINDS)})")
            specs.append(Spec(
                dir=d, id=raw.get("id", d.name), kind=kind, cq=raw.get("cq"),
                question=raw.get("question", ""), reasoning=raw.get("reasoning", "asserted"),
                status=raw.get("status", "active"), blocked=raw.get("blocked", ""),
                requires=raw.get("requires", []), expect=raw.get("expect", {}) or {},
                budget={**cfg.budget, **(raw.get("budget") or {})},
                data=[d / f for f in raw.get("data", [])],
            ))
    return specs


def _norm(s: str, mode: str | None) -> str:
    s = " ".join(s.split())
    return s.casefold() if mode == "casefold" else s


def _expected_rows(spec: Spec) -> tuple[list[str], list[tuple]]:
    rows = spec.expect.get("rows", "expected.tsv")
    if isinstance(rows, str):
        with open(spec.dir / rows, encoding="utf-8", newline="") as fh:
            table = [r for r in csv.reader(fh, delimiter="\t") if r and not r[0].startswith("#")]
        return table[0], [tuple(r) for r in table[1:]]
    head = list(rows[0].keys()) if rows else []
    return head, [tuple(str(r[h]) for h in head) for r in rows]


def _blocked(spec: Spec, cfg: Config) -> str | None:
    if spec.status == "blocked":
        return spec.blocked or "marked blocked"
    for req in spec.requires:
        if req == "alignment" and not cfg.alignments:
            return "needs a foundational-ontology alignment module ([ontology] alignments in xd.toml)"
    return None


class Runner:
    def __init__(self, cfg: Config, asserted: Graph, inferred: Graph | None, inferred_msg: str, ns: dict,
                 reason: bool = True):
        self.cfg, self.asserted, self.inferred, self.inferred_msg, self.ns = cfg, asserted, inferred, inferred_msg, ns
        self.reason = reason
        self._tags = None

    def graph_for(self, spec: Spec) -> Graph | None:
        return self.inferred if spec.reasoning == "inferred" else self.asserted

    def run(self, spec: Spec, graph: Graph | None = None) -> Result:
        r = Result(spec.id, spec.kind, spec.cq, "pass")
        why = _blocked(spec, self.cfg)
        if not why and spec.kind == "inconsistent" and not self.reason:
            why = "reasoning skipped (--no-reason)"
        if why:
            r.status, r.detail = "blocked", why
            return r
        try:
            getattr(self, f"_{spec.kind}")(spec, r, graph)
        except Exception as e:  # a broken test is reported, never fatal to the suite
            r.status, r.detail = "error", f"{type(e).__name__}: {e}"
        return r

    def _query(self, spec: Spec, r: Result, graph: Graph | None):
        g = graph if graph is not None else self.graph_for(spec)
        if g is None:
            raise RuntimeError(f"no inferred graph (reasoning failed): {self.inferred_msg[:300]}")
        q = prepare(spec.query_file.read_text(encoding="utf-8"), self.ns)
        r.shape = shape(q)
        r.over_budget = [k for k, v in r.shape.items() if v > spec.budget.get(k, 10**9)]
        r.iris = sorted(iris(q))
        return g.query(q)

    def _select(self, spec: Spec, r: Result, graph):
        res = self._query(spec, r, graph)
        head, want = _expected_rows(spec)
        mode = spec.expect.get("normalize")
        missing_vars = [h for h in head if h not in [str(v) for v in res.vars]]
        if missing_vars:
            r.status, r.detail = "fail", f"query does not project {missing_vars}"
            return
        match = spec.expect.get("match", "exact")
        if match == "substring":  # historian's words: each cell must occur inside the result cell
            mode = "casefold"
        got = {tuple(_norm(compact(row[h], self.ns), mode) for h in head) for row in res}
        want = {tuple(_norm(c, mode) for c in row) for row in want}
        if match == "substring":
            missing = {w for w in want if not any(all(a in b for a, b in zip(w, g)) for g in got)}
            extra = set()
        else:
            missing, extra = want - got, got - want
        exact = match == "exact"
        if missing or (exact and extra):
            r.status = "fail"
            r.detail = "; ".join(filter(None, [
                f"missing {len(missing)}: {sorted(missing)[:5]}" if missing else "",
                f"unexpected {len(extra)}: {sorted(extra)[:5]}" if exact and extra else "",
            ]))
        else:
            r.detail = f"{len(got)} rows"

    def _ask(self, spec: Spec, r: Result, graph):
        got = bool(self._query(spec, r, graph).askAnswer)
        want = bool(spec.expect.get("ask", True))
        if got != want:
            r.status, r.detail = "fail", f"ASK returned {got}, expected {want}"

    def _scope(self, spec: Spec, r: Result, graph):
        g = graph if graph is not None else self.asserted
        terms: dict = spec.expect.get("terms", {})
        gaps, undeclared, unlabelled = [], [], []
        for word, term in terms.items():
            if not term:
                gaps.append(word)
                continue
            iri = URIRef(expand(term, self.ns))
            r.iris.append(str(iri))
            if not any((iri, RDF.type, t) in g for t in DECLARED):
                undeclared.append(f"{word}→{term}")
            elif not (set(g.objects(iri, RDFS.label)) | set(g.objects(iri, SKOS.prefLabel))):
                unlabelled.append(f"{word}→{term}")
        covered = len(terms) - len(gaps) - len(undeclared)
        r.shape = {"terms": len(terms), "covered": covered}
        problems = [f"no term for {gaps}" if gaps else "", f"not declared {undeclared}" if undeclared else "",
                    f"no label {unlabelled}" if unlabelled else ""]
        if any(problems):
            r.status = "fail"
        r.detail = f"{covered}/{len(terms)} covered" + "".join(f"; {p}" for p in problems if p)

    def _metaproperty(self, spec: Spec, r: Result, graph):
        if self._tags is None:
            self._tags = ontoclean.load_tags(self.cfg, self.ns)
        cls = expand(spec.expect["class"], self.ns)
        r.iris.append(cls)
        if (URIRef(cls), RDF.type, OWL.Class) not in self.asserted:
            r.status, r.detail = "fail", f"{spec.expect['class']} is not a declared class"
            return
        tags = self._tags.get(cls, {})
        wrong = {k: (v, tags.get(k)) for k, v in spec.expect.items() if k != "class" and tags.get(k) != v}
        if wrong:
            r.status = "fail"
            r.detail = "; ".join(f"{k}: expected {w}, tagged {t or 'untagged'}" for k, (w, t) in wrong.items())

    def _inconsistent(self, spec: Spec, r: Result, graph):
        ok, msg = consistent_with(self.cfg, spec.data, self.cfg.state_dir / "provoke" / spec.id)
        if ok == bool(spec.expect.get("inconsistent", True)):
            r.status = "fail"
            r.detail = "the reasoner accepted data that should be rejected" if ok else f"rejected unexpectedly: {msg[-300:]}"
        else:
            r.detail = "rejected as expected" if not ok else "accepted as expected"
