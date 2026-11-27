"""Mutation testing: weaken the ontology one axiom at a time and see whether
any test notices. A surviving mutant is an axiom no requirement depends on:
either a test is missing or the axiom has no reason to exist.

Fast mode drops a triple from the in-memory asserted graph and reruns the tests
that query it. `--reason` also re-reasons each mutant with ROBOT, which is slow,
so it takes `--limit`.
"""
from __future__ import annotations

import random
import tempfile
from dataclasses import dataclass
from pathlib import Path

from rdflib import RDF, RDFS, Graph, URIRef
from rdflib.namespace import OWL

from .config import Config
from .cqtest import Runner, Spec
from .graph import parse, robot
from .sparql import compact

OPERATORS = {
    RDFS.subClassOf: "drop-subclass", RDFS.domain: "drop-domain", RDFS.range: "drop-range",
    OWL.disjointWith: "drop-disjoint", OWL.inverseOf: "drop-inverse", RDFS.subPropertyOf: "drop-subproperty",
    OWL.equivalentClass: "drop-equivalence", OWL.propertyChainAxiom: "drop-chain",
}
CHARACTERISTICS = {OWL.TransitiveProperty, OWL.SymmetricProperty, OWL.FunctionalProperty,
                   OWL.InverseFunctionalProperty, OWL.AsymmetricProperty, OWL.IrreflexiveProperty}


@dataclass
class Mutant:
    op: str
    triple: tuple
    label: str
    killed_by: list[str]
    error: str = ""


SYMMETRIC = {OWL.disjointWith, OWL.inverseOf, OWL.equivalentClass}


def _both_ways(t: tuple) -> list[tuple]:
    """A symmetric axiom stated in both directions is one axiom: drop both, or the
    mutant is equivalent to the original and survives for no reason."""
    s, p, o = t
    return [t, (o, p, s)] if p in SYMMETRIC and isinstance(o, URIRef) else [t]


def candidates(cfg: Config, tbox: Graph, ns: dict) -> list[tuple[str, tuple]]:
    out, seen = [], set()
    for s, p, o in tbox:
        if p in SYMMETRIC and isinstance(o, URIRef):
            key = (p, frozenset((s, o)))
            if key in seen:
                continue
            seen.add(key)
        if not (isinstance(s, URIRef) and cfg.own(str(s))):
            continue
        if p in OPERATORS and (p == OWL.propertyChainAxiom or isinstance(o, URIRef)):
            out.append((OPERATORS[p], (s, p, o)))
        elif p == RDF.type and o in CHARACTERISTICS:
            out.append((f"drop-{compact(o, ns).split(':')[-1]}", (s, p, o)))
    return sorted(out, key=lambda m: (m[0], str(m[1][0]), str(m[1][2])))


def _label(op, t, ns):
    s, p, o = t
    obj = compact(o, ns) if isinstance(o, URIRef) else "(list)"
    return f"{op}: {compact(s, ns)} {compact(p, ns)} {obj}"


def _inconsistent(msg: str) -> bool:
    m = (msg or "").lower()
    return "inconsistent" in m or "unsatisfiable" in m


def run(cfg: Config, runner: Runner, specs: list[Spec], tbox: Graph, ns: dict,
        reason: bool = False, limit: int | None = None, seed: int = 0,
        ops: list[str] | None = None) -> tuple[list[Mutant], dict]:
    fast = [s for s in specs if s.kind in {"select", "ask", "scope"} and s.reasoning == "asserted"]
    inferred = [s for s in specs if s.kind in {"select", "ask"} and s.reasoning == "inferred"] if reason else []
    provoke = [s for s in specs if s.kind == "inconsistent"] if reason else []
    base = {s.id: runner.run(s).status for s in fast + inferred + provoke}
    fast, inferred, provoke = ([s for s in group if base[s.id] == "pass"] for group in (fast, inferred, provoke))
    cands = [c for c in candidates(cfg, tbox, ns) if not ops or c[0] in ops]
    if limit:
        random.Random(seed).shuffle(cands)
        cands = cands[:limit]
    ontology_iris = {s for s in tbox.subjects(RDF.type, OWL.Ontology)}
    data = [f for f in cfg.fixtures if f not in cfg.reason_exclude]
    out: list[Mutant] = []
    g = runner.asserted
    for op, t in cands:
        killed = []
        error = ""
        # blank nodes differ between separate parses, so match a chain by subject and predicate
        removed = [r for x in _both_ways(t) for r in g.triples(x if isinstance(x[2], URIRef) else (x[0], x[1], None))]
        for r in removed:
            g.remove(r)
        try:
            killed += [s.id for s in fast if runner.run(s, g).status != "pass"]
            if inferred or provoke:
                mt = Graph()
                for triple in tbox:
                    if triple not in _both_ways(t) and not (triple[1] == OWL.imports and triple[2] in ontology_iris):
                        mt.add(triple)
                with tempfile.TemporaryDirectory() as tmp:
                    src = Path(tmp) / "mutant.ttl"
                    mt.serialize(src, format="turtle")
                    for s in provoke:  # the mutant must still reject what the original rejects
                        ok, msg = robot(cfg, [src, *s.data], Path(tmp) / f"{s.id}.owl", generators="SubClass ClassAssertion")
                        if not ok and not _inconsistent(msg):
                            error = error or (msg.splitlines()[-1] if msg else "ROBOT failed")
                            continue
                        if ok == bool(s.expect.get("inconsistent", True)):
                            killed.append(s.id)
                    if inferred:
                        dst = Path(tmp) / "mutant.owl"
                        ok, msg = robot(cfg, [src, *data], dst)
                        if not ok and not _inconsistent(msg):
                            # a ROBOT failure that is not an inconsistency (e.g. an import that
                            # could not be fetched) says nothing about the mutant: no kill
                            error = error or (msg.splitlines()[-1] if msg else "ROBOT failed")
                        elif not ok:
                            killed.append("(reasoner: mutant inconsistent)")
                        else:
                            ig = Graph().parse(dst, format="xml")
                            for f in cfg.reason_exclude:
                                ig += parse([f])
                            killed += [s.id for s in inferred if runner.run(s, ig).status != "pass"]
        finally:
            for r in removed:
                g.add(r)
        out.append(Mutant(op, t, _label(op, t, ns), [] if error else killed, error))
    stats = {"mutants": len(out), "killed": sum(1 for m in out if m.killed_by),
             "errors": sum(1 for m in out if m.error),
             "tests_used": len(fast) + len(inferred) + len(provoke), "reasoning": reason}
    return out, stats
