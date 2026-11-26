---
name: xd-intake
description: "Bring requirements into eXtreme Design: pull competency questions from the CQ Manager or catalogs, lint them, route each to a CQ type, split compound questions, find duplicates, and turn unclear ones into questions for the requesters. Use for /xd-intake, 'pull the CQs', 'triage the feedback', or new requester input."
---

# Requirements intake

A CQ that is vague, compound or untyped produces a test that checks the wrong thing. Intake fixes the requirement before anyone formalizes it, and never by guessing what the requester meant.

## 1. Pull and lint

```bash
xd pull                 # writes <tests root>/cqs.json
git diff --stat -- '*cqs.json'
xd lint                 # L01 … L07
```

Read the diff first: new, changed and deleted CQs since the last pull are the work list. A changed example answer on a CQ that already has a test means that test's expectation must be revisited (step 4).

## 2. Route untyped CQs

For each L01 finding, decide the type from the question and its answer (table in [cq-types](../xd/references/cq-types.md)):

- asks for kinds of things → SCQ
- asks for facts about individuals or for values → VCQ
- asks how a class aligns with a foundational ontology → FCQ
- asks how two classes relate → RCQ
- asks about rigidity, identity, unity, dependence → MpCQ

A routing is a proposal for the requester, not a silent fix: list it under "proposed types". Writing types back to the CQ Manager is an outward action: do it only when the user asked for it.

## 3. Work through the other lint findings

| finding | action |
|---|---|
| L02 compound | propose the split ("Welche … und wie viele …" becomes two CQs) |
| L03 duplicate | name the pair and which wording to keep; a duplicate shares its test, it doesn't get its own |
| L04 yes/no wording for SCQ/VCQ | propose the entity-asking form ("Ist X …?" → "Welche X …?") |
| L05 no example answer | the CQ can't be tested yet: add it to the questions for requesters with a concrete prompt ("Name one person you would expect, and the regest it comes from") |
| L06 open-ended answer | fine for testing; note that its test uses `match: contains` |
| L07 modelling vocabulary in a VCQ/SCQ | the requester wrote the model into the question; propose domain wording |

Then read every CQ the lint left clean once more for what a regex can't see: a parameter without an example value ("eine bestimmte Diözese" with no diocese named), terms the domain uses in more than one sense (tag "Begriffsklärung!"), answers that contradict another CQ's answer.

## 4. Changed answers on tested CQs

When an example answer changed and a test encodes the old one, the requester is the authority: unfreeze (`xd freeze off`), update the expectation, and append a design-log row (`date, what, why, evidence`) that cites the CQ Manager change. Never update an expectation because the model returns something else.

## 5. Free-text feedback

Expert feedback arrives as documents and comments too. Classify each remark as one of: new CQ, revision of CQ <id>, out of scope, ontology bug, test bug. Ontology bugs become failing tests in xd-test; the rest go into the questions list.

## Output

- the work list (new / changed / deleted CQs since the last pull)
- proposed types, splits and rewordings, each with the CQ id
- questions for requesters, each answerable from your message alone
- the CQs ready for xd-test, in the order you would formalize them (highest value first: CQs with example answers whose sources are in the fixtures)

Delegate the mechanical part (lint summary, duplicate pairs, answer-to-fixture lookups) to a small model; keep routing and rewording judgments with a larger one.
