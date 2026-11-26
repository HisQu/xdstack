"""Freeze: tampering is reported by `xd verify`, and the PreToolUse hook blocks test edits."""
import json
import subprocess
import sys
from pathlib import Path

from conftest import verify

HOOK = Path(__file__).parent.parent / "hooks" / "freeze_guard.py"
TEST_YAML = "tests/xd/cq/CQ-Z1-select-exact/test.yaml"


def test_edit_while_frozen_is_tampering_and_unfreeze_clears_it(green, xd):
    assert "frozen" in xd(green, "freeze", "on").out
    assert xd(green, "freeze", "status").out.startswith("frozen")
    assert verify(xd, green)[0].code == 0  # nothing changed yet
    (green / TEST_YAML).write_text((green / TEST_YAML).read_text() + "notes: sneaky\n")
    r, rep = verify(xd, green)
    assert r.code == 1 and rep["tampered"] == [TEST_YAML]
    assert TEST_YAML in xd(green, "freeze", "status").out
    assert TEST_YAML in xd(green, "freeze", "off").out  # says what changed
    r, rep = verify(xd, green)
    assert r.code == 0 and rep["tampered"] == []
    assert xd(green, "freeze", "status").out.startswith("not frozen")


def test_added_and_deleted_test_files_count_as_tampering(green, xd):
    xd(green, "freeze", "on")
    (green / "tests/xd/cq/CQ-Z1-select-exact/extra.txt").write_text("x")
    (green / "tests/xd/cq/CQ-Z2-select-contains/expected.tsv").unlink()
    _, rep = verify(xd, green, "--only", "CQ-Z1")
    assert rep["tampered"] == ["tests/xd/cq/CQ-Z1-select-exact/extra.txt",
                               "tests/xd/cq/CQ-Z2-select-contains/expected.tsv"]


def test_ontology_edits_are_not_tampering(green, xd):
    xd(green, "freeze", "on")
    (green / "ontology/zoo.ttl").write_text((green / "ontology/zoo.ttl").read_text() + "\n# new\n")
    assert verify(xd, green)[1]["tampered"] == []


def guard(path, stdin=None, key="file_path"):
    payload = stdin if stdin is not None else json.dumps({"tool_input": {key: str(path)}})
    return subprocess.run([sys.executable, str(HOOK)], input=payload, capture_output=True, text=True)


def test_hook_blocks_test_paths_while_frozen(green, xd):
    xd(green, "freeze", "on")
    r = guard(green / TEST_YAML)
    assert r.returncode == 2 and "frozen" in r.stderr and "xd freeze off" in r.stderr
    assert guard(green / "tests/xd/cq/brand-new/test.yaml").returncode == 2
    assert guard(green / "tests/xd/provoke/x/data.ttl").returncode == 2
    assert guard(green / TEST_YAML, key="notebook_path").returncode == 2


def test_hook_allows_everything_else(green, xd):
    xd(green, "freeze", "on")
    assert guard(green / "ontology/zoo.ttl").returncode == 0
    assert guard(green / "tests/xd/ontoclean.ttl").returncode == 0
    assert guard(green.parent / "outside.txt").returncode == 0           # no xd.toml above it
    assert guard(None, stdin="not json").returncode == 0
    assert guard(None, stdin=json.dumps({"tool_input": {"command": "ls"}})).returncode == 0


def test_hook_allows_test_paths_when_not_frozen(green, xd):
    assert guard(green / TEST_YAML).returncode == 0
    xd(green, "freeze", "on")
    xd(green, "freeze", "off")
    assert guard(green / TEST_YAML).returncode == 0
