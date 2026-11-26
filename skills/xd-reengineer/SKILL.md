---
name: xd-reengineer
description: "Re-engineer a reference resource (a domain taxonomy, thesaurus, classification scheme or someone else's ontology, e.g. the historians' own model) for eXtreme Design: reverse-engineer it once into concept sheets, decide per branch with its authors how to read it, and hand the sheets to xd-model as candidate input and to xd-integrate as SKOS mappings. Use for /xd-reengineer, 'reuse the historians' ontology', 'map to the reference taxonomy', or NeOn scenarios 2/4."
---

# Re-engineering a reference resource

XD reuses content patterns: shapes that say *how* to model. A reference resource says *what* a domain contains and what its experts call it. It is neither a requirement (that's a CQ with an example answer) nor a pattern. NeOn handles it as re-engineering (scenario 2 for non-ontological resources, scenario 4 for ontological ones) in three phases: reverse engineering → restructuring → forward engineering. Here the first two run once over the whole resource; forward engineering runs per modelling issue inside the XD loop.

```
once, whole resource (this skill)        per modelling issue (xd-model, xd-integrate)
reverse engineering → concept sheets     one candidate built from the sheet
restructuring → decisions with authors   mapping + reason for any departure
```

Why split it: consulted concept by concept, a resource's structural mismatches (one act filed once as an event and once as an entry subject) never show; handed whole to every candidate, it makes them converge.

## Files

`<tests root>/resources/<name>/`:

| file | what |
|---|---|
| `source.md` | path or URL, SHA-256, date, authors, NeOn scenario (2 or 4), what kind of resource it is |
| `concepts.tsv` | one row per concept (the sheets) |
| `decisions.md` | per branch: how to read its links, what is in scope, who decided |
| `mappings.ttl` | `skos:exactMatch`/`closeMatch`/`broadMatch`/`narrowMatch` from own terms to the resource, each with `skos:note` |

## 1. Reverse engineering (mechanical, small model)

Write `concepts.tsv` with a short rdflib script, not by hand. Columns:

`id  label  kind  parent  parent_reading  definition  examples  source_strings  own_term  decision  note`

- `kind`: class | individual | value (an individual used as a code-list value, e.g. orders as individuals of a grade class)
- `parent`: the resource's own parent link, verbatim
- `source_strings`: the resource's pointers into source text (e.g. `stringInRG`); they tell you which regests to turn into fixtures
- `own_term`: the matching own term if one exists (by label/definition), else empty
- `parent_reading`, `decision`: left empty here; step 2 fills them

Also record the resource's shape in `source.md`: counts of classes, individuals, subclass links, domains/ranges, restrictions, disjointness. A taxonomy with definitions and almost no axioms is a classification scheme whatever its file format says.

## 2. Restructuring (judgment, with the resource's authors)

Go branch by branch (a root and its descendants), not concept by concept. For each branch decide and write into `decisions.md` and the `parent_reading` column:

- **How to read its parent links:** `subclass` (every instance is one), `broader` (filed under, for finding), `partof`, or `instance`. Indexing schemes mostly mean `broader`; reading them as `subclass` imports their filing decisions as logic.
- **Scope:** which concepts the ontology should cover. Do not turn the whole resource into scope tests: "the experts have this concept" is not "the ontology must model it". A concept enters scope through a CQ.
- **Conflicts** with CQs, example answers or the current model: these are questions for the authors (the same people who write the CQs, usually), handled like intake questions. Never resolved by the modeller alone.

`decision` per concept: adopt | narrow | split | merge | out of scope | ask.

Pin the resource: when its SHA-256 changes, diff the new version against `concepts.tsv` and revisit the affected rows and mappings.

## 3. Forward engineering (in xd-model)

When a modelling issue touches a concept with a sheet, one of the competing candidates is built from the sheet (its definition, examples, parent reading, decision); the others come from patterns. The tests decide. Fixtures for the issue may come from the sheet's `source_strings`. Edge cases come from xd-provoke, because a resource's examples are the typical ones.

## 4. Mapping (in xd-integrate)

For each own term the chosen model adopts or adapts from the resource, add a SKOS mapping with a note on any departure. Use SKOS, not `owl:equivalentClass`/`rdfs:subClassOf`: an OWL link pulls the resource's hierarchy into the reasoner. SKOS mappings have no logical consequence, so neither `xd verify` nor `xd mutate` checks them; xd-integrate checks that every mapping target exists in the pinned version and every departure has a note.

## Output

The shape of the resource, `concepts.tsv` row count by kind and by `decision`, the branch decisions, and the questions for the resource's authors.
