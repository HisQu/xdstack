"""`xd verify`: statuses per test kind, exit codes, select matching, scope, blocked, reasoning."""
import json
import shutil

import pytest

from conftest import PFX, add_test, append, statuses, verify

ROBOT = pytest.mark.skipif(shutil.which("robot") is None, reason="ROBOT not on PATH")


def test_toy_reports_every_kind_and_fails_on_the_gap(toy, xd):
    r, rep = verify(xd, toy)
    assert statuses(rep) == {
        "CQ-Z1-select-exact": "pass", "CQ-Z2-select-contains": "pass", "CQ-Z3-select-substring": "pass",
        "CQ-Z4-select-empty": "pass", "CQ-Z5-ask-true": "pass", "CQ-Z6-ask-false": "pass",
        "CQ-Z7-scope-gap": "fail", "CQ-Z8-metaproperty": "pass"}
    assert {t["kind"] for t in rep["tests"]} == {"select", "ask", "scope", "metaproperty"}
    assert r.code == 1
    assert (toy / ".xd/report.json").is_file()


def test_exit_code_is_zero_when_everything_passes(green, xd):
    r, rep = verify(xd, green)
    assert r.code == 0 and rep["counts"] == {"pass": 7}


def test_only_selects_tests_by_id_or_cq(toy, xd):
    r, rep = verify(xd, toy, "--only", "CQ-Z1", "CQ-Z5-ask-true")
    assert set(statuses(rep)) == {"CQ-Z1-select-exact", "CQ-Z5-ask-true"} and r.code == 0


def test_markdown_report_and_md_file(green, xd):
    out = green / "report.md"
    r = xd(green, "verify", "--no-reason", "--md", str(out))
    assert r.code == 0 and "# xd report" in r.out and "7 pass, 0 fail" in r.out
    assert out.read_text(encoding="utf-8") == r.out.removesuffix("\n")


def test_coverage_rolls_up_tests_to_cqs(toy, xd):
    _, rep = verify(xd, toy)
    by_id = {c["id"]: c["status"] for c in rep["coverage"]["cqs"]}
    assert by_id["CQ-Z1"] == "pass" and by_id["CQ-Z7"] == "fail" and by_id["CQ-Z9"] == "unformalized"


def test_test_without_projection_or_with_broken_query_is_an_error_not_a_crash(green, xd):
    add_test(green, "bad-query", {"cq": "CQ-Z1", "kind": "select"}, query="SELECT WHERE {", expected="x\n")
    r, rep = verify(xd, green)
    assert statuses(rep)["bad-query"] == "error" and r.code == 1


# ---- select matching -------------------------------------------------------------------------

ANIMALS = PFX + "SELECT ?animal WHERE { ?animal zoo:livesIn ?pen }\n"


def select(project, name, rows, match="exact", query=ANIMALS, **expect):
    add_test(project, name, {"cq": "CQ-Z1", "kind": "select", "expect": {"rows": "expected.tsv", "match": match, **expect}},
             query=query, expected=rows)
    return name


def test_select_exact_fails_on_missing_and_on_unexpected_rows(green, xd):
    select(green, "missing", "animal\nzd:leo\nzd:tweety\nzd:nemo\n")
    select(green, "unexpected", "animal\nzd:leo\n")
    _, rep = verify(xd, green)
    s = {t["id"]: t for t in rep["tests"]}
    assert s["missing"]["status"] == "fail" and "missing 1" in s["missing"]["detail"] and "zd:nemo" in s["missing"]["detail"]
    assert s["unexpected"]["status"] == "fail" and "unexpected 1" in s["unexpected"]["detail"] and "zd:tweety" in s["unexpected"]["detail"]


def test_select_contains_tolerates_extra_rows_but_not_missing_ones(green, xd):
    select(green, "subset", "animal\nzd:leo\n", match="contains")
    select(green, "absent", "animal\nzd:nemo\n", match="contains")
    assert {k: v for k, v in statuses(verify(xd, green)[1]).items() if k in ("subset", "absent")} == {
        "subset": "pass", "absent": "fail"}


def test_select_substring_is_case_insensitive_and_matches_inside_labels(green, xd):
    q = PFX + "SELECT ?name WHERE { ?a rdfs:label ?name }\n"
    select(green, "inside", "name\nTHE lion\n", match="substring", query=q)
    select(green, "nowhere", "name\ngiraffe\n", match="substring", query=q)
    s = statuses(verify(xd, green)[1])
    assert s["inside"] == "pass" and s["nowhere"] == "fail"


def test_select_normalize_casefold_for_exact(green, xd):
    q = PFX + "SELECT ?name WHERE { zd:tweety rdfs:label ?name }\n"
    select(green, "folded", "name\nTWEETY\n", query=q, normalize="casefold")
    select(green, "strict", "name\nTWEETY\n", query=q)
    s = statuses(verify(xd, green)[1])
    assert s["folded"] == "pass" and s["strict"] == "fail"


def test_select_header_only_means_expected_empty(green, xd):
    nobody = PFX + "SELECT ?animal WHERE { ?animal zoo:livesIn zd:pen3 }\n"
    select(green, "really-empty", "animal\n", query=nobody)
    select(green, "not-empty", "animal\n")  # the query returns two animals
    s = statuses(verify(xd, green)[1])
    assert s["really-empty"] == "pass" and s["not-empty"] == "fail"


