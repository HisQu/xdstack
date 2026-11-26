---
name: xd-provoke
description: "Attack an ontology the way eXtreme Design's error-provocation testing does: write data that must be rejected, entailments that must never follow, and CQ variants the model should answer, and keep only the findings a run proves. Use for /xd-provoke, 'stress test the ontology', 'what does this module let through', or step 5 of the xd loop."
---

# Error provocation

CQ tests show the model can say what it should. Provocation shows it refuses what it shouldn't, and that it doesn't quietly entail things nobody intended. In OWL's open world, unintended entailments are the failure that positive tests never see.

## 1. Pick targets

From the module being changed (or the whole ontology on a periodic pass):

- disjointness that should exist but doesn't (siblings aren't disjoint by default)
- functional properties and cardinalities: data with two values must be rejected
- domain/range: a wrong-typed subject or object makes the reasoner *infer* a type rather than reject it; decide whether that inference is acceptable
- property chains, inverses, transitivity: what do they entail on real fixtures?
- identity: anything that would merge two individuals (`owl:sameAs`, inverse-functional properties, keys)
- the project's stated "must never" rules: read the scope notes and docs for "never", "not", "must not", "SHACL, not OWL"

## 2. Write each attack as a test

| attack | test |
|---|---|
| data the ontology must reject | `provoke/<id>/` with `kind: inconsistent`, `data: [data.ttl]` |
| an entailment that must never follow | `cq/<id>/` with `kind: ask`, `reasoning: inferred`, `expect: {ask: false}` |
| a CQ variant (other parameter, other source) that should be answerable | a `select` test against an existing fixture |

`data.ttl` stays minimal: the few triples that trigger the case, plus the individuals they need. Use the project's own instance namespace.

Rules that the project deliberately keeps out of OWL (because a cardinality axiom would merge individuals instead of reporting an error) are checks over data: write them as `ask` tests over the fixtures with `ask: false` ("no mention has two coherence contexts"), not as inconsistency tests.

## 3. Run and keep only what a run proves

```bash
xd verify --only <ids>
```

- An `inconsistent` test that passes proves the ontology rejects the case: keep it as a regression guard.
- One that fails ("the reasoner accepted data that should be rejected") is a finding only if the case really must be rejected. Check the project's intent (scope notes, design log, docs) before reporting it; an accepted case the design wants accepted is a wrong test, so delete it.
- A negative `ask` that fails shows an unintended entailment: report the triples that produce it (`xd query --inferred` with the ASK turned into a SELECT).

Run attacks one at a time with a fresh small or medium model per target area when delegating; a large model reviews the surviving findings for intent.

## Output

Each surviving finding with: the test id, the triples, what the reasoner did, why the project's intent says it's wrong (with a quote), and the smallest model change that would fix it. Tests that passed are listed as new regression guards.
