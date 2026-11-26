"""Query shape and the compact/expand pair that expected.tsv and test.yaml rely on."""
import pytest

from xdkit.sparql import compact, expand, iris, prefixes, prepare, shape
from rdflib import Literal, URIRef

NS = prefixes({"zoo": "https://example.org/zoo#", "zd": "https://example.org/zoo/data#"})


def shape_of(body: str) -> dict:
    return shape(prepare(f"SELECT * WHERE {{ {body} }}", NS))


def test_triples():
    assert shape_of("?a zoo:livesIn ?p . ?p a zoo:Pen . ?a rdfs:label ?l") == {
        "triples": 3, "unions": 0, "optionals": 0, "path_steps": 0}


def test_union_and_optional():
    s = shape_of("{ ?x a zoo:Lion } UNION { ?x a zoo:Bird } OPTIONAL { ?x rdfs:label ?l }")
    assert (s["triples"], s["unions"], s["optionals"]) == (3, 1, 1)


def test_two_optionals():
    assert shape_of("?x a zoo:Lion OPTIONAL { ?x rdfs:label ?l } OPTIONAL { ?x zoo:livesIn ?p }")["optionals"] == 2


@pytest.mark.parametrize("path,steps", [
    ("zoo:livesIn", 0),                                   # a plain predicate is a triple, not a path
    ("zoo:livesIn/rdfs:subClassOf/rdfs:subClassOf", 3),   # sequence: every step counts
    ("rdfs:subClassOf*", 1),
    ("zoo:livesIn|zoo:caresFor", 1),                      # alternatives are one step
    ("^zoo:livesIn", 1),
])
def test_path_steps(path, steps):
    s = shape_of(f"?a {path} ?b")
    assert s["path_steps"] == steps and s["triples"] == 1


def test_iris_lists_terms_the_query_mentions():
    q = prepare("SELECT * WHERE { ?a zoo:livesIn zd:pen1 }", NS)
    assert {"https://example.org/zoo#livesIn", "https://example.org/zoo/data#pen1"} <= iris(q)


@pytest.mark.parametrize("iri,short", [
    ("https://example.org/zoo#Lion", "zoo:Lion"),
    ("https://example.org/zoo/data#leo", "zd:leo"),               # longest matching namespace wins
    ("http://www.w3.org/2000/01/rdf-schema#label", "rdfs:label"),
    ("https://elsewhere.org/x", "<https://elsewhere.org/x>"),     # unknown namespace: angle brackets
    ("https://example.org/zoo#a/b", "<https://example.org/zoo#a/b>"),
])
def test_compact_expand_round_trip(iri, short):
    assert compact(URIRef(iri), NS) == short
    assert expand(short, NS) == iri


def test_compact_leaves_literals_alone_and_expand_leaves_unknowns():
    assert compact(Literal("Leo the Lion", lang="en"), NS) == "Leo the Lion"
    assert compact(None, NS) == ""
    assert expand("nope:Thing", NS) == "nope:Thing"
    assert expand("http://x.org/a", NS) == "http://x.org/a"
