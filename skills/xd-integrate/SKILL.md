---
name: xd-integrate
description: "Integrate an eXtreme Design module into the ontology and release it: full xd verify, mutation testing, blast radius over dependent modules and fixtures, version bump driven by which tests changed, and a per-CQ status report for the requesters. Use for /xd-integrate, 'is this ready to merge', 'release the ontology', or step 6 of the xd loop."
---

# Integrate and release

## 1. Full verify

```bash
xd freeze status            # must be "not frozen"; a frozen suite means a modelling step never closed
xd verify --md report.md
```

Required: reasoner consistent, no failing or erroring test that passed before, no OntoClean violation without a recorded decision, no test changed while frozen. Compare with the last committed report or the main branch: every status change per CQ needs an explanation.

## 2. Mutation

```bash
xd mutate                   # fast: asserted-graph tests, every axiom
xd mutate --reason --limit 30   # slow: re-reasons each sampled mutant
```

A surviving mutant is an axiom no test needs. For each survivor in the new module decide one of: add the test that needs it (which CQ motivates the axiom?), delete the axiom, or record why it stays (e.g. it serves a consumer outside the tests, such as an extraction prompt). Report the killed/total ratio before and after.

## 2b. Mappings to reference resources

For each own term adopted or adapted from a reference resource, add the SKOS mapping to `resources/<name>/mappings.ttl` with a note on any departure (xd-reengineer). Check that every mapping target exists in the pinned version of the resource (SHA-256 in `source.md`) and every departure has a note. No reasoner or mutation run sees these; this check is the only one.

## 3. Blast radius

What else reads the changed terms?

- other modules that import or reference them (`grep` for the IRIs across modules)
- fixtures and mockups using them (`xd verify` P01 and P07 catch undeclared and deprecated uses)
- downstream consumers: viewers, extraction prompts, exports, documentation. Grep for local names in the repository and in sibling repositories that vendor the ontology.

Each consumer either still works (show how you checked) or gets a migration (a SPARQL UPDATE script that rewrites data, shipped with the release).

## 4. Version

| change | bump |
|---|---|
| a test's query had to change to keep passing (the way to ask a CQ changed) | major |
| a term was removed or its meaning narrowed; deprecate it (`owl:deprecated true`, replacement pointer) instead of deleting | major |
| new terms, new tests passing, no query changed | minor |
| labels, definitions, comments only | patch |

Update `owl:versionInfo`/`owl:versionIRI` in each changed module and the changelog.

## 5. Report to the requesters

From `.xd/report.json`: per CQ the status (pass / fail / blocked / unformalized) and, for each failing or blocked one, the plain-language reason ("needs regest RG I 1234 as a fixture", "the ontology has no term for Dignität"). Write it for historians: no IRIs without their labels.

Writing statuses back to the CQ Manager (tags or comments) is an outward action: prepare the list, and post it only when the user asked for it.

## Output

The verify numbers before and after, mutation ratio, blast-radius list with how each consumer was checked, the version bump and why, and the requester report.
