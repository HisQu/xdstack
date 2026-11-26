"""Shared helpers. Every test that writes works on a copy of tests/fixtures/toy in tmp_path."""
from __future__ import annotations

import json
import shutil
from collections import namedtuple
from pathlib import Path

import pytest
import yaml

from xdkit import cli

TOY = Path(__file__).parent / "fixtures" / "toy"
Run = namedtuple("Run", "code out err")


@pytest.fixture
def toy(tmp_path) -> Path:
    """A writable copy of the toy project. It has exactly one failing test (CQ-Z7-scope-gap)."""
    dst = tmp_path / "toy"
    shutil.copytree(TOY, dst, ignore=shutil.ignore_patterns(".xd"))
    return dst


@pytest.fixture
def green(toy) -> Path:
    """The toy project without its deliberately failing test: `xd verify` exits 0."""
    shutil.rmtree(toy / "tests/xd/cq/CQ-Z7-scope-gap")
    return toy


@pytest.fixture
def xd(capsys):
    """xd(project, *args) -> Run(code, out, err), through the real CLI entry point."""
    def run(project, *args) -> Run:
        capsys.readouterr()
        try:
            code = cli.main(["-C", str(project), *args])
        except SystemExit as e:  # xd reports usage and config errors by exiting
            code = e.code if isinstance(e.code, int) else 1
            if isinstance(e.code, str):
                print(e.code, file=__import__("sys").stderr)
        out, err = capsys.readouterr()
        return Run(code, out, err)
    return run


def verify(xd, project, *args) -> tuple[Run, dict]:
    r = xd(project, "verify", "--no-reason", "--json", *args)
    return r, json.loads(r.out)


def statuses(rep: dict) -> dict[str, str]:
    return {t["id"]: t["status"] for t in rep["tests"]}


def add_test(project: Path, name: str, spec: dict, query: str | None = None,
             expected: str | None = None, folder: str = "cq") -> Path:
    d = project / "tests/xd" / folder / name
    d.mkdir(parents=True)
    (d / "test.yaml").write_text(yaml.safe_dump(spec, sort_keys=False), encoding="utf-8")
    if query is not None:
        (d / "query.rq").write_text(query, encoding="utf-8")
    if expected is not None:
        (d / "expected.tsv").write_text(expected, encoding="utf-8")
    return d


def append(project: Path, rel: str, text: str) -> None:
    with (project / rel).open("a", encoding="utf-8") as fh:
        fh.write("\n" + text + "\n")


def write_tags(project: Path, body: str) -> None:
    (project / "tests/xd/ontoclean.ttl").write_text(
        "@prefix xd: <https://w3id.org/xdstack#> .\n@prefix gufo: <http://purl.org/nemo/gufo#> .\n"
        "@prefix zoo: <https://example.org/zoo#> .\n" + body, encoding="utf-8")


PFX = ("PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>\n"
       "PREFIX zoo: <https://example.org/zoo#>\nPREFIX zd: <https://example.org/zoo/data#>\n")
