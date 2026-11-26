"""OntoClean: `check` over the hierarchy and `merge` (xd tags) of two taggers."""
import json

from xdkit import config, graph, ontoclean
from xdkit.sparql import prefixes

from conftest import append, verify, write_tags

HEAD = "class\trigidity\tidentity\tunity\tdependence\tstereotype\tevidence\n"


def check(project):
    cfg = config.load(project)
    return ontoclean.check(cfg, graph.tbox(cfg), prefixes(cfg.prefixes))


def test_clean_hierarchy_reports_nothing(toy):
    violations, stats = check(toy)
    assert violations == []
    assert stats["classes"] == 8 and stats["tagged"] == 7 and stats["untagged"] == ["zoo:Habitat"]


def test_anti_rigid_superclass_over_rigid_subclass(toy):
    write_tags(toy, "zoo:Mammal xd:rigidity xd:AntiRigid .\nzoo:Lion xd:rigidity xd:Rigid .\n")
    violations, _ = check(toy)
    assert [(v.sub, v.sup) for v in violations] == [("zoo:Lion", "zoo:Mammal")]
    assert "anti-rigid" in violations[0].rule


def test_stereotype_expands_to_tags(toy):
    # a Role is anti-rigid: putting a Kind (rigid) under it is wrong
    append(toy, "ontology/zoo.ttl", "zoo:Zookeeper a owl:Class ; rdfs:label \"zookeeper\"@en ; rdfs:subClassOf zoo:Keeper .")
    write_tags(toy, "zoo:Keeper xd:stereotype gufo:Role .\nzoo:Zookeeper xd:stereotype gufo:Kind .\n")
    assert [(v.sub, v.sup) for v in check(toy)[0]] == [("zoo:Zookeeper", "zoo:Keeper")]


def test_class_under_two_kinds_is_reported(toy):
    append(toy, "ontology/zoo.ttl",
           "zoo:Chimera a owl:Class ; rdfs:label \"chimera\"@en ; rdfs:subClassOf zoo:Mammal, zoo:Enclosure .")
    violations, _ = check(toy)  # Animal and Enclosure both supply identity
    assert len(violations) == 1 and violations[0].sub == "zoo:Chimera"
    assert violations[0].sup == "zoo:Animal, zoo:Enclosure" and "more than one kind" in violations[0].rule


def test_identity_less_subclass_of_a_carrying_class(toy):
    write_tags(toy, "zoo:Animal xd:identity xd:SuppliesIdentity .\nzoo:Mammal xd:identity xd:NoIdentity .\n")
    assert [(v.sub, v.sup) for v in check(toy)[0]] == [("zoo:Mammal", "zoo:Animal")]


def test_violations_make_verify_fail(toy, xd):
    write_tags(toy, "zoo:Mammal xd:rigidity xd:AntiRigid .\nzoo:Lion xd:rigidity xd:Rigid .\n")
    r, rep = verify(xd, toy, "--only", "CQ-Z1")
    assert r.code == 1 and rep["ontoclean"]["violations"][0]["sub"] == "zoo:Lion"


# ---- merge ----------------------------------------------------------------------------------

def tsv(project, name, *rows):
    p = project / name
    p.write_text(HEAD + "\n".join("\t".join(r) for r in rows) + "\n", encoding="utf-8")
    return str(p)


def tags(project, *extra):
    return ontoclean.load_tags(config.load(project))


def merge(xd, project, a, b, *extra):
    return xd(project, "tags", a, b, "--a-name", "A", "--b-name", "B", "--disputes", str(project / "disputes.md"), *extra)


def test_merge_agreement_is_written_disagreement_is_disputed(toy, xd):
    write_tags(toy, "")
    row = lambda c, rig, ev="e": (c, rig, "carries", "", "independent", "", ev)
    a = tsv(toy, "a.tsv", row("zoo:Mammal", "rigid", "same"), row("zoo:Bird", "rigid", "A thinks rigid"))
    b = tsv(toy, "b.tsv", row("zoo:Mammal", "rigid", "same"), row("zoo:Bird", "anti-rigid", "B thinks not"))
    r = merge(xd, toy, a, b)
    assert "1 classes tagged" in r.out and "1 disagreements" in r.out
    assert tags(toy) == {"https://example.org/zoo#Mammal": {"rigidity": "rigid", "identity": "carries", "dependence": "independent"}}
    text = (toy / "disputes.md").read_text()
    assert "### zoo:Bird" in text and "rigidity: A says **rigid**, B says **anti-rigid**" in text


def test_merge_settles_supplies_versus_carries_by_the_hierarchy(toy, xd):
    write_tags(toy, "")
    row = lambda c, i: (c, "rigid", i, "", "independent", "", "")
    a = tsv(toy, "a.tsv", row("zoo:Animal", "supplies"), row("zoo:Lion", "carries"), row("zoo:Keeper", "supplies"))
    b = tsv(toy, "b.tsv", row("zoo:Animal", "supplies"), row("zoo:Lion", "supplies"), row("zoo:Keeper", "carries"))
    r = merge(xd, toy, a, b)
    got = {k.split("#")[1]: v["identity"] for k, v in tags(toy).items()}
    # Lion sits under Animal, which both credit with identity -> carries; Keeper has no such superclass -> supplies
    assert got == {"Animal": "supplies", "Lion": "carries", "Keeper": "supplies"}
    assert "0 disagreements" in r.out


def test_merge_overlay_replaces_a_taggers_rows(toy, xd):
    write_tags(toy, "")
    row = lambda rig: ("zoo:Bird", rig, "carries", "", "independent", "", "")
    a, b = tsv(toy, "a.tsv", row("rigid")), tsv(toy, "b.tsv", row("anti-rigid"))
    b2 = tsv(toy, "b2.tsv", row("rigid"))  # B concedes in the reconciliation round
    assert "1 disagreements" in merge(xd, toy, a, b).out
    r = merge(xd, toy, a, b, "--b2", b2)
    assert "1 classes tagged" in r.out and "0 disagreements" in r.out
    assert tags(toy)["https://example.org/zoo#Bird"]["rigidity"] == "rigid"
    a2 = tsv(toy, "a2.tsv", row("anti-rigid"))
    write_tags(toy, "")
    assert "1 classes tagged" in merge(xd, toy, a, b, "--a2", a2).out
    assert tags(toy)["https://example.org/zoo#Bird"]["rigidity"] == "anti-rigid"


def test_merge_keeps_existing_tags(toy, xd):
    write_tags(toy, "zoo:Animal xd:rigidity xd:Rigid ; xd:identity xd:SuppliesIdentity .\n")
    row = lambda c, rig: (c, rig, "carries", "", "independent", "", "")
    a = tsv(toy, "a.tsv", row("zoo:Animal", "anti-rigid"), row("zoo:Lion", "rigid"))
    b = tsv(toy, "b.tsv", row("zoo:Animal", "anti-rigid"), row("zoo:Lion", "rigid"))
    r = merge(xd, toy, a, b)
    t = tags(toy)
    assert "1 classes tagged" in r.out
    assert t["https://example.org/zoo#Animal"] == {"rigidity": "rigid", "identity": "supplies"}
    assert t["https://example.org/zoo#Lion"]["rigidity"] == "rigid"
