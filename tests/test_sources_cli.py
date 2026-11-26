"""Requirement sources (`xd pull`), scaffolding (`xd new`), the design log and `xd query`."""
import json
import shutil

import pytest
import yaml

from conftest import statuses, verify

CATALOG_A = """# Catalog A
**CQ-X1.** Which animals live in a pen? *(source: Anna, 2024)*
**CQ-X2.** Who keeps the lions?
not a CQ line
"""
CATALOG_B = "**CQ-Y1.** Which pens are empty?\n"


def sources(project, **specs):
    with (project / "xd.toml").open("a") as fh:
        for name, spec in specs.items():
            fh.write(f"\n[sources.{name}]\n" + "".join(f"{k} = {json.dumps(v)}\n" for k, v in spec.items()))


def snapshot(project):
    return json.loads((project / "tests/xd/cqs.json").read_text())


@pytest.fixture
def pulled(toy, xd):
    (toy / "a.md").write_text(CATALOG_A, encoding="utf-8")
    (toy / "b.md").write_text(CATALOG_B, encoding="utf-8")
    sources(toy, a={"kind": "markdown", "path": "a.md", "type": "VCQ", "prefix": "A-"},
            b={"kind": "markdown", "path": "b.md", "type": "SCQ"})
    return toy


def test_markdown_adapter_parses_cq_lines(pulled, xd):
    assert "12 CQs" in xd(pulled, "pull").out  # 9 from the toy snapshot + 3 parsed
    recs = {r["id"]: r for r in snapshot(pulled)}
    assert {"A-CQ-X1", "A-CQ-X2", "CQ-Y1"} <= set(recs)
    x1 = recs["A-CQ-X1"]
    assert x1["question"] == "Which animals live in a pen?"   # the *(source ...)* aside is dropped
    assert x1["type"] == "VCQ" and x1["source"] == "a" and x1["catalogue"] == "CQ-X1" and x1["answer"] is None
    assert recs["CQ-Y1"]["type"] == "SCQ"


def test_pull_replaces_the_toy_snapshot_but_keeps_other_sources_and_sorts(pulled, xd):
    xd(pulled, "pull")
    ids = [r["id"] for r in snapshot(pulled)]
    assert ids == sorted(ids) and "CQ-Z1" in ids          # records of the toy source stay


def test_pull_replaces_only_the_pulled_sources_records(pulled, xd):
    xd(pulled, "pull")
    (pulled / "a.md").write_text("**CQ-X2.** Who feeds the lions?\n**CQ-X3.** New one?\n")
    (pulled / "b.md").write_text("**CQ-Y9.** Should not appear yet?\n")
    assert xd(pulled, "pull", "--source", "a").code == 0
    recs = {r["id"]: r for r in snapshot(pulled)}
    assert "A-CQ-X1" not in recs and recs["A-CQ-X2"]["question"] == "Who feeds the lions?" and "A-CQ-X3" in recs
    assert "CQ-Y1" in recs and "CQ-Y9" not in recs         # b untouched
    ids = [r["id"] for r in snapshot(pulled)]
    assert ids == sorted(ids)


def test_pull_is_idempotent(pulled, xd):
    xd(pulled, "pull")
    first = (pulled / "tests/xd/cqs.json").read_text()
    xd(pulled, "pull")
    assert (pulled / "tests/xd/cqs.json").read_text() == first


def test_same_id_from_two_sources_is_disambiguated(toy, xd):
    (toy / "a.md").write_text("**CQ-X1.** From a?\n")
    (toy / "b.md").write_text("**CQ-X1.** From b?\n")
    sources(toy, a={"kind": "markdown", "path": "a.md"}, b={"kind": "markdown", "path": "b.md"})
    xd(toy, "pull")
    recs = [r for r in snapshot(toy) if r["catalogue"] == "CQ-X1"]
    assert len(recs) == 2 and len({r["id"] for r in recs}) == 2


def test_unknown_source_kind_is_a_clear_error(toy, xd):
    sources(toy, odd={"kind": "carrier-pigeon"})
    r = xd(toy, "pull")
    assert r.code != 0 and "carrier-pigeon" in r.err


# ---- xd new ---------------------------------------------------------------------------------