def test_select_comments_and_unprojected_header_variable(green, xd):
    select(green, "commented", "# a comment\nanimal\nzd:leo\n# another\nzd:tweety\n")
    select(green, "wrong-var", "creature\nzd:leo\n")
    s = {t["id"]: t for t in verify(xd, green)[1]["tests"]}
    assert s["commented"]["status"] == "pass"
    assert s["wrong-var"]["status"] == "fail" and "does not project" in s["wrong-var"]["detail"]


def test_select_inline_rows_and_over_budget_query_is_reported_not_failed(green, xd):
    big = PFX + "SELECT ?a WHERE { ?a a ?t . ?a zoo:livesIn ?p . ?p a ?q . ?a rdfs:label ?l }\n"
    add_test(green, "inline", {"kind": "select", "budget": {"triples": 2},
                               "expect": {"rows": [{"a": "zd:leo"}, {"a": "zd:tweety"}]}}, query=big)
    r, rep = verify(xd, green)
    assert statuses(rep)["inline"] == "pass" and r.code == 0
    assert rep["over_budget"][0]["id"] == "inline" and "triples" in rep["over_budget"][0]["metrics"]


# ---- scope ----------------------------------------------------------------------------------

def scope(project, name, terms):
    add_test(project, name, {"cq": "CQ-Z7", "kind": "scope", "expect": {"terms": terms}})
    return name


def test_scope_gap_is_named_in_the_detail(toy, xd):
    t = {x["id"]: x for x in verify(xd, toy)[1]["tests"]}["CQ-Z7-scope-gap"]
    assert t["status"] == "fail" and "2/3 covered" in t["detail"] and "feeding" in t["detail"]


def test_scope_undeclared_unlabelled_and_ok(green, xd):
    scope(green, "ok", {"keeper": "zoo:Keeper", "animal": "zoo:Animal"})
    scope(green, "undeclared", {"feeding": "zoo:Feeding"})
    scope(green, "unlabelled", {"habitat": "zoo:Habitat"})
    t = {x["id"]: x for x in verify(xd, green)[1]["tests"]}
    assert t["ok"]["status"] == "pass" and t["ok"]["detail"] == "2/2 covered"
    assert t["undeclared"]["status"] == "fail" and "zoo:Feeding" in t["undeclared"]["detail"]
    assert t["unlabelled"]["status"] == "fail" and "no label" in t["unlabelled"]["detail"]


# ---- blocked --------------------------------------------------------------------------------

def test_blocked_status_and_missing_alignment_are_blocked_never_failed(green, xd):
    add_test(green, "later", {"kind": "ask", "status": "blocked", "blocked": "waiting for the requester"},
             query="this is not even SPARQL")
    add_test(green, "needs-alignment", {"kind": "ask", "requires": ["alignment"], "expect": {"ask": False}},
             query=PFX + "ASK { zoo:Lion rdfs:subClassOf zoo:Bird }")
    r, rep = verify(xd, green)
    t = {x["id"]: x for x in rep["tests"]}
    assert t["later"]["status"] == "blocked" and t["later"]["detail"] == "waiting for the requester"
    assert t["needs-alignment"]["status"] == "blocked" and "alignment" in t["needs-alignment"]["detail"]
    assert r.code == 0 and rep["counts"]["blocked"] == 2


def test_blocked_without_reason_still_says_something(green, xd):
    add_test(green, "bare", {"kind": "ask", "status": "blocked"}, query="x")
    assert {x["id"]: x for x in verify(xd, green)[1]["tests"]}["bare"]["detail"]


# ---- reasoning without ROBOT ----------------------------------------------------------------

def test_inferred_test_without_reasoning_is_an_error(green, xd):
    add_test(green, "needs-reasoner", {"kind": "ask", "reasoning": "inferred", "expect": {"ask": True}},
             query=PFX + "ASK { zd:leo a zoo:Animal }")
    r, rep = verify(xd, green)
    assert statuses(rep)["needs-reasoner"] == "error" and r.code == 1


# ---- ROBOT (slow) ---------------------------------------------------------------------------

@ROBOT
def test_verify_with_reasoning_runs_inferred_and_provocation_tests(green, xd):
    add_test(green, "inferred", {"kind": "ask", "reasoning": "inferred", "expect": {"ask": True}},
             query=PFX + "ASK { zd:leo a zoo:Animal }")
    add_test(green, "both-kinds", {"kind": "inconsistent", "data": ["data.ttl"], "expect": {"inconsistent": True}}, folder="provoke")
    (green / "tests/xd/provoke/both-kinds/data.ttl").write_text(
        "@prefix zoo: <https://example.org/zoo#> .\n<urn:x> a zoo:Lion, zoo:Bird .\n")
    r = xd(green, "verify", "--json")
    rep = json.loads(r.out)
    assert rep["reasoning"]["ok"] and statuses(rep)["inferred"] == "pass" and statuses(rep)["both-kinds"] == "pass"
    assert r.code == 0


@ROBOT
def test_inconsistent_ontology_fails_verify_with_the_reasoner_message(green, xd):
    append(green, "fixtures/animals.ttl", "zd:chimera a zoo:Lion, zoo:Bird .")
    r = xd(green, "verify", "--json")
    rep = json.loads(r.out)
    assert r.code == 1 and rep["reasoning"]["ok"] is False and rep["reasoning"]["message"]
