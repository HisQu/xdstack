---
name: xd-model
description: "Solve one modelling issue in eXtreme Design: take the failing CQ tests that share it, generate competing candidate models from ontology design patterns, score them with xd verify numbers, pick a base and graft. Use for /xd-model, 'model this', 'which pattern fits', or step 3 of the xd loop."
---

# Modelling issue → module

A modelling issue is a set of failing tests that share one missing piece of the model: "office holding over time", "who mediated a payment", "implicit mentions". Solve one issue at a time. One attempt locks in the first shape that came to mind, so build competing candidates and let the tests choose.

## 1. Frame

1. Name the issue and list its tests (ids, current status). Every candidate must turn these green without turning any other test red.
2. Freeze: `xd freeze on`. Record the baseline: `xd verify --md /tmp/xd-before.md`.
3. Collect patterns that fit: the project's own recurring patterns first (read the modules for them: e.g. a factoid/attestation/evidence-set chain), then content ontology design patterns (n-ary relation, situation, participation, role, time-indexed situation, part-of, information realization), then reusable vocabularies the project already imports. Reuse beats minting.
   If the issue touches a concept from a reference resource (`<tests root>/resources/*/concepts.tsv`, see xd-reengineer), that sheet is a source too: one candidate is built from it, the others from patterns.
4. Fix the rubric, all measured by commands:
   - tests of the issue: pass count (`xd verify --only <ids>`)
   - regressions: tests that passed before and fail now (must be 0)
   - OntoClean violations after tagging the new classes (xd-ontoclean)
   - query shape of the issue's queries (lower is better; over budget is a smell)
   - new own terms vs. reused terms
   - pitfalls added (missing labels, definitions, domain/range)
   - historian readability: labels and definitions in every configured language

## 2. Candidates

Two or three candidates, each from a **different pattern** (or one from a reference-resource sheet), not variations of one. Run them one after another in separate git worktrees (or copies of the modules), each by a fresh subagent on a large model, briefed with: the issue, the tests, the fixtures, the chosen pattern, the rubric, and the rule that tests are frozen. A candidate changes modules and fixtures (the fixtures must express the test's evidence in the new model) and writes a short rationale naming what it rejected.

## 3. Score

Run in each candidate's tree:

```bash
xd verify --md score.md
xd mutate --limit 40           # axioms the candidate added that no test needs
```

Fill the rubric from the outputs, criterion by criterion. Have a judge from a different model family score the same outputs blind to which candidate is whose, then compare. Disagreement means the rubric was ambiguous: fix the rubric, don't average.

## 4. Pick and graft

Pick the base a maintainer can extend without breaking invariants; on a tie, the smaller one. Port one or two genuinely better pieces from the losers by hand (a definition, a property name, a fixture idea), re-run `xd verify`. If candidates converge, note it and ship the shared shape. If they diverge wildly, the issue was framed too broadly: split it.

## 5. Close

- `xd freeze off`, then `xd verify` green on the chosen model.
- Append to the design log: the issue, the candidates and their patterns, the scores, the pick and why, the grafts.
- New classes go to xd-ontoclean before integration.

## Rules

- Never edit a test to make a candidate pass. A test that looks wrong goes back to xd-intake as a question.
- A candidate that needs a query over the shape budget loses that criterion even when it passes.
- Fixture changes are model changes: they show the model can express the evidence. Keep the source text and its anchors unchanged.