@pytest.mark.parametrize("cq,kind,files", [
    ("CQ-Z1", "select", {"test.yaml", "query.rq", "expected.tsv"}),    # VCQ
    ("CQ-Z7", "scope", {"test.yaml"}),                                  # SCQ
    ("CQ-Z8", "metaproperty", {"test.yaml"}),                           # MpCQ
    ("CQ-Z5", "ask", {"test.yaml", "query.rq"}),                        # RCQ
])
def test_new_scaffolds_the_kind_for_the_cq_type(toy, xd, cq, kind, files):
    shutil.rmtree(toy / "tests/xd/cq")
    r = xd(toy, "new", cq)
    d = toy / "tests/xd/cq" / cq
    assert r.code == 0 and r.out.strip() == f"tests/xd/cq/{cq}"
    assert {p.name for p in d.iterdir()} == files
    spec = yaml.safe_load((d / "test.yaml").read_text())
    assert spec["kind"] == kind and spec["cq"] == cq and spec["question"]


def test_new_fcq_is_ask_and_untyped_is_select(toy, xd):
    snap = toy / "tests/xd/cqs.json"
    recs = json.loads(snap.read_text())
    recs[0]["type"], recs[1]["type"] = "FCQ", None
    snap.write_text(json.dumps(recs))
    xd(toy, "new", "CQ-Z1", "--id", "fcq-1")
    xd(toy, "new", "CQ-Z2", "--id", "untyped-2")
    assert yaml.safe_load((toy / "tests/xd/cq/fcq-1/test.yaml").read_text())["kind"] == "ask"
    assert yaml.safe_load((toy / "tests/xd/cq/untyped-2/test.yaml").read_text())["kind"] == "select"


def test_new_scaffold_is_loadable_and_does_not_overwrite(toy, xd):
    assert xd(toy, "new", "CQ-Z9").code == 0
    assert xd(toy, "new", "CQ-Z9").code != 0
    assert xd(toy, "new", "CQ-NOPE").code != 0
    assert "CQ-Z9" in statuses(verify(xd, toy)[1])  # an empty select test is reported, not a crash


def test_new_kind_inconsistent_scaffolds_a_provocation_test(toy, xd):
    r = xd(toy, "new", "CQ-Z9", "--kind", "inconsistent")
    assert r.code == 0
    assert yaml.safe_load((toy / "tests/xd/provoke/CQ-Z9/test.yaml").read_text())["kind"] == "inconsistent"


# ---- xd log ---------------------------------------------------------------------------------

def test_log_appends_rows_and_writes_the_header_once(toy, xd):
    log = toy / "tests/xd/design-log.tsv"
    assert xd(toy, "log", "added  Pen", "--why", "CQ-Z1\nneeds it", "--evidence", "CQ-Z1 passes").out.strip() == "tests/xd/design-log.tsv"
    xd(toy, "log", "second", "--why", "because")
    lines = log.read_text().splitlines()
    assert lines[0] == "date\twhat\twhy\tevidence" and len(lines) == 3
    date, what, why, ev = lines[1].split("\t")
    assert len(date) == 10 and (what, why, ev) == ("added Pen", "CQ-Z1 needs it", "CQ-Z1 passes")
    assert lines[2].split("\t")[1:] == ["second", "because", ""]


def test_log_works_before_the_tests_directory_exists(tmp_path, xd):
    (tmp_path / "ontology").mkdir()
    (tmp_path / "ontology/o.ttl").write_text("<urn:o> a <http://www.w3.org/2002/07/owl#Ontology> .\n")
    (tmp_path / "xd.toml").write_text('[ontology]\nmodules = ["ontology/o.ttl"]\nnamespaces = ["urn:"]\n')
    r = xd(tmp_path, "log", "first decision", "--why", "start")
    assert r.code == 0 and (tmp_path / "tests/xd/design-log.tsv").is_file()


# ---- xd query -------------------------------------------------------------------------------

def test_query_prints_tsv_and_the_shape(toy, xd, capsys):
    q = toy / "q.rq"
    q.write_text("SELECT ?a ?p WHERE { ?a <https://example.org/zoo#livesIn> ?p } ORDER BY ?a")
    r = xd(toy, "query", str(q))
    assert r.out.splitlines() == ["a\tp", "zd:leo\tzd:pen1", "zd:tweety\tzd:pen2"]
    assert "triples" in r.err


def test_no_xd_toml_is_a_clear_error(tmp_path, xd):
    r = xd(tmp_path, "verify")
    assert r.code != 0 and "xd.toml" in r.err
