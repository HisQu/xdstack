# CQ types and how each is tested

The CQ Manager types questions with Keet & Khan's typology ("On the roles of competency questions in ontology engineering", 2024). Each type checks a different thing, so each gets a different test kind. `xd new <CQ>` picks the default kind from the type.

## SCQ: scoping

*"Welche Pfründentypen werden in den kurialen Briefregistern unterschieden?"* → *Pfarrei, Vikarie, Kanonikat, Propstei, Bistum, Dignität.*

The answer lists kinds of things that must be in scope. Test kind `scope`: map each listed word to the term that denotes **the same** concept.

```yaml
kind: scope
expect:
  terms:
    Pfarrei: rgo:ParishChurchBenefice
    Dignität: null        # gap: nothing in the ontology means this
notes: rgo:Benefice exists but is broader than every listed type.
```

- A broader term is a gap, not a match. Say which broader term exists in `notes`.
- When the answer lists individuals (persons, places), the scope question is about their kind: map the kind, note that the individuals are instance data.
- The test fails on any gap, any undeclared term and any term without a label.

## VCQ: validating

*"Welche Personen arbeiteten an der päpstlichen Kanzlei?"* → *Nikolaus Hertnid, Heinrich Massheim, ...*

The answer is data. Test kind `select`: a SPARQL query plus `expected.tsv`, run over the fixtures.

- The example answer only becomes an expectation for rows the fixtures can contain. If the evidence for the answer is in no fixture, the test is `blocked: needs a fixture with <source>`, and the missing source is named. Adding that source as a fixture is the fix, not weakening the test.
- `match: substring` lets an expected cell carry the historian's words ("St. Gangolf") instead of copying a fixture label. Use it whenever the expectation comes from an example answer.
- `match: contains` for open answers ("u. v. a.", "…", "zahlreiche"): the listed rows must appear, others may.
- `match: exact` when the requirement fixes the whole answer (including "expected empty").

## FCQ: foundational

*"Ist eine Pfründe in BFO als generically dependent continuant zu modellieren?"* → *Ja.*

Test kind `ask` with `reasoning: inferred` and `requires: [alignment]`:

```sparql
ASK { rgo:Benefice rdfs:subClassOf obo:BFO_0000031 }
```

Without an alignment module (`[ontology] alignments` in `xd.toml`) the test is blocked, and the report lists every blocked FCQ, which is the to-do list for the alignment. Record conflicts with the current model in `notes` (e.g. the class is currently a role).

## RCQ: relationship

*"Welche Beziehungsklassen bestehen zwischen einem Pfründenbewerber und seinem Protektor?"*

Test kind `ask` over the TBox: does a property connect the two classes (domain/range, or a restriction)? Ask for the relation the answer names, not for any relation.

## MpCQ: metaproperty

*"Ist die kanonische Inhabilität bei einem Kleriker starr und permanent?"* → *Nein.*

Test kind `metaproperty`:

```yaml
kind: metaproperty
expect:
  class: rgo:CanonicalInhability
  rigidity: anti-rigid
```

The tags themselves live in `ontoclean.ttl` (xd-ontoclean). A question that sounds meta but is about a domain rule (e.g. heritability of benefices) is not an MpCQ: route it to RCQ or a negative test and record the re-routing.

## Questions with no type

Triage them in xd-intake. Most untyped questions in practice are VCQs; questions about the extraction pipeline ("which information was extracted from passage P") are VCQs over the extraction layer.

## Error provocation and negative tests

These come from the modeller, not the requester, and live under `provoke/` (inconsistent) or under `cq/` with `ask: false`:

- `inconsistent`: `data.ttl` that violates a disjointness, a functional property, a cardinality. Passes when the reasoner rejects it.
- negative `ask`: something that must never be entailed, e.g. no `owl:sameAs` between person proxies when identity only goes through identification assertions.
