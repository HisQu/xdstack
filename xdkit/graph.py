"""Load the asserted graph with rdflib and the inferred graph through ROBOT.

The inferred graph is cached under `.xd/cache/` by a hash of every input file and
the reasoner settings, so `xd verify` reasons once per change, not once per test.
"""
from __future__ import annotations

import hashlib
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from rdflib import Graph

from .config import Config


@dataclass
class Reasoned:
    graph: Graph | None
    ok: bool
    message: str


def parse(files: list[Path]) -> Graph:
    g = Graph()
    for f in files:
        g.parse(f, format=_fmt(f))
    return g


def _fmt(f: Path) -> str | None:
    return {".ttl": "turtle", ".owl": "xml", ".rdf": "xml", ".nt": "nt", ".jsonld": "json-ld"}.get(f.suffix)


def asserted(cfg: Config, extra: list[Path] = ()) -> Graph:
    """Ontology modules, alignments and all fixtures, no reasoning and no imports."""
    return parse([*cfg.modules, *cfg.alignments, *cfg.fixtures, *extra])


def tbox(cfg: Config) -> Graph:
    return parse([*cfg.modules, *cfg.alignments])


def _hash(files: list[Path], *settings: str) -> str:
    h = hashlib.sha256()
    for f in files:
        h.update(str(f).encode())
        h.update(f.read_bytes())
    for s in settings:
        h.update(s.encode())
    return h.hexdigest()[:16]


def robot(cfg: Config, inputs: list[Path], out: Path, generators: str | None = None,
          reasoner: str | None = None) -> tuple[bool, str]:
    """Merge `inputs` (with their imports) and reason. Returns (ok, message)."""
    if not shutil.which("robot"):
        raise SystemExit("xd: ROBOT is not on PATH (https://robot.obolibrary.org/)")
    cmd = ["robot"]
    if cfg.catalog:
        cmd += ["--catalog", str(cfg.catalog)]
    cmd += ["merge"]
    for f in inputs:
        cmd += ["--input", str(f)]
    unsat = out.with_suffix(".unsat.txt")
    cmd += ["reason", "--reasoner", reasoner or cfg.reasoner,
            "--axiom-generators", generators or cfg.axiom_generators,
            "--include-indirect", "true", "--dump-unsatisfiable", str(unsat),
            "--output", str(out)]
    p = subprocess.run(cmd, capture_output=True, text=True, cwd=cfg.root)
    if p.returncode == 0:
        return True, ""
    lines = [l for l in (p.stdout + p.stderr).splitlines() if l.strip() and not l.startswith(" - ")]
    msg = "\n".join(lines[-12:])
    if unsat.exists() and unsat.read_text().strip():
        msg += "\nunsatisfiable classes:\n" + unsat.read_text().strip()
    return False, msg


def inferred(cfg: Config, extra: list[Path] = ()) -> Reasoned:
    """Asserted plus inferred axioms (indirect types and subclasses included).

    Fixtures listed in `reason_exclude` (files OWL tools can't parse) skip the
    reasoner and are added to the result afterwards, so queries still see them.
    """
    inputs = [*cfg.modules, *cfg.alignments, *[f for f in cfg.fixtures if f not in cfg.reason_exclude], *extra]
    key = _hash(inputs, cfg.reasoner, cfg.axiom_generators)
    cache = cfg.state_dir / "cache"
    cache.mkdir(parents=True, exist_ok=True)
    out, fail = cache / f"inferred-{key}.owl", cache / f"inferred-{key}.failed"
    if fail.exists():
        return Reasoned(None, False, fail.read_text())
    if not out.exists():
        ok, msg = robot(cfg, inputs, out)
        if not ok:
            fail.write_text(msg)
            return Reasoned(None, False, msg)
    g = Graph()
    g.parse(out, format="xml")
    for f in cfg.reason_exclude:
        g.parse(f, format=_fmt(f))
    return Reasoned(g, True, "")


def consistent_with(cfg: Config, data: list[Path], scratch: Path) -> tuple[bool, str]:
    """Reason over the TBox plus `data` only. Used by error-provocation tests."""
    scratch.mkdir(parents=True, exist_ok=True)
    return robot(cfg, [*cfg.modules, *cfg.alignments, *data], scratch / "provoke.owl",
                 generators="SubClass ClassAssertion")
