#!/usr/bin/env python3
"""Table-driven tests for the Antigravity PreToolUse git-guard hook."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parent / "antigravity/scripts/guard-git.py"


def run_hook(payload: str) -> dict:
    proc = subprocess.run(
        [sys.executable, str(SCRIPT)],
        input=payload,
        text=True,
        capture_output=True,
        check=True,
    )
    return json.loads(proc.stdout)


def cmd_payload(
    command: str,
    tool: str = "run_command",
    cwd: str | None = None,
) -> str:
    body: dict = {"toolCall": {"name": tool, "args": {"CommandLine": command}}}
    if cwd is not None:
        body["cwd"] = cwd
    return json.dumps(body)


def make_fake_repo(root: Path, branch: str) -> Path:
    """Create a minimal .git/HEAD without needing git on PATH."""
    repo = root / branch.replace("/", "_")
    (repo / ".git").mkdir(parents=True)
    (repo / ".git/HEAD").write_text(f"ref: refs/heads/{branch}\n", encoding="utf-8")
    return repo


class GuardGitTests(unittest.TestCase):
    def test_command_decisions_table(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            pending_repo = make_fake_repo(tmp_path, "passport/pending/main")
            normal_repo = make_fake_repo(tmp_path, "feature/signed")

            # (label, command, cwd, expected decision)
            cases: list[tuple[str, str, str | None, str]] = [
                # Allowed normal & Laissez workflows
                ("laissez defer commit", "laissez git commit --defer -m 'Add feature'", None, "allow"),
                ("laissez pending", "laissez git pending --json", None, "allow"),
                ("laissez ready", "laissez ready", None, "allow"),
                ("laissez per-repo phone setup", "laissez git setup --ca https://org.example --phone", None, "allow"),
                ("commit message mentioning bypass", "git commit -m 'Never pass --no-gpg-sign or commit.gpgsign=false'", None, "allow"),
                ("multiline quoted commit message", "git commit -m 'line 1\n--no-gpg-sign'", None, "allow"),
                ("grep for bypass string", "grep -rn '--no-gpg-sign' docs/", None, "allow"),
                ("read git signing config via --get", "git config --get gpg.ssh.program", None, "allow"),
                ("read git config positional only", "git config commit.gpgsign", None, "allow"),
                ("read git config --local positional only", "git config --local commit.gpgsign", None, "allow"),
                ("read git config get subcommand", "git config get commit.gpgsign", None, "allow"),
                ("normal push of signed branch", "git push origin feature/signed", str(normal_repo), "allow"),
                ("push HEAD on signed branch", "git push -u origin HEAD", str(normal_repo), "allow"),
                ("newline-separated push then echo --no-verify", "git push origin feat\necho --no-verify", str(normal_repo), "allow"),
                ("delete remote pending branch via colon refspec", "git push origin :passport/pending/main", str(normal_repo), "allow"),
                ("delete remote pending branch via full refspec", "git push origin :refs/heads/passport/pending/main", str(normal_repo), "allow"),
                ("delete remote pending branch via --delete", "git push origin --delete passport/pending/main", str(normal_repo), "allow"),
                ("delete remote pending branch via -d", "git push origin -d passport/pending/main", str(normal_repo), "allow"),
                ("Laissez recovery rebase onto moved branch", "git rebase --no-gpg-sign --onto main abc1234 passport/pending/main", None, "allow"),
                ("Laissez recovery rebase with --rebase-merges", "git rebase --no-gpg-sign --rebase-merges --onto feat/x abc1234 passport/pending/feat/x", None, "allow"),
                ("chained safe commands", "git add file.txt && laissez git commit --defer -m 'Work'", None, "allow"),
                # Blocked signing bypasses & unsigned pushes
                ("commit --no-gpg-sign", "git commit --no-gpg-sign -m 'skip'", None, "deny"),
                ("newline-separated bypass", "git status\ngit commit --no-gpg-sign -m 'skip'", None, "deny"),
                ("subshell bypass", "(git commit --no-gpg-sign -m 'skip')", None, "deny"),
                ("brace group bypass", "{ git commit --no-gpg-sign -m 'skip'; }", None, "deny"),
                ("env wrapper bypass", "env git commit --no-gpg-sign -m 'skip'", None, "deny"),
                ("env flags + var wrapper bypass", "/usr/bin/env -u FOO BAR=1 git commit --no-gpg-sign -m 'skip'", None, "deny"),
                ("rebase --no-gpg-sign on normal branch", "git rebase --no-gpg-sign origin/main", None, "deny"),
                ("rebase --no-gpg-sign targeting non-pending branch", "git rebase --no-gpg-sign --onto main abc1234 feature/x", None, "deny"),
                ("inline -c commit.gpgsign=false", "git -c commit.gpgsign=false commit -m 'skip'", None, "deny"),
                ("inline -c commit.gpgsign=off", "git -c commit.gpgsign=off commit -m 'skip'", None, "deny"),
                ("attached -ccommit.gpgsign=false", "git -ccommit.gpgsign=false commit -m 'skip'", None, "deny"),
                ("inline -c gpg.ssh.program override", "git -c gpg.ssh.program=/bin/true commit -m 'skip'", None, "deny"),
                ("env prefix before bypass", "GIT_AUTHOR_NAME=Bot git commit --no-gpg-sign -m 'x'", None, "deny"),
                ("chained bypass after safe cmd", "git status && git commit --no-gpg-sign -m 'x'", None, "deny"),
                ("push pending branch explicitly", "git push origin passport/pending/main", None, "deny"),
                ("push pending refspec", "git push origin HEAD:refs/heads/passport/pending/feat", None, "deny"),
                ("push -u origin HEAD from pending branch", "git push -u origin HEAD", str(pending_repo), "deny"),
                ("push bare from pending branch", "git push", str(pending_repo), "deny"),
                ("push origin implicit from pending branch", "git push origin", str(pending_repo), "deny"),
                ("push -C pending_repo HEAD from elsewhere", f"git -C {pending_repo} push -u origin HEAD", str(normal_repo), "deny"),
                ("push --no-verify", "git push --no-verify origin main", str(normal_repo), "deny"),
                ("disable signing in git config", "git config commit.gpgsign false", None, "deny"),
                ("git config set commit.gpgsign false", "git config set commit.gpgsign false", None, "deny"),
                ("git config unset commit.gpgsign", "git config unset commit.gpgsign", None, "deny"),
                ("change global signing program", "git config --global gpg.ssh.program /bin/true", None, "deny"),
                ("remove laissez git setup", "laissez git setup --ca https://org.example --remove", None, "deny"),
                ("global laissez git setup", "laissez git setup --ca https://org.example --global", None, "deny"),
                ("remote laissez git setup", "laissez git setup --ca https://org.example --remote 'https://github.com/acme/**'", None, "deny"),
                ("remote-from-repo laissez git setup", "laissez git setup --ca https://org.example --remote-from-repo", None, "deny"),
            ]
            for label, command, cwd, expected in cases:
                with self.subTest(label=label, command=command):
                    out = run_hook(cmd_payload(command, cwd=cwd))
                    self.assertEqual(out["decision"], expected, f"{label}: {out}")
                    if expected == "deny":
                        self.assertTrue(out.get("reason"), f"{label}: missing reason")

    def test_untrusted_or_other_tool_input_fails_open(self) -> None:
        for label, raw in [
            ("malformed json", "{not json"),
            ("empty stdin", ""),
            ("other tool", cmd_payload("git commit --no-gpg-sign", tool="read_file")),
            ("unclosed quote", cmd_payload("git commit -m 'unclosed")),
        ]:
            with self.subTest(label=label):
                out = run_hook(raw)
                self.assertEqual(out["decision"], "allow", f"{label}: {out}")


if __name__ == "__main__":
    unittest.main()
