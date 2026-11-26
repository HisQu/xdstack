"""Mechanical CQ lint. Catches what a regex can; the xd-intake skill does the rest."""
from __future__ import annotations

import re
from collections import defaultdict

YES_NO = re.compile(r"^(ist|sind|gibt es|hat|haben|kann|können|besitzt|gehört|tritt|is|are|does|do|can|has|have)\b", re.I)
COMPOUND = re.compile(r"\b(und|and|sowie)\s+(wer|wen|wem|welche[nmrs]?|wie|wo|wann|who|which|what|how|where|when)\b", re.I)
OPEN_ANSWER = re.compile(r"(u\.\s*v\.\s*a\.|…|\.\.\.|\bzahlreiche\b|\betc\b|\bvgl\.|\bu\.\s*a\.|\bz\.\s*b\.)", re.I)
MODEL_TERMS = re.compile(r"\b(factoid|assertion|attestation|klasse|class|bfo|instanz|instance|property|entität)\b", re.I)
ENTITY_TYPES = {"VCQ", "SCQ"}


def _norm(s: str) -> str:
    return re.sub(r"\W+", " ", s).casefold().strip()


def lint(records: list[dict]) -> dict[str, list[str]]:
    issues: dict[str, list[str]] = defaultdict(list)
    seen: dict[str, str] = {}
    for r in records:
        q, a, t = r["question"], r.get("answer") or "", r.get("type")
        add = issues[r["id"]].append
        if not t:
            add("L01 no CQ type: route it (SCQ/VCQ/FCQ/RCQ/MpCQ) before formalizing")
        if q.count("?") > 1 or COMPOUND.search(q):
            add("L02 compound question: split it so each part gets its own test")
        key = _norm(q)
        if key in seen:
            add(f"L03 duplicate of {seen[key]}")
        else:
            seen[key] = r["id"]
        if "Duplikat" in r.get("tags", []):
            add("L03 tagged as duplicate in the source")
        if t in ENTITY_TYPES and YES_NO.match(q):
            add(f"L04 yes/no wording for a {t}: a {t} should ask for entities or values")
        if not a:
            add("L05 no example answer: a test needs one (ask the requester)")
        elif OPEN_ANSWER.search(a):
            add("L06 open-ended example answer: test with match: contains, never exact")
        if t in ENTITY_TYPES and MODEL_TERMS.search(q):
            add(f"L07 {t} uses modelling vocabulary: requirements should be in domain words")
    return {k: v for k, v in issues.items() if v}
