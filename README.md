# xdstack

eXtreme Design (XD) for OWL ontologies, as Claude Code skills plus one CLI.

XD (Presutti, Blomqvist et al.) turns requirement stories into competency questions (CQs), each CQ into a test before the model exists, and builds small modules against those tests. xdstack makes every step of that loop checkable: requirements are pulled from where the requesters write them (the CQ Manager), each CQ type gets its own kind of test, OntoClean and pitfalls are checked mechanically, mutation testing shows which axioms no requirement needs, and tests are locked while the model changes.

## Parts

| part | what |
|---|---|
| `skills/xd` | the runner: non-negotiables, CQ-type routing, the loop, which skill does which step |
| `skills/xd-setup` | put a repository under XD: `xd.toml`, sources, baseline |
| `skills/xd-intake` | pull, lint, route and split CQs; questions for requesters |
| `skills/xd-reengineer` | reuse a reference resource (taxonomy, other ontology): concept sheets, branch decisions, SKOS mappings |
| `skills/xd-test` | CQ → test, expectation first, blind round-trip check |
| `skills/xd-model` | one modelling issue → competing pattern-based candidates → pick and graft |
| `skills/xd-ontoclean` | two-tagger panel, counterexamples, mechanical constraint check |
| `skills/xd-provoke` | error provocation and negative tests |
| `skills/xd-integrate` | verify, mutation, blast radius, version bump, requester report |
| `xdkit/` | the `xd` CLI the skills call |
| `hooks/` | blocks edits to tests while `xd freeze on` is active |

## Install

```bash
uv tool install --editable /path/to/xdstack       # the xd command
claude plugin marketplace add /path/to/xdstack    # the skills and the hook
claude plugin install xdstack@xdstack
```

ROBOT (https://robot.obolibrary.org/) must be on `PATH` for reasoning.

## The CLI

```
xd pull                  CQ snapshot from the sources in xd.toml (CQ Manager, markdown catalogs)
xd lint                  mechanical CQ lint
xd new <CQ>              scaffold a test for a CQ (kind chosen from its type)
xd query <file|->        SPARQL over the test graphs, TSV out, query shape on stderr
xd verify [--md f]       reason + tests + OntoClean + pitfalls + coverage; exit 1 on failure
xd mutate [--reason]     drop axioms one by one; which does no test notice?
xd tags A.tsv B.tsv      merge two OntoClean taggers; agreed tags in, disagreements out
xd freeze on|off|status  lock tests while modelling
xd log "what" --why ...  append to the design log
```

## Test kinds by CQ type

| CQ type | test kind | passes when |
|---|---|---|
| SCQ scoping | `scope` | every concept in the answer maps to a declared, labelled term |
| VCQ validating | `select` | the query returns the example answer's rows on the fixtures |
| FCQ foundational | `ask` + `requires: [alignment]` | the alignment entails the subsumption |
| RCQ relationship | `ask` / `scope` | the relation exists in the TBox |
| MpCQ metaproperty | `metaproperty` | the OntoClean tag matches |
| error provocation | `inconsistent` | the reasoner rejects the data |
| negative | `ask` with `ask: false` | nothing unintended follows |

See `skills/xd/references/` for the CQ types and the test file format.

## Develop

```bash
uv run --extra dev pytest
```

## License

MIT, see [LICENSE](LICENSE).
