"""SPARQL helpers: prepare with project prefixes, measure query shape, collect IRIs."""
from __future__ import annotations

from rdflib import URIRef
from rdflib.paths import AlternativePath, InvPath, MulPath, NegatedPath, Path, SequencePath
from rdflib.plugins.sparql import prepareQuery
from rdflib.plugins.sparql.parserutils import CompValue

STANDARD = {
    "rdf": "http://www.w3.org/1999/02/22-rdf-syntax-ns#",
    "rdfs": "http://www.w3.org/2000/01/rdf-schema#",
    "owl": "http://www.w3.org/2002/07/owl#",
    "xsd": "http://www.w3.org/2001/XMLSchema#",
    "skos": "http://www.w3.org/2004/02/skos/core#",
    "dcterms": "http://purl.org/dc/terms/",
    "xd": "https://w3id.org/xdstack#",
}


def prefixes(project: dict[str, str]) -> dict[str, str]:
    return {**STANDARD, **project}


def prepare(text: str, ns: dict[str, str]):
    return prepareQuery(text, initNs=ns)


def _path_steps(p) -> int:
    if isinstance(p, SequencePath):
        return sum(_path_steps(a) for a in p.args)
    if isinstance(p, AlternativePath):
        return max(_path_steps(a) for a in p.args)
    if isinstance(p, (InvPath, NegatedPath)):
        return _path_steps(p.arg) if isinstance(p, InvPath) else 1
    if isinstance(p, MulPath):
        return _path_steps(p.path)
    return 1


def _walk(node, visit):
    visit(node)
    if isinstance(node, CompValue):
        for v in node.values():
            _walk(v, visit)
    elif isinstance(node, (list, tuple, set)):
        for v in node:
            _walk(v, visit)


def shape(query) -> dict[str, int]:
    """Count what makes a query hard to write: triple patterns, unions,
    optionals and property-path steps. A CQ that needs a big query points at
    a model that doesn't fit the question, even when the test passes."""
    m = {"triples": 0, "unions": 0, "optionals": 0, "path_steps": 0}

    def visit(n):
        if isinstance(n, CompValue):
            if n.name == "BGP":
                m["triples"] += len(n.triples)
                for _, p, _ in n.triples:
                    if isinstance(p, Path):
                        m["path_steps"] += _path_steps(p)
            elif n.name == "Union":
                m["unions"] += 1
            elif n.name == "LeftJoin":
                m["optionals"] += 1

    _walk(query.algebra, visit)
    return m


def iris(query) -> set[str]:
    found: set[str] = set()

    def visit(n):
        if isinstance(n, URIRef):
            found.add(str(n))
        elif isinstance(n, Path):
            for a in getattr(n, "args", []) or [getattr(n, "arg", None) or getattr(n, "path", None)]:
                if a is not None:
                    visit(a)

    _walk(query.algebra, visit)
    return found


def compact(value, ns: dict[str, str]) -> str:
    """Render a result value the way expected.tsv writes it."""
    if value is None:
        return ""
    if isinstance(value, URIRef):
        s = str(value)
        for p, base in sorted(ns.items(), key=lambda kv: -len(kv[1])):
            if s.startswith(base) and s[len(base):] and "/" not in s[len(base):]:
                return f"{p}:{s[len(base):]}"
        return f"<{s}>"
    return str(value)


def expand(term: str, ns: dict[str, str]) -> str:
    if term.startswith("<") and term.endswith(">"):
        return term[1:-1]
    if ":" in term and not term.startswith("http"):
        p, local = term.split(":", 1)
        if p in ns:
            return ns[p] + local
    return term
