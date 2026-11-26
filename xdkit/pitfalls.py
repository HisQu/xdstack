"""Mechanical pitfall scan over the project's own terms (OOPS!-style, no LLM).

Each check returns (code, term, message). Only terms in the configured
namespaces are judged; imported vocabularies are someone else's problem.
"""
from __future__ import annotations

from collections import defaultdict

from rdflib import RDF, RDFS, Graph, Literal, URIRef
from rdflib.namespace import OWL, SKOS

from .config import Config
from .sparql import compact

DECLARING = {OWL.Class, RDFS.Class, OWL.ObjectProperty, OWL.DatatypeProperty, OWL.AnnotationProperty,
             OWL.NamedIndividual, RDF.Property, SKOS.Concept, SKOS.ConceptScheme, OWL.Ontology,
             OWL.TransitiveProperty, OWL.SymmetricProperty, OWL.FunctionalProperty}
TERM_POSITIONS = {RDF.type, RDFS.subClassOf, RDFS.domain, RDFS.range, OWL.equivalentClass,
                  OWL.disjointWith, OWL.inverseOf, RDFS.subPropertyOf, OWL.someValuesFrom, OWL.allValuesFrom,
                  OWL.onProperty, OWL.onClass}


def declared(g: Graph) -> set[URIRef]:
    return {s for t in DECLARING for s in g.subjects(RDF.type, t) if isinstance(s, URIRef)}


def scan(cfg: Config, tbox: Graph, data: Graph, ns: dict) -> list[tuple[str, str, str]]:
    out: list[tuple[str, str, str]] = []
    decl = declared(tbox)
    c = lambda t: compact(t, ns)
    own_decl = sorted(t for t in decl if cfg.own(str(t)))
    deprecated = {s for s in tbox.subjects(OWL.deprecated, Literal(True)) if isinstance(s, URIRef)}

    # P01 used in an ontology module or a fixture, never declared
    used: dict[URIRef, set[str]] = defaultdict(set)
    for where, g in (("ontology", tbox), ("fixtures", data)):
        for s, p, o in g:
            if isinstance(p, URIRef) and cfg.own(str(p)):
                used[p].add(where)
            if p in TERM_POSITIONS and isinstance(o, URIRef) and cfg.own(str(o)):
                used[o].add(where)
    for t in sorted(set(used) - decl):
        out.append(("P01-undeclared", c(t), f"used in {'/'.join(sorted(used[t]))} but never declared"))

    for t in own_decl:
        if (t, RDF.type, OWL.Ontology) in tbox or t in deprecated:
            continue
        labels = [l for l in tbox.objects(t, RDFS.label)] + [l for l in tbox.objects(t, SKOS.prefLabel)]
        langs = {getattr(l, "language", None) for l in labels}
        for lang in cfg.label_languages:
            if lang not in langs:
                out.append(("P02-missing-label", c(t), f"no label in @{lang}"))
        if not any(True for p in cfg.definition_properties for _ in tbox.objects(t, URIRef(p))):
            out.append(("P03-missing-definition", c(t), "no definition"))
        if (t, RDF.type, OWL.ObjectProperty) in tbox:
            supers = set(tbox.transitive_objects(t, RDFS.subPropertyOf))
            if not any((s, RDFS.domain, None) in tbox for s in supers):
                out.append(("P04-no-domain", c(t), "object property without a domain (own or inherited)"))
            if not any((s, RDFS.range, None) in tbox for s in supers):
                out.append(("P04-no-range", c(t), "object property without a range (own or inherited)"))

    # P05 one label text on two different terms
    by_label: dict[tuple, set] = defaultdict(set)
    for t in own_decl:
        for l in tbox.objects(t, RDFS.label):
            by_label[(str(l).strip().casefold(), getattr(l, "language", None))].add(t)
    for (text, lang), terms in sorted(by_label.items(), key=lambda kv: kv[0][0]):
        if len(terms) > 1:
            out.append(("P05-duplicate-label", ", ".join(sorted(c(t) for t in terms)), f"share the label '{text}'@{lang}"))

    # P06 subclass cycle
    for t in own_decl:
        if any(t in set(tbox.transitive_objects(s, RDFS.subClassOf)) for s in tbox.objects(t, RDFS.subClassOf) if s != t):
            out.append(("P06-cycle", c(t), "subclass cycle"))

    # P07 deprecated term still used by fixtures
    for t in sorted(deprecated & set(used)):
        if "fixtures" in used[t]:
            out.append(("P07-deprecated-in-use", c(t), "deprecated but still used in fixtures"))
    return out
