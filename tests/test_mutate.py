"""Mutation testing in fast mode (no reasoner): drop one axiom, rerun the asserted tests."""
import json

from conftest import PFX, add_test


def mutate(xd, project, *args):
    r = xd(project, "mutate", "--json", *args)
    assert r.code == 0
    data = json.loads(r.out)
    return data["stats"], {m["mutant"]: m["killed_by"] for m in data["mutants"]}


def test_only_the_axiom_a_test_depends_on_is_killed(toy, xd):
    stats, muts = mutate(xd, toy)
    killed = {k: v for k, v in muts.items() if v}
    assert killed == {"drop-subclass: zoo:Lion rdfs:subClassOf zoo:Mammal": ["CQ-Z5-ask-true"]}
    assert len(muts) > 5 and stats["killed"] == 1 and stats["mutants"] == len(muts)
    assert stats["tests_used"] == 6 and stats["reasoning"] is False  # the failing gap test and the metaproperty test do not count


def test_survivors_are_listed_in_the_text_output(toy, xd):
    out = xd(toy, "mutate").out
    assert "1/" in out.splitlines()[0] and "SURVIVED drop-domain: zoo:livesIn" in out
    assert "KILLED   drop-subclass: zoo:Lion" in out and "CQ-Z5-ask-true" in out


def test_disjointness_stated_both_ways_is_one_mutant(toy, xd):
    _, muts = mutate(xd, toy, "--op", "drop-disjoint")
    assert list(muts) == [m for m in muts if m.startswith("drop-disjoint")] and len(muts) == 1


def test_that_one_disjointness_mutant_is_killed_by_a_test_on_either_direction(toy, xd):
    add_test(toy, "bird-disjoint", {"kind": "ask", "expect": {"ask": True}},
             query=PFX + "ASK { zoo:Bird owl:disjointWith zoo:Mammal }")
    _, muts = mutate(xd, toy, "--op", "drop-disjoint")
    (killed_by,) = muts.values()
    assert killed_by == ["bird-disjoint"]


def test_limit_and_seed_are_reproducible(toy, xd):
    _, a = mutate(xd, toy, "--limit", "3", "--seed", "7")
    _, b = mutate(xd, toy, "--limit", "3", "--seed", "7")
    assert len(a) == 3 and a == b


def test_mutation_leaves_the_project_untouched(toy, xd):
    before = (toy / "ontology/zoo.ttl").read_bytes()
    mutate(xd, toy)
    assert (toy / "ontology/zoo.ttl").read_bytes() == before
    assert json.loads(xd(toy, "verify", "--no-reason", "--json", "--only", "CQ-Z5").out)["counts"] == {"pass": 1}
