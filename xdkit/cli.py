"""`xd`: the one command every xdstack skill calls."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import yaml
from rdflib import RDF, URIRef
from rdflib.namespace import OWL

from . import config, cqtest, graph, lint, mutate, ontoclean, pitfalls, report, sources
from .sparql import compact, prefixes

FROZEN = "frozen.json"


def _ns(cfg):
    return prefixes(cfg.prefixes)


def _test_files(cfg) -> dict[str, str]:
    out = {}
    for base in (cfg.cq_dir, cfg.provoke_dir):
        if base.is_dir():
            for f in sorted(base.rglob("*")):
                if f.is_file():
                    out[str(f.relative_to(cfg.root))] = hashlib.sha256(f.read_bytes()).hexdigest()
    return out


def _tampered(cfg) -> list[str]:
    lock = cfg.state_dir / FROZEN
    if not lock.exists():
        return []
    then, now = json.loads(lock.read_text())["files"], _test_files(cfg)
    return sorted(k for k in then.keys() | now.keys() if then.get(k) != now.get(k))


def cmd_verify(cfg, args) -> int:
    ns = _ns(cfg)
    specs = cqtest.load_specs(cfg)
    if args.only:
        specs = [s for s in specs if s.id in args.only or s.cq in args.only]
    asserted = graph.asserted(cfg)
    need_inferred = not args.no_reason
    inf = graph.inferred(cfg) if need_inferred else graph.Reasoned(None, True, "skipped (--no-reason)")
    runner = cqtest.Runner(cfg, asserted, inf.graph, inf.message, ns, reason=need_inferred)
    results = [runner.run(s) for s in specs]
    tbox = graph.tbox(cfg)
    hier = inf.graph if inf.graph is not None else tbox
    onto = ontoclean.check(cfg, hier, ns)
    pits = pitfalls.scan(cfg, tbox, graph.parse(cfg.fixtures), ns)
    touched = {i for r in results for i in r.iris}
    own_terms = sorted({s for t in (OWL.Class, OWL.ObjectProperty, OWL.DatatypeProperty)
                        for s in tbox.subjects(RDF.type, t) if isinstance(s, URIRef) and cfg.own(str(s))})
    untested = [compact(t, ns) for t in own_terms if str(t) not in touched]
    cov = report.coverage(sources.load(cfg), results)
    reasoning = {"ok": inf.ok, "skipped": args.no_reason, "message": inf.message}
    rep = report.build(results, reasoning, onto, pits, untested, cov, _tampered(cfg))
    cfg.state_dir.mkdir(exist_ok=True)
    (cfg.state_dir / "report.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1))
    md = report.markdown(rep)
    if args.md:
        Path(args.md).write_text(md, encoding="utf-8")
    print(json.dumps(rep, ensure_ascii=False, indent=1) if args.json else md)
    return 1 if report.failed(rep, cfg.raw.get("quality", {}).get("fail_on_pitfalls", [])) else 0


def cmd_pull(cfg, args) -> int:
    recs = sources.pull(cfg, args.source)
    print(f"{len(recs)} CQs in {cfg.snapshot.relative_to(cfg.root)}; "
          f"{sum(1 for r in recs if r.get('answer'))} with an example answer")
    return 0


def cmd_lint(cfg, args) -> int:
    recs = sources.load(cfg)
    issues = lint.lint(recs)
    if args.json:
        print(json.dumps(issues, ensure_ascii=False, indent=1))
    else:
        by_id = {r["id"]: r for r in recs}
        for cid, found in issues.items():
            print(f"{cid} [{by_id[cid].get('type') or '-'}] {by_id[cid]['question'][:100]}")
            for i in found:
                print(f"    {i}")
        print(f"\n{len(issues)} of {len(recs)} CQs have lint findings")
    return 0


def cmd_new(cfg, args) -> int:
    recs = {r["id"]: r for r in sources.load(cfg)}
    rec = recs.get(args.cq)
    if rec is None:
        raise SystemExit(f"{args.cq} is not in {cfg.snapshot} (run xd pull)")
    kind = args.kind or {"SCQ": "scope", "MpCQ": "metaproperty", "FCQ": "ask", "RCQ": "ask"}.get(rec.get("type"), "select")
    d = (cfg.provoke_dir if kind == "inconsistent" else cfg.cq_dir) / (args.id or rec["id"])
    if d.exists():
        raise SystemExit(f"{d} exists")
    d.mkdir(parents=True)
    spec = {"cq": rec["id"], "question": rec["question"], "kind": kind, "reasoning": "asserted",
            "provenance": f"example answer from {rec['source']}: {rec.get('answer') or '(none)'}"}
    spec["expect"] = {"select": {"rows": "expected.tsv", "match": "exact"}, "ask": {"ask": True},
                      "scope": {"terms": {}}, "metaproperty": {"class": "", "rigidity": ""},
                      "inconsistent": {"inconsistent": True}}[kind]
    if kind == "inconsistent":
        spec["data"] = ["data.ttl"]
        (d / "data.ttl").write_text("# the smallest data the ontology must reject\n", encoding="utf-8")
    (d / "test.yaml").write_text(yaml.safe_dump(spec, allow_unicode=True, sort_keys=False), encoding="utf-8")
    if kind in ("select", "ask"):
        (d / "query.rq").write_text(f"# {rec['id']}: {rec['question']}\n", encoding="utf-8")
    if kind == "select":
        (d / "expected.tsv").write_text("# one column per projected variable; first row is the header\n", encoding="utf-8")
    print(d.relative_to(cfg.root))
    return 0


def cmd_mutate(cfg, args) -> int:
    ns = _ns(cfg)
    specs = cqtest.load_specs(cfg)
    inf = graph.inferred(cfg) if args.reason else graph.Reasoned(None, True, "")
    runner = cqtest.Runner(cfg, graph.asserted(cfg), inf.graph, inf.message, ns)
    muts, stats = mutate.run(cfg, runner, specs, graph.tbox(cfg), ns, args.reason, args.limit, args.seed, args.op)
    if args.json:
        print(json.dumps({"stats": stats, "mutants": [{"mutant": m.label, "killed_by": m.killed_by, "error": m.error} for m in muts]},
                         ensure_ascii=False, indent=1))
        return 0
    print(f"{stats['killed']}/{stats['mutants']} mutants killed by {stats['tests_used']} passing tests "
          f"({'with' if stats['reasoning'] else 'without'} reasoning)\n")
    for m in muts:
        print(("ERROR    " if m.error else "KILLED   " if m.killed_by else "SURVIVED ") + m.label
              + (f"  ← {', '.join(m.killed_by)}" if m.killed_by else "") + (f"  ({m.error})" if m.error else ""))
    return 0


def cmd_query(cfg, args) -> int:
    ns = _ns(cfg)
    text = sys.stdin.read() if args.file == "-" else Path(args.file).read_text(encoding="utf-8")
    g = graph.inferred(cfg).graph if args.inferred else graph.asserted(cfg)
    if g is None:
        raise SystemExit("reasoning failed; run xd verify for the reasoner message")
    q = cqtest.prepare(text, ns)
    res = g.query(q)
    if res.type == "ASK":
        print(res.askAnswer)
    else:
        print("\t".join(str(v) for v in res.vars))
        for row in res:
            print("\t".join(compact(row[v], ns) for v in res.vars))
    print(f"# shape: {cqtest.shape(q)}", file=sys.stderr)
    return 0


def cmd_log(cfg, args) -> int:
    import datetime
    cfg.tests_root.mkdir(parents=True, exist_ok=True)
    log = cfg.tests_root / "design-log.tsv"
    new = not log.exists()
    clean = lambda s: " ".join((s or "").split())
    with log.open("a", encoding="utf-8") as fh:
        if new:
            fh.write("date\twhat\twhy\tevidence\n")
        fh.write(f"{datetime.date.today()}\t{clean(args.what)}\t{clean(args.why)}\t{clean(args.evidence)}\n")
    print(log.relative_to(cfg.root))
    return 0


def cmd_tags(cfg, args) -> int:
    agreed, disputes = ontoclean.merge(cfg, args.a, args.b, args.a_name, args.b_name, _ns(cfg), graph.tbox(cfg),
                                       args.a2, args.b2)
    print(f"{agreed} classes tagged in {cfg.ontoclean_file.relative_to(cfg.root)}; {len(disputes)} disagreements")
    if disputes:
        Path(args.disputes).write_text("# OntoClean disagreements for a human decision\n\n" + "\n".join(disputes), encoding="utf-8")
        print(f"disagreements: {args.disputes}")
    return 0


def cmd_freeze(cfg, args) -> int:
    lock = cfg.state_dir / FROZEN
    if args.action == "on":
        cfg.state_dir.mkdir(exist_ok=True)
        lock.write_text(json.dumps({"files": _test_files(cfg)}, indent=1))
        print(f"tests frozen ({len(_test_files(cfg))} files); edits to them are blocked until `xd freeze off`")
    elif args.action == "off":
        changed = _tampered(cfg)
        lock.unlink(missing_ok=True)
        print("tests unfrozen" + (f"; changed while frozen: {', '.join(changed)}" if changed else ""))
    else:
        print("frozen" if lock.exists() else "not frozen", *(_tampered(cfg) or []), sep="\n")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="xd", description="eXtreme Design checks for OWL ontologies")
    ap.add_argument("-C", "--root", type=Path, help="project directory (default: nearest xd.toml upwards)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("verify", help="reason, run every test, OntoClean, pitfalls, coverage")
    v.add_argument("--json", action="store_true")
    v.add_argument("--md", help="also write the markdown report to this file")
    v.add_argument("--no-reason", action="store_true", help="skip ROBOT: inferred tests error out, provocation tests are blocked")
    v.add_argument("--only", nargs="*", help="test or CQ ids")
    p = sub.add_parser("pull", help="refresh the CQ snapshot from the configured sources")
    p.add_argument("--source", nargs="*")
    l = sub.add_parser("lint", help="mechanical lint of the CQ snapshot")
    l.add_argument("--json", action="store_true")
    n = sub.add_parser("new", help="scaffold a test directory for a CQ from the snapshot")
    n.add_argument("cq")
    n.add_argument("--kind", choices=sorted(cqtest.KINDS))
    n.add_argument("--id", help="directory name when one CQ gets several tests")
    m = sub.add_parser("mutate", help="drop axioms one at a time; report which no test notices")
    m.add_argument("--reason", action="store_true", help="also re-reason each mutant (slow)")
    m.add_argument("--limit", type=int)
    m.add_argument("--seed", type=int, default=0)
    m.add_argument("--op", nargs="*", help="only these operators, e.g. drop-disjoint drop-domain")
    m.add_argument("--json", action="store_true")
    f = sub.add_parser("freeze", help="lock the tests while a model is being changed")
    f.add_argument("action", choices=["on", "off", "status"])
    q = sub.add_parser("query", help="run a SPARQL file (or - for stdin) over the test graphs, TSV out")
    q.add_argument("file")
    q.add_argument("--inferred", action="store_true")
    t = sub.add_parser("tags", help="merge two OntoClean tagger TSVs into ontoclean.ttl")
    t.add_argument("a")
    t.add_argument("b")
    t.add_argument("--a-name", default="A")
    t.add_argument("--b-name", default="B")
    t.add_argument("--disputes", default="ontoclean-disputes.md")
    t.add_argument("--a2", help="tagger A's reconciliation-round TSV (replaces its rows)")
    t.add_argument("--b2", help="tagger B's reconciliation-round TSV (replaces its rows)")
    g = sub.add_parser("log", help="append a decision to the design log")
    g.add_argument("what")
    g.add_argument("--why", required=True)
    g.add_argument("--evidence", default="")
    args = ap.parse_args(argv)
    cfg = config.load(args.root)
    return {"verify": cmd_verify, "pull": cmd_pull, "lint": cmd_lint, "new": cmd_new, "log": cmd_log, "tags": cmd_tags,
            "mutate": cmd_mutate, "freeze": cmd_freeze, "query": cmd_query}[args.cmd](cfg, args)


if __name__ == "__main__":
    sys.exit(main())
