"""Project configuration: one `xd.toml` at the project root."""
from __future__ import annotations

import glob
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_BUDGET = {"triples": 8, "unions": 1, "optionals": 2, "path_steps": 6}


@dataclass
class Config:
    root: Path
    modules: list[Path]
    catalog: Path | None
    namespaces: list[str]
    alignments: list[Path]
    fixtures: list[Path]
    reason_exclude: set[Path]
    reasoner: str
    axiom_generators: str
    tests_root: Path
    prefixes: dict[str, str]
    budget: dict[str, int]
    label_languages: list[str]
    definition_properties: list[str]
    sources: dict[str, dict]
    raw: dict = field(repr=False, default_factory=dict)

    @property
    def cq_dir(self) -> Path:
        return self.tests_root / "cq"

    @property
    def provoke_dir(self) -> Path:
        return self.tests_root / "provoke"

    @property
    def snapshot(self) -> Path:
        return self.tests_root / "cqs.json"

    @property
    def ontoclean_file(self) -> Path:
        return self.tests_root / "ontoclean.ttl"

    @property
    def state_dir(self) -> Path:
        return self.root / ".xd"

    def own(self, iri: str) -> bool:
        return any(iri.startswith(ns) for ns in self.namespaces)


def find_root(start: Path | None = None) -> Path:
    here = (start or Path.cwd()).resolve()
    for d in [here, *here.parents]:
        if (d / "xd.toml").is_file():
            return d
    raise SystemExit("xd: no xd.toml found here or in any parent directory (run the xd-setup skill first)")


def _paths(root: Path, patterns: list[str]) -> list[Path]:
    out: list[Path] = []
    for p in patterns:
        hits = sorted(glob.glob(str(root / p)))
        if not hits:
            raise SystemExit(f"xd.toml: no file matches {p!r}")
        out += [Path(h) for h in hits]
    return out


def load(root: Path | None = None) -> Config:
    root = find_root(root)
    raw = tomllib.loads((root / "xd.toml").read_text(encoding="utf-8"))
    ont, fix = raw.get("ontology", {}), raw.get("fixtures", {})
    rsn, tests = raw.get("reasoner", {}), raw.get("tests", {})
    qa = raw.get("quality", {})
    return Config(
        root=root,
        modules=_paths(root, ont["modules"]),
        catalog=root / ont["catalog"] if ont.get("catalog") else None,
        namespaces=ont["namespaces"],
        alignments=_paths(root, ont.get("alignments", [])),
        fixtures=_paths(root, fix.get("files", [])),
        reason_exclude=set(_paths(root, fix.get("reason_exclude", []))),
        reasoner=rsn.get("name", "HermiT"),
        axiom_generators=rsn.get("axiom_generators", "SubClass ClassAssertion"),
        tests_root=root / tests.get("root", "tests/xd"),
        prefixes=raw.get("prefixes", {}),
        budget={**DEFAULT_BUDGET, **raw.get("budget", {})},
        label_languages=qa.get("label_languages", ["en"]),
        definition_properties=qa.get("definition_properties", [
            "http://www.w3.org/2004/02/skos/core#definition",
            "http://purl.obolibrary.org/obo/IAO_0000115",
            "http://www.w3.org/2000/01/rdf-schema#comment",
        ]),
        sources=raw.get("sources", {}),
        raw=raw,
    )
