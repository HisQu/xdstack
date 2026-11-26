"""OntoClean: tags live in `<tests root>/ontoclean.ttl`; this module checks them.

Tagging is judgment (the xd-ontoclean skill runs a panel for it). Checking is
mechanical: walk every subclass pair of the inferred hierarchy and apply the
Guarino–Welty constraints, plus gUFO's one-kind-per-sortal rule.
"""
from __future__ import annotations

from dataclasses import dataclass

from rdflib import RDFS, RDF, Graph, Namespace, URIRef
from rdflib.namespace import OWL

from .config import Config
from .sparql import compact

XD = Namespace("https://w3id.org/xdstack#")
GUFO = Namespace("http://purl.org/nemo/gufo#")

VALUES = {
    "rigidity": {XD.Rigid: "rigid", XD.AntiRigid: "anti-rigid", XD.SemiRigid: "semi-rigid", XD.NonRigid: "non-rigid"},
    "identity": {XD.SuppliesIdentity: "supplies", XD.CarriesIdentity: "carries", XD.NoIdentity: "none"},
    "unity": {XD.Unity: "unity", XD.AntiUnity: "anti-unity", XD.NoUnity: "none"},
    "dependence": {XD.Dependent: "dependent", XD.Independent: "independent"},
}
STEREOTYPES = {
    GUFO.Kind: {"rigidity": "rigid", "identity": "supplies"},
    GUFO.SubKind: {"rigidity": "rigid", "identity": "carries"},
    GUFO.Role: {"rigidity": "anti-rigid", "identity": "carries", "dependence": "dependent"},
    GUFO.Phase: {"rigidity": "anti-rigid", "identity": "carries", "dependence": "independent"},
    GUFO.Category: {"rigidity": "rigid", "identity": "none"},
    GUFO.RoleMixin: {"rigidity": "anti-rigid", "identity": "none", "dependence": "dependent"},
    GUFO.PhaseMixin: {"rigidity": "anti-rigid", "identity": "none", "dependence": "independent"},
    GUFO.Mixin: {"rigidity": "semi-rigid", "identity": "none"},
}
# (meta-property, value on the superclass, values forbidden on a subclass, rule)
CONSTRAINTS = [
    ("rigidity", {"anti-rigid"}, {"rigid"}, "an anti-rigid class cannot subsume a rigid one"),
    ("identity", {"supplies", "carries"}, {"none"}, "a class carrying identity cannot subsume one without identity"),
    ("unity", {"unity"}, {"anti-unity"}, "a class carrying unity cannot subsume an anti-unity class"),
    ("dependence", {"dependent"}, {"independent"}, "a dependent class cannot subsume an independent one"),
]


@dataclass
class Violation:
    sub: str
    sup: str
    rule: str


def load_tags(cfg: Config, ns: dict | None = None) -> dict[str, dict[str, str]]:
    tags: dict[str, dict[str, str]] = {}
    if not cfg.ontoclean_file.exists():
        return tags
    g = Graph().parse(cfg.ontoclean_file, format="turtle")
    for cls in set(g.subjects()):
        t: dict[str, str] = {}
        for st in g.objects(cls, XD.stereotype):
            t.update(STEREOTYPES.get(st, {}))
        for prop, mapping in VALUES.items():
            for v in g.objects(cls, XD[prop]):
                if v not in mapping:
                    raise SystemExit(f"ontoclean.ttl: {cls} xd:{prop} {v} is not one of {sorted(mapping)}")
                t[prop] = mapping[v]
        if t:
            tags[str(cls)] = t
    return tags


def supers(hier: Graph, cls: URIRef) -> set[URIRef]:
    out = {o for o in hier.transitive_objects(cls, RDFS.subClassOf) if isinstance(o, URIRef)}
    out.discard(cls)
    out.discard(OWL.Thing)
    return out


def check(cfg: Config, hier: Graph, ns: dict) -> tuple[list[Violation], dict]:
    tags = load_tags(cfg, ns)
    own = sorted({s for s in hier.subjects(RDF.type, OWL.Class) if isinstance(s, URIRef) and cfg.own(str(s))})
    violations: list[Violation] = []
    for cls in own:
        mine = tags.get(str(cls), {})
        ups = supers(hier, cls)
        for sup in ups:
            theirs = tags.get(str(sup), {})
            for prop, on_super, forbidden, rule in CONSTRAINTS:
                if theirs.get(prop) in on_super and mine.get(prop) in forbidden:
                    violations.append(Violation(compact(cls, ns), compact(sup, ns), rule))
        kinds = sorted(compact(c, ns) for c in ups | {cls} if tags.get(str(c), {}).get("identity") == "supplies")
        if len(kinds) > 1:
            violations.append(Violation(compact(cls, ns), ", ".join(kinds),
                                        "a class inherits identity from more than one kind (incompatible identity criteria)"))
    tagged = [c for c in own if str(c) in tags]
    stats = {"classes": len(own), "tagged": len(tagged),
             "untagged": [compact(c, ns) for c in own if str(c) not in tags]}
    return violations, stats


