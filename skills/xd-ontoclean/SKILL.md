---
name: xd-ontoclean
description: "Apply OntoClean to an OWL ontology: tag classes with rigidity, identity, unity and dependence (or gUFO stereotypes) through two independent taggers that must give counterexamples, resolve disagreements with the human, and check the Guarino–Welty constraints mechanically over the inferred hierarchy. Use for /xd-ontoclean, 'OntoClean this', 'is X rigid', MpCQs, or after new classes are added."
---

# OntoClean

Checking OntoClean constraints is mechanical, and `xd verify` does it on every run. Assigning the meta-properties is judgment, and a single model alone gets it wrong often enough to matter. So two independent taggers tag, disagreements go to a human, and every tag carries its evidence.

## The tag file

`<tests root>/ontoclean.ttl`:

```turtle
@prefix xd: <https://w3id.org/xdstack#> .
@prefix gufo: <http://purl.org/nemo/gufo#> .

rgo:Benefice
    xd:stereotype gufo:Role ;                       # expands to anti-rigid, carries identity, dependent
    xd:rigidity xd:AntiRigid ;                      # explicit tags override the stereotype
    xd:tagRationale "A benefice exists before and after any holder; ..."@en ;
    xd:counterexample "RG III 01482: the treasurership of St Gangolf persists through the vacancy per obitum"@en ;
    xd:taggedBy "panel: opus + sonnet, agreed" .
```

Values: `xd:rigidity` Rigid | AntiRigid | SemiRigid | NonRigid; `xd:identity` SuppliesIdentity (+O) | CarriesIdentity (+I) | NoIdentity (−I); `xd:unity` Unity | AntiUnity | NoUnity; `xd:dependence` Dependent | Independent. Stereotypes: gufo:Kind, SubKind, Role, Phase, Category, RoleMixin, PhaseMixin, Mixin.

## What gets tagged: the thing, not the record

Read each class's definition and decide what its instances are. In a source-based ontology many classes are information objects (a mention, an attestation, a factoid, a proxy as attested in one source). Tag what the instance is: an attestation is rigid as an attestation even when it attests a role. Tagging the referent's meta-properties onto the record class is the most common mistake; put this rule in every tagger brief.

## 1. Tag with two independent taggers

Run two fresh subagents one after the other, on different models, each given only: the class list with labels and definitions, the module files, this skill's tag vocabulary, the information-object rule, and the fixtures for counterexamples. Neither sees the other's tags. For every class each tagger returns the four meta-properties (or a stereotype), and for every "anti-rigid", "non-rigid", "no identity" or "dependent" a concrete counterexample sentence, preferably from the fixtures or source texts ("a petitioner stops being a petitioner when the supplication is granted but goes on existing").

## 2. Merge

Each tagger writes a TSV with the header `class rigidity identity unity dependence stereotype evidence`. Then:

```bash
xd tags tagger_A.tsv tagger_B.tsv --a-name sonnet --b-name haiku --disputes ontoclean-disputes.md
```

- Both agree → `xd tags` writes the tag with both rationales, `xd:taggedBy "panel: <models>, agreed"`.
- Both credit the class with identity but split "supplies" vs "carries" → settled by definition, not vote: under a superclass with identity the class carries it, otherwise it supplies its own. `xd tags` applies this rule and says so in the rationale.
- Other disagreements → one reconciliation round. Each tagger, in a fresh subagent, sees only the disputed classes with both values and both evidence sentences, and keeps or changes each value (`kept:`/`changed:` in the evidence). Re-merge with `--a2`/`--b2`. A tagger that changes almost everything, or nothing, was not reading the other side: say so.
- Still disputed after that → do not pick. The disputes file is the question list for the human: class, definition, each side's value and counterexample. Leave the class untagged until answered.

**Calibrate the taggers.** A weak model as a tagger turns the disputes file into noise. Before trusting a new pairing on a big ontology, tag ten classes with known answers (Guarino and Welty's own examples: Person, Student, Food, Apple, Red, Organization) and drop a tagger that misses the information-object rule or tags every subclass as supplying identity.
- An MpCQ answer from a requester outranks both taggers: tag accordingly and cite the CQ.

## 3. Check

```bash
xd verify
```

The OntoClean section lists every violation over the inferred hierarchy:

- an anti-rigid class subsumes a rigid one (e.g. Student ⊑ Person is fine; Person ⊑ Student is not)
- a class carrying identity subsumes one without identity
- a class with unity subsumes an anti-unity class
- a dependent class subsumes an independent one
- a class inherits identity from more than one kind (incompatible identity criteria)

## 4. Resolve each violation

A violation is never fixed by retagging until it disappears. For each, decide with evidence which of three things is wrong:

1. **The subsumption.** Usually: a role or phase modelled as a superclass of a kind. Fix the hierarchy (often: make the role a separate class related to the kind, not above it). This is a model change: run it through xd-model if more than one test is affected.
2. **A tag.** A tagger's counterexample doesn't hold. Correct the tag and record why.
3. **The class is two classes.** Its definition mixes a kind and a role (e.g. "benefice" as both the ecclesiastical office and its holding). Split it.

Record the decision in the design log and as `xd:tagRationale`.

## Output

Tag coverage (tagged / own classes), violations before and after, the decisions, and the disagreement questions for the human.
