#!/usr/bin/env python3
"""Render or check thin tool packages from INSTRUCTIONS.md (single source)."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "INSTRUCTIONS.md"

CLAUDE_SKILL_FRONTMATTER = """---
name: laissez-commits
description: Commit work with laissez git commit --defer so a person reviews and approves once on their phone, handle signing failures without bypassing, and pair cloud coding sessions.
---

"""

CODEX_SKILL_FRONTMATTER = """---
name: laissez-commits
description: Commit work with laissez git commit --defer so a person reviews and approves once on their phone, handle signing failures without bypassing, and pair cloud coding sessions.
metadata:
  short-description: Defer agent commits for human phone signing
---

"""

ANTIGRAVITY_SKILL_FRONTMATTER = """---
name: laissez-commits
description: >-
  Commit work with laissez git commit --defer so a person reviews and approves
  once on their phone, handle signing failures without bypassing, and pair
  cloud coding sessions.
---

"""

TARGETS: list[tuple[Path, str]] = [
    (ROOT / "claude-code/skills/laissez-commits/SKILL.md", CLAUDE_SKILL_FRONTMATTER),
    (ROOT / "codex/skills/laissez-commits/SKILL.md", CODEX_SKILL_FRONTMATTER),
    (ROOT / "antigravity/skills/laissez-commits/SKILL.md", ANTIGRAVITY_SKILL_FRONTMATTER),
    (ROOT / "cursor/laissez-commits.md", ""),
]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="Exit non-zero if any packaged file differs from INSTRUCTIONS.md.",
    )
    args = parser.parse_args()

    body = SOURCE.read_text(encoding="utf-8")
    out_of_sync: list[Path] = []

    for path, prefix in TARGETS:
        expected = prefix + body
        if args.check:
            current = path.read_text(encoding="utf-8") if path.exists() else None
            if current != expected:
                out_of_sync.append(path)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(expected, encoding="utf-8")

    if args.check:
        if out_of_sync:
            for path in out_of_sync:
                print(f"out of sync: {path.relative_to(ROOT)}", file=sys.stderr)
            print("Run: python3 sync.py", file=sys.stderr)
            return 1
        print(f"All {len(TARGETS)} packaged instruction files match INSTRUCTIONS.md.")
    else:
        print(f"Synced {len(TARGETS)} packaged instruction files from INSTRUCTIONS.md.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
