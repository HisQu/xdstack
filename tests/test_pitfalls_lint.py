"""Pitfall scan over the toy ontology, and the mechanical CQ lint."""
import json

import pytest

from xdkit import config, graph, lint, pitfalls
from xdkit.sparql import prefixes

from conftest import append


def scan(project):
    cfg = config.load(project)
    found = pitfalls.scan(cfg, graph.tbox(cfg), graph.parse(cfg.fixtures), prefixes(cfg.prefixes))
    return {(code, term) for code, term, _ in found}


def test_toy_pitfalls(toy):
    found = scan(toy)
    assert ("P02-missing-label", "zoo:Habitat") in found
    assert ("P04-no-domain", "zoo:caresFor") in found and ("P04-no-range", "zoo:caresFor") in found
    assert ("P05-duplicate-label", "zoo:Enclosure, zoo:Pen") in found
    assert not any(t == "zoo:livesIn" and c.startswith("P04") for c, t in found)  # it has domain and range
    assert not any(c in ("P01-undeclared", "P06-cycle", "P07-deprecated-in-use") for c, _ in found)
    assert not any(c == "P02-missing-label" and t != "zoo:Habitat" for c, t in found)


def test_p01_term_used_in_fixtures_but_never_declared(toy):
    append(toy, "fixtures/animals.ttl", "zd:leo zoo:feeds zd:pen1 .\nzd:nemo a zoo:Fish .")
    found = scan(toy)
    assert ("P01-undeclared", "zoo:feeds") in found and ("P01-undeclared", "zoo:Fish") in found


def test_label_in_another_language_does_not_satisfy_the_configured_one(toy):
    append(toy, "ontology/zoo.ttl", 'zoo:Zebra a owl:Class ; rdfs:label "Zebra"@de .')
    assert ("P02-missing-label", "zoo:Zebra") in scan(toy)


def test_p04_is_satisfied_by_an_inherited_domain(toy):
    append(toy, "ontology/zoo.ttl", "zoo:feeds a owl:ObjectProperty ; rdfs:label \"feeds\"@en ; rdfs:subPropertyOf zoo:livesIn .")
    assert not any(t == "zoo:feeds" and c.startswith("P04") for c, t in scan(toy))


def test_fail_on_pitfalls_turns_a_pitfall_into_a_failure(green, xd):
    assert xd(green, "verify", "--no-reason").code == 0
    with (green / "xd.toml").open("a") as fh:
        fh.write('\n[quality]\nfail_on_pitfalls = ["P05-duplicate-label"]\n')
    assert xd(green, "verify", "--no-reason").code == 1


# ---- lint -----------------------------------------------------------------------------------

def rec(id, q, type="VCQ", answer="Leo", **kw):
    return {"id": id, "question": q, "type": type, "answer": answer, "tags": [], **kw}


@pytest.mark.parametrize("code,record", [
    ("L01", rec("a", "Which animals live here?", type=None)),
    ("L02", rec("a", "Which animals live here and which keeper feeds them?")),
    ("L02", rec("a", "Who is the keeper? Who is the vet?")),
    ("L04", rec("a", "Is the lion a mammal?")),
    ("L04", rec("a", "Gibt es einen Löwen?", type="SCQ")),
    ("L05", rec("a", "Which animals live here?", answer=None)),
    ("L06", rec("a", "Which animals live here?", answer="Leo, Tweety u. v. a.")),
    ("L06", rec("a", "Which animals live here?", answer="Leo, Tweety etc.")),
    ("L07", rec("a", "Which class has animals?")),
])
def test_lint_flags(code, record):
    issues = lint.lint([record])
    assert any(i.startswith(code) for i in issues["a"])


def test_lint_l03_duplicates_by_normalised_text_and_by_source_tag():
    issues = lint.lint([rec("a", "Which animals live here?"), rec("b", "which  animals live here ?"),
                        rec("c", "Which keeper?", tags=["Duplikat"])])
    assert any(i.startswith("L03 duplicate of a") for i in issues["b"])
    assert any(i.startswith("L03") for i in issues["c"])
    assert "a" not in issues or not any(i.startswith("L03") for i in issues["a"])


def test_lint_clean_record_and_yes_no_is_fine_for_other_types():
    assert lint.lint([rec("a", "Which animals live here?"), rec("b", "Is a lion a mammal?", type="RCQ")]) == {}


def test_lint_command(toy, xd):
    assert json.loads(xd(toy, "lint", "--json").out) == {}  # the toy snapshot is clean
    snap = toy / "tests/xd/cqs.json"
    recs = json.loads(snap.read_text())
    recs[0]["answer"] = None
    snap.write_text(json.dumps(recs))
    assert list(json.loads(xd(toy, "lint", "--json").out)) == ["CQ-Z1"]
    out = xd(toy, "lint").out
    assert "L05" in out and "1 of 9 CQs have lint findings" in out
