---
name: xd-setup
description: "Set up eXtreme Design checks in an ontology repository: write xd.toml, connect the requirement sources (CQ Manager, markdown catalogs), install the xd CLI, take the first snapshot and the first report. Use for /xd-setup, 'set up xd here', or when `xd` says no xd.toml was found."
---

# Set up XD in a repository

Interview the repository, not the user. Everything below can be found by reading files; ask only for what no file holds (for example a CQ Manager project id when several exist).

## 1. Install the CLI

```bash
uv tool install --editable <path to this plugin>      # gives `xd`
robot --version                                        # ROBOT does the reasoning
```

If ROBOT is missing, say so and give the install link (https://robot.obolibrary.org/); `xd verify --no-reason` still runs everything except reasoning.

## 2. Find the parts

- **Modules**: the `.ttl`/`.owl` files that make up the ontology, and the catalog file that resolves their `owl:imports`.
- **Own namespaces**: the namespaces the project defines terms in (not instance namespaces, not imported vocabularies). Pitfalls, OntoClean and coverage judge only these.
- **Fixtures**: instance data that represents real sources (mockups, worked examples, regression data). Tests run over all of them.
- **Fixtures the reasoner can't read**: try `robot merge ... reason` once with everything; files that fail to parse as OWL go into `reason_exclude` (they stay visible to SPARQL tests).
- **Requirement sources**: a CQ Manager project (`kind = "cqmanager"`, credentials from env vars or a gitignored env file, never from xd.toml), markdown CQ catalogs (`kind = "markdown"` with a regex whose groups are `id` and `question`).
- **Label languages and definition properties** the project uses.
- **Tests root**: reuse a directory the project already names for evaluation if there is one.

## 3. Write xd.toml

```toml
[ontology]
modules = ["src/ontology/core.ttl", "src/ontology/domain.ttl"]
catalog = "src/ontology/catalog-v001.xml"
namespaces = ["https://example.org/core#"]
alignments = []                 # foundational-ontology alignment modules, when they exist

[fixtures]
files = ["src/ontology/examples/*.ttl"]
reason_exclude = []

[reasoner]
name = "HermiT"                 # ELK for big TBoxes; HermiT for full OWL 2 DL
axiom_generators = "SubClass ClassAssertion"

[tests]
root = "src/evaluation"

[prefixes]                      # used by queries, expected.tsv and reports
ex = "https://example.org/core#"

[budget]                        # query-shape budget per CQ
triples = 8
unions = 1
optionals = 2
path_steps = 6

[quality]
label_languages = ["en"]
definition_properties = ["http://www.w3.org/2004/02/skos/core#definition"]
fail_on_pitfalls = []           # e.g. ["P01-undeclared"] once the backlog is clean

[sources.cqm]
kind = "cqmanager"
env_file = ".env"               # CQM_URL, CQM_USER, CQM_PASSWORD
project = "<project uuid>"
prefix = "X-"
```

Add `.xd/` to `.gitignore` (cache, report, freeze lock). Commit `cqs.json`: a pull is then a reviewable diff of what the requesters changed.

## 4. First run

```bash
xd pull && xd lint | tail -5 && xd verify --md /tmp/xd-first.md
```

The first report is the baseline: reasoner status, pitfalls, how many CQs have example answers, how many own terms no test touches. Report those numbers; don't fix anything yet.

## 5. Wire the guard and CI

- The plugin's PreToolUse hook blocks edits to tests while `xd freeze on` is active. It needs nothing per project.
- CI: a job that installs ROBOT and `xdkit` and runs `xd verify --md report.md`; it exits non-zero on failing tests, reasoner failure, OntoClean violations, or tests changed while frozen. Keep `xd pull` out of CI (it needs credentials and changes the snapshot); pull locally and commit.

## Done when

`xd verify` runs end to end in this repository, and the reply names the baseline numbers and any parts you could not find.
