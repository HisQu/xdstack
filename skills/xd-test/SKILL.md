---
name: xd-test
description: "Turn a competency question into an executable test before modelling: a SPARQL query, an expected answer taken from the requester's example answer, and a fixture that contains the evidence. Includes a blind round-trip check of the query. Use for /xd-test, 'formalize this CQ', 'write the test for CQ-X', or step 2 of the xd loop."
---

# CQ → test

A test is only as good as its expectation. The expectation comes from the requirement side: the requester's example answer, read against the source text. The ontology's current output never sets it.

## 1. Pick the kind

From the CQ type ([cq-types](../xd/references/cq-types.md)): SCQ `scope`, VCQ `select`, FCQ `ask` with `requires: [alignment]`, RCQ `ask` on the TBox, MpCQ `metaproperty`. Scaffold:

```bash
xd new RG-D.4                  # --kind to override, --id for a second test of the same CQ
```

## 2. Write the expectation first

Before writing any query:

1. Read the example answer. Write down, in the requester's words, the rows it implies.
2. Find which fixture holds the evidence for those rows (grep the fixtures for the names, sigla or regest numbers). Keep only the rows the fixtures can contain.
3. If no fixture holds the evidence, the test is `status: blocked` with `blocked: "needs a fixture with <source>"`. Name the source exactly (volume, number, date). Stop here for this CQ.
4. Fill `expected.tsv` (select) or `expect` (other kinds). With answers in the requester's words use `match: substring`; with open-ended answers ("u. v. a.", "…") use `match: contains`; use `exact` only when the requirement fixes the whole answer.
5. Write `provenance:`: which answer, which group, which fixture.

## 3. Write the query

Write the most direct query the model allows, and run it while you write:

```bash
xd query src/evaluation/cq/RG-D.4/query.rq            # asserted fixtures
xd query src/evaluation/cq/RG-D.4/query.rq --inferred # after reasoning
```

Use `reasoning: inferred` only when the answer genuinely depends on an entailment (a subclass, a property chain, a domain/range typing). A test that passes only because a fixture materialized a derived triple tests the fixture, not the ontology; say so in `notes` when that's the case.

Watch the shape line `xd query` prints. A query over the budget (default 8 triples, 1 UNION, 2 OPTIONAL, 6 path steps) means the model and the question don't fit. Don't raise the budget to make it pass: record it as a modelling issue for xd-model.

## 4. Round-trip check

Give a small model, in a fresh subagent, only `query.rq` and the prefixes (never the CQ, the answer, or this conversation), and ask: "Say in one plain sentence what question this query answers." Compare its sentence with the CQ:

- same question → keep the test
- narrower or broader (a missing filter, a different parameter, an extra join) → fix the query, or note why the narrowing is intended
- different question → the query is wrong

Record the verdict in `notes` (`round-trip: same`, or what differed).

## 5. See it fail for the right reason

```bash
xd verify --no-reason --only RG-D.4
```

A new test must end `fail` (the model can't answer yet), `pass` (the model already answers, so say so), or `blocked` (with a reason). It must never end `error`. When it fails, check that the failure detail names the missing rows or terms you expected, not a typo.

## 6. Freeze

Once a batch of tests is written and reviewed: `xd freeze on`. From here the model changes and the tests don't.

## Output

Per CQ: test id, kind, result, the expectation's provenance, round-trip verdict, and for blocked tests the exact missing fixture or alignment. Group the failures by the modelling issue they share: that's the input to xd-model.
