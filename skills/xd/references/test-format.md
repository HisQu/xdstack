# Test directory format

```
<tests root>/            # [tests] root in xd.toml
  cqs.json               # snapshot written by `xd pull`; never edit by hand
  ontoclean.ttl          # OntoClean tags (xd-ontoclean)
  design-log.tsv         # one row per decision: date, what, why, evidence
  cq/<test id>/
    test.yaml
    query.rq             # select and ask kinds
    expected.tsv         # select kind
  provoke/<test id>/
    test.yaml            # kind: inconsistent
    data.ttl
```

## test.yaml

```yaml
cq: RG-C.2                 # snapshot id; omit for provoke tests that answer no CQ
question: ...              # copied for readers
kind: select               # select | ask | scope | metaproperty | inconsistent
reasoning: asserted        # asserted (fixtures as written) | inferred (after ROBOT reasoning)
status: active             # active | blocked
blocked: ""                # why, when blocked
requires: []               # [alignment]: blocked until xd.toml lists an alignment module
provenance: ...            # where the expectation comes from: exampleAnswer, source text, catalog line
notes: ...                 # what a modeller must know
budget: {triples: 8}       # override the query-shape budget for this test
data: [data.ttl]           # inconsistent kind: files added to the TBox
expect:
  rows: expected.tsv       # select: file or an inline list of {var: value}
  match: exact             # exact | contains | substring
  normalize: casefold      # optional, for exact/contains
  ask: true                # ask kind
  terms: {word: rgo:Term}  # scope kind; null = gap
  class: rgo:X             # metaproperty kind, plus rigidity/identity/unity/dependence
  inconsistent: true       # inconsistent kind
```

## expected.tsv

Tab-separated, first row = the projected variables to compare (the query may project more). Lines starting with `#` are comments. IRIs are written compact with the prefixes from `xd.toml` (`rgi:Actor_Anna`) or in angle brackets; literals as their plain text. A header with no rows means "expected empty".

## Query-shape budget

`xd verify` measures every query: triple patterns, UNIONs, OPTIONALs, property-path steps. Over the budget (`[budget]` in `xd.toml`, defaults 8/1/2/6) is reported, not failed: a CQ that needs a big query usually means the model doesn't fit the question. Raise a test's budget only with a note saying why the question is inherently complex.

## Ids

Test directory names are test ids. One CQ may have several tests (`CQ-H1`, `CQ-H1-every-act-typed`); each names its CQ in `cq:`. The report rolls tests up to their CQ, worst status first.
