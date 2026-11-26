"""PreToolUse guard: while `xd freeze on` is active, block edits to CQ and provocation tests.

Exit code 2 blocks the tool call and shows stderr to the agent. Edits through the
shell are not covered; `xd verify` reports any test file changed while frozen.
"""
import json
import sys
import tomllib
from pathlib import Path


def main() -> int:
    try:
        event = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0
    raw = (event.get("tool_input") or {}).get("file_path") or (event.get("tool_input") or {}).get("notebook_path")
    if not raw:
        return 0
    path = Path(raw).resolve()
    for root in path.parents:
        if (root / "xd.toml").is_file():
            break
    else:
        return 0
    if not (root / ".xd" / "frozen.json").is_file():
        return 0
    tests = root / tomllib.loads((root / "xd.toml").read_text()).get("tests", {}).get("root", "tests/xd")
    for guarded in (tests / "cq", tests / "provoke"):
        if guarded == path or guarded in path.parents:
            print(f"xd: tests are frozen while the model changes; {path.relative_to(root)} is a test. "
                  "If the requirement itself was wrong, run `xd freeze off`, change the test, and add a "
                  "design-log row saying why (xd log).", file=sys.stderr)
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