TAG_IRI = {prop: {v: k for k, v in mapping.items()} for prop, mapping in VALUES.items()}
COMPARED = ("rigidity", "identity", "dependence")


def read_tagger(path) -> dict[str, dict[str, str]]:
    import csv
    with open(path, encoding="utf-8", newline="") as fh:
        return {r["class"].strip(): {k: (v or "").strip() for k, v in r.items()} for r in csv.DictReader(fh, delimiter="\t")}


def merge(cfg: Config, a_path, b_path, a_name: str, b_name: str, ns: dict,
          hier: Graph | None = None, a2=None, b2=None) -> tuple[int, list[str]]:
    """Write the tags both taggers agree on to ontoclean.ttl; return the disagreements.

    Agreement means equal rigidity, identity and dependence. Unity and the
    stereotype are written only when both taggers gave the same value. Existing
    tags in ontoclean.ttl are kept: a human decision outranks the panel.

    One disagreement is settled by definition, not by vote: when both taggers
    say a class has identity but split between "supplies" and "carries", the
    hierarchy decides. A class under a superclass both taggers credit with
    identity carries it; a class with no such superclass supplies its own.
    """
    from rdflib import Literal
    from .sparql import expand
    a, b = read_tagger(a_path), read_tagger(b_path)
    for tags, overlay in ((a, a2), (b, b2)):  # reconciliation rounds replace whole rows
        if overlay:
            tags.update(read_tagger(overlay))
    g = Graph()
    if cfg.ontoclean_file.exists():
        g.parse(cfg.ontoclean_file, format="turtle")
    g.bind("xd", XD)
    g.bind("gufo", GUFO)
    for p, base in ns.items():
        g.bind(p, base)
    agreed, disputes = 0, []
    has_identity = {c for c in a.keys() & b.keys()
                    if a[c].get("identity") in ("supplies", "carries") and b[c].get("identity") in ("supplies", "carries")}
    for cls in sorted(a.keys() & b.keys()):
        iri = URIRef(expand(cls, ns))
        if (iri, None, None) in g:
            continue
        ta, tb = dict(a[cls]), dict(b[cls])
        if cls in has_identity and ta["identity"] != tb["identity"] and hier is not None:
            ups = {compact(u, ns) for u in supers(hier, iri)}
            ta["identity"] = tb["identity"] = "carries" if ups & has_identity else "supplies"
            ta["evidence"] += " [identity settled by hierarchy rule]"
        diff = [k for k in COMPARED if ta.get(k) != tb.get(k)]
        if diff:
            disputes.append(f"### {cls}\n" + "\n".join(
                f"- {k}: {a_name} says **{ta.get(k) or '-'}**, {b_name} says **{tb.get(k) or '-'}**" for k in diff)
                + f"\n- {a_name}: {ta.get('evidence', '')}\n- {b_name}: {tb.get('evidence', '')}\n")
            continue
        for prop in (*COMPARED, "unity"):
            v = ta.get(prop)
            if v and v == tb.get(prop) and not (prop == "unity" and v == "none"):
                if v not in TAG_IRI[prop]:
                    raise SystemExit(f"{cls}: {prop} value {v!r} is not one of {sorted(TAG_IRI[prop])}")
                g.add((iri, XD[prop], TAG_IRI[prop][v]))
        if ta.get("stereotype") and ta.get("stereotype") == tb.get("stereotype"):
            g.add((iri, XD.stereotype, GUFO[ta["stereotype"].split(":")[-1]]))
        g.add((iri, XD.tagRationale, Literal(f"{a_name}: {ta.get('evidence', '')} | {b_name}: {tb.get('evidence', '')}", lang="en")))
        g.add((iri, XD.taggedBy, Literal(f"panel: {a_name} + {b_name}, agreed")))
        agreed += 1
    cfg.ontoclean_file.parent.mkdir(parents=True, exist_ok=True)
    g.serialize(cfg.ontoclean_file, format="turtle")
    return agreed, disputes
