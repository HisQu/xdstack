"""Collect everything `xd verify` found into one dict and render it as markdown."""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import asdict

RANK = {"fail": 0, "error": 1, "blocked": 2, "pass": 3}


def coverage(records: list[dict], results: list) -> dict:
    by_cq: dict[str, list[str]] = defaultdict(list)
    for r in results:
        if r.cq:
            by_cq[r.cq].append(r.status)
    rows, table = [], defaultdict(Counter)
    for rec in records:
        sts = by_cq.get(rec["id"])
        status = min(sts, key=RANK.get) if sts else "unformalized"
        rows.append({"id": rec["id"], "type": rec.get("type") or "untyped", "status": status,
                     "has_answer": bool(rec.get("answer"))})
        table[rec.get("type") or "untyped"][status] += 1
    unknown = sorted(set(by_cq) - {r["id"] for r in records})
    return {"cqs": rows, "by_type": {k: dict(v) for k, v in sorted(table.items())}, "unknown_cq_ids": unknown}


def build(results, reasoning, onto, pitfalls, untested, cov, tampered) -> dict:
    violations, oc_stats = onto
    return {
        "reasoning": reasoning,
        "tests": [asdict(r) for r in results],
        "counts": dict(Counter(r.status for r in results)),
        "over_budget": [{"id": r.id, "metrics": r.over_budget, "shape": r.shape} for r in results if r.over_budget],
        "ontoclean": {"violations": [asdict(v) for v in violations], **oc_stats},
        "pitfalls": [{"code": c, "term": t, "message": m} for c, t, m in pitfalls],
        "untested_terms": untested,
        "coverage": cov,
        "tampered": tampered,
    }


def failed(rep: dict, fail_on_pitfalls: list[str]) -> bool:
    return bool(rep["counts"].get("fail") or rep["counts"].get("error") or not rep["reasoning"]["ok"]
                or rep["ontoclean"]["violations"] or rep["tampered"]
                or any(p["code"] in fail_on_pitfalls for p in rep["pitfalls"]))


def markdown(rep: dict, limit: int = 25) -> str:
    c = rep["counts"]
    oc = rep["ontoclean"]
    pit = Counter(p["code"] for p in rep["pitfalls"])
    cov = rep["coverage"]
    status_total = Counter(r["status"] for r in cov["cqs"])
    L = ["# xd report", ""]
    rs = rep["reasoning"]
    L.append(f"- Reasoner: {'skipped (--no-reason)' if rs.get('skipped') else 'consistent' if rs['ok'] else 'FAILED'}")
    L.append(f"- Tests: {c.get('pass', 0)} pass, {c.get('fail', 0)} fail, {c.get('error', 0)} error, {c.get('blocked', 0)} blocked")
    L.append(f"- CQs: {len(cov['cqs'])} in snapshot; " + ", ".join(f"{v} {k}" for k, v in sorted(status_total.items())))
    L.append(f"- OntoClean: {len(oc['violations'])} violations; {oc.get('tagged', 0)}/{oc.get('classes', 0)} classes tagged")
    L.append(f"- Pitfalls: " + (", ".join(f"{k} {v}" for k, v in sorted(pit.items())) or "none"))
    L.append(f"- Own terms no test touches: {len(rep['untested_terms'])}")
    L.append(f"- Queries over the shape budget: {len(rep['over_budget'])}")
    if rep["tampered"]:
        L.append(f"- **Tests changed while frozen:** {', '.join(rep['tampered'])}")
    if not rep["reasoning"]["ok"]:
        L += ["", "## Reasoner", "", "```", rep["reasoning"]["message"][-2000:], "```"]
    bad = [t for t in rep["tests"] if t["status"] in ("fail", "error")]
    if bad:
        L += ["", "## Failing tests", "", "| test | CQ | kind | detail |", "|---|---|---|---|"]
        L += [f"| {t['id']} | {t['cq'] or ''} | {t['kind']} | {t['detail'].replace('|', '/')[:300]} |" for t in bad]
    blocked = [t for t in rep["tests"] if t["status"] == "blocked"]
    if blocked:
        L += ["", "## Blocked tests", "", "| test | CQ | why |", "|---|---|---|"]
        L += [f"| {t['id']} | {t['cq'] or ''} | {t['detail']} |" for t in blocked]
    if rep["over_budget"]:
        L += ["", "## Over the query-shape budget", ""]
        L += [f"- {o['id']}: {', '.join(o['metrics'])} ({o['shape']})" for o in rep["over_budget"]]
    L += ["", "## CQ coverage by type", "", "| type | " + " | ".join(RANK) + " | unformalized |",
          "|---|" + "---|" * (len(RANK) + 1)]
    for t, cnt in cov["by_type"].items():
        L.append(f"| {t} | " + " | ".join(str(cnt.get(k, 0)) for k in [*RANK, "unformalized"]) + " |")
    if cov["unknown_cq_ids"]:
        L += ["", f"Tests name CQ ids missing from the snapshot: {', '.join(cov['unknown_cq_ids'])}"]
    if oc["violations"]:
        L += ["", "## OntoClean violations", ""]
        L += [f"- {v['sub']} ⊑ {v['sup']}: {v['rule']}" for v in oc["violations"]]
    if rep["pitfalls"]:
        L += ["", "## Pitfalls", ""]
        for code in sorted(pit):
            items = [p for p in rep["pitfalls"] if p["code"] == code]
            L.append(f"- **{code}** ({len(items)}): " + "; ".join(f"{p['term']} ({p['message']})" for p in items[:limit])
                     + (" …" if len(items) > limit else ""))
    if rep["untested_terms"]:
        L += ["", f"## Own terms no test touches ({len(rep['untested_terms'])})", "",
              ", ".join(rep["untested_terms"][:80]) + (" …" if len(rep["untested_terms"]) > 80 else "")]
    return "\n".join(L) + "\n"
