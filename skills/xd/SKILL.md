---
name: xd
description: "Run eXtreme Design (XD) ontology engineering with tests: requirements (competency questions) in, executable tests, pattern-based modules, OntoClean and integration out. Use for /xd, 'extreme design', 'XD this', designing or changing an OWL ontology against user requirements, or deciding which xd-* skill a step needs."
---

# eXtreme Design

XD (Presutti, Blomqvist et al.) builds an ontology the way XP builds code: the customer's stories become competency questions (CQs), each CQ becomes a test before the model exists, and small modules are designed against those tests and then integrated. This skill runs that loop and routes each step to the skill that does it. The `xd` CLI (package `xdkit` in this plugin) does every mechanical check, so no step ends on an agent's say-so.

## Non-negotiables

1. **No claim without a run.** "The ontology supports CQ-X", "this axiom is needed", "the module is clean" are claims. Each needs a passing `xd verify` (or `xd mutate`, `xd query`) output you saw this session. Quote the line.
2. **Expected answers come from the requirement side.** The CQ's example answer (CQ Manager `exampleAnswer`, a historian, the source text) fixes what a test expects. Never derive an expectation from what the current model happens to return. If the model returns something else, the test fails and the gap is reported.
3. **Tests are frozen while the model changes.** `xd freeze on` before a modelling step, `xd freeze off` after. The plugin's hook blocks edits to tests while frozen. Changing a test needs a design-log entry saying why the requirement, not the model, was wrong.
4. **Route by CQ type.** Each type has its own test kind (table below). A CQ without a type is triaged first (xd-intake), not guessed at.
5. **A test that can't run says why.** Missing fixture, missing alignment, wrong CQ type: mark it `blocked` with the reason. Blocked is visible in every report; silently skipped is not allowed.
6. **Findings go to the person who owns them.** A failing test whose expectation looks wrong is a question for the requester, not something to edit away. Collect those as questions with the evidence.

## CQ types and test kinds

The type vocabulary follows Keet & Khan's CQ typology, as used by the CQ Manager:

| type | asks | test kind | passes when |
|---|---|---|---|
| SCQ scoping | what is in scope (kinds of things) | `scope` | every concept the answer lists maps to a declared, labelled term |
| VCQ validating | facts over data | `select` (+ fixture) | the query returns the example answer's rows on the fixtures |
| FCQ foundational | alignment to a foundational ontology | `ask`, `requires: [alignment]` | the subsumption is entailed |
| RCQ relationship | how classes relate | `ask` over the TBox | the relation (property, domain/range, restriction) exists |
| MpCQ metaproperty | rigidity, identity, unity, dependence | `metaproperty` | the OntoClean tag in `ontoclean.ttl` matches |
| — error provocation | what must be rejected | `inconsistent` (provoke/) | the reasoner rejects the bad data |
| — negative | what must never follow | `ask` with `ask: false` | nothing unintended is entailed |

Details and examples: [references/cq-types.md](references/cq-types.md). File format: [references/test-format.md](references/test-format.md).

## The loop

| step | skill | output |
|---|---|---|
| 0. Set up a project once | [xd-setup](../xd-setup/SKILL.md) | `xd.toml`, first `xd pull`, first report |
| 1. Requirements in | [xd-intake](../xd-intake/SKILL.md) | snapshot, lint findings, routed and split CQs, questions for requesters |
| 1b. Reference resources in (once per resource) | [xd-reengineer](../xd-reengineer/SKILL.md) | concept sheets, branch decisions with the resource's authors, questions |
| 2. CQ → test, red first | [xd-test](../xd-test/SKILL.md) | one test directory per CQ, failing or blocked for the right reason |
| 3. Modelling issue → module | [xd-model](../xd-model/SKILL.md) | candidate models from patterns, the chosen one, design-log entry |
| 4. Meta-properties | [xd-ontoclean](../xd-ontoclean/SKILL.md) | tags with rationale, zero violations or a decision per violation |
| 5. Attack it | [xd-provoke](../xd-provoke/SKILL.md) | error-provocation and negative tests that survived a run |
| 6. Integrate and release | [xd-integrate](../xd-integrate/SKILL.md) | green `xd verify`, mutation report, version bump, status per CQ |

Small changes may skip steps 3–5, never 2 and 6. Step 1b runs when a project reuses a reference resource (a domain taxonomy, another ontology); it is NeOn's re-engineering scenario folded into the loop, and its sheets feed steps 3 and 6. A "small change" still starts with the test that shows the need.

## Commands

```
xd pull            refresh the CQ snapshot from the sources in xd.toml
xd lint            mechanical CQ lint (type, compound, duplicate, open answer, ...)
xd new <CQ>        scaffold a test directory for a CQ
xd query <file|->  run SPARQL over the test graphs (add --inferred for the reasoned graph)
xd verify          reason + all tests + OntoClean + pitfalls + coverage; exit 1 on failure
xd mutate          drop axioms one at a time; list the ones no test notices (--reason, --op, --limit)
xd tags A.tsv B.tsv  merge two OntoClean taggers: agreed tags into ontoclean.ttl, disagreements to a file
xd freeze on|off   lock tests during modelling
xd log "what" --why "..." --evidence "..."   append a decision to the design log
```

`xd verify --md <file>` writes the report for humans; `.xd/report.json` holds the same data for agents.

## Subagents and models

The loop has jobs of very different weight. Give each the smallest model that does it well, and run them one after another unless the user asked for parallel work:

| job | weight | why |
|---|---|---|
| mapping answer words to terms, scaffolding tests, running `xd` and summarizing | small/medium | lookup and bookkeeping |
| round-trip translation of a query back to plain language | small, and blind to the CQ | the point is an independent reader |
| writing SPARQL for a VCQ over unfamiliar fixtures | medium | needs the data shape, not design judgment |
| OntoClean tagging | two independent taggers, different models | judgment; disagreement is the signal |
| candidate models in xd-model, judging candidates | large; judge from another model family | design judgment |

Project or user model rules override this table.

## Reply

End each XD step with: what ran (commands), what changed (files), the numbers from `xd verify` before and after, and the open questions for requesters with their evidence.
