#!/usr/bin/env python3
"""Antigravity PreToolUse hook that blocks Git signing bypasses locally.

Reads the Antigravity PreToolUse JSON payload from stdin and writes a JSON
decision to stdout. Runs only local Python standard library code; never touches
the network, files, or Git settings.
"""

from __future__ import annotations

import json
from pathlib import Path
import shlex
import sys

SENSITIVE_CONFIG_KEYS = {
    "commit.gpgsign",
    "gpg.format",
    "gpg.ssh.program",
    "gpg.ssh.allowedsignersfile",
    "user.signingkey",
}

SENSITIVE_CONFIG_SECTIONS = {"gpg", "gpg.ssh", "commit"}

TRUTHY_GIT_BOOLS = {"true", "yes", "on", "1"}

SEGMENT_SEPARATORS = {";", "&&", "||", "|", "&", "\n", "(", ")", "{", "}"}

GIT_VALUE_OPTS = {
    "-C",
    "-c",
    "--git-dir",
    "--work-tree",
    "--namespace",
    "--config-env",
    "--super-prefix",
}

REBASE_VALUE_OPTS = {
    "--onto",
    "-s",
    "--strategy",
    "-X",
    "--strategy-option",
    "-x",
    "--exec",
    "-C",
    "--empty",
}

PUSH_VALUE_OPTS = {
    "--repo",
    "--receive-pack",
    "--exec",
    "-o",
    "--push-option",
    "--force-with-lease",
    "--signed",
    "--recurse-submodules",
    "--negotiation-tip",
}

CONFIG_VALUE_OPTS = {
    "-f",
    "--file",
    "--blob",
    "--type",
    "--default",
    "--expiry-date",
}

CONFIG_READ_FLAGS = {
    "--get",
    "--get-all",
    "--get-regexp",
    "--get-urlmatch",
    "--list",
    "-l",
}

CONFIG_MUTATE_FLAGS = {
    "--unset",
    "--unset-all",
    "--add",
    "--replace-all",
    "--remove-section",
    "--rename-section",
}


def split_segments(command: str) -> list[list[str]]:
    """Split a shell command string into token lists per simple command."""
    lexer = shlex.shlex(command, posix=True, punctuation_chars=";&|\n()")
    lexer.whitespace = " \t\r"
    lexer.whitespace_split = True
    try:
        tokens = list(lexer)
    except ValueError:
        # Unbalanced quotes or incomplete shell syntax: fail open rather than
        # inventing a false positive on arbitrary text.
        return []

    segments: list[list[str]] = []
    current: list[str] = []
    for tok in tokens:
        if tok in SEGMENT_SEPARATORS:
            if current:
                segments.append(current)
                current = []
        else:
            current.append(tok)
    if current:
        segments.append(current)
    return segments


def strip_env_prefix(tokens: list[str]) -> list[str]:
    """Drop leading VAR=value assignments, `command`, and `env` wrappers."""
    i = 0
    while i < len(tokens):
        tok = tokens[i]
        if "=" in tok and not tok.startswith("-") and tok.split("=", 1)[0].isidentifier():
            i += 1
            continue
        if tok == "command":
            i += 1
            while i < len(tokens) and tokens[i] in {"-p", "--"}:
                end = tokens[i] == "--"
                i += 1
                if end:
                    break
            continue
        if Path(tok).name == "env":
            i += 1
            while i < len(tokens):
                arg = tokens[i]
                if arg == "--":
                    i += 1
                    break
                if arg in {"-u", "--unset", "-C", "--chdir", "-S", "--split-string"}:
                    i += 2
                    continue
                if arg.startswith("-"):
                    i += 1
                    continue
                if "=" in arg and arg.split("=", 1)[0].isidentifier():
                    i += 1
                    continue
                break
            continue
        break
    return tokens[i:]


def is_pending_branch(name: str) -> bool:
    """True if `name` names a `passport/pending/<branch>` ref."""
    if name.startswith("refs/heads/"):
        name = name[len("refs/heads/") :]
    if not name.startswith("passport/pending/"):
        return False
    suffix = name[len("passport/pending/") :]
    return bool(suffix) and ".." not in suffix


def current_branch(start_dir: Path | None) -> str | None:
    """Read the checked-out branch name from `.git/HEAD` without invoking git."""
    if start_dir is None:
        return None
    cur = start_dir
    try:
        cur = cur.resolve()
    except OSError:
        return None

    git_dir: Path | None = None
    for candidate in (cur, *cur.parents):
        dot_git = candidate / ".git"
        if dot_git.is_dir():
            git_dir = dot_git
            break
        if dot_git.is_file():
            try:
                first = dot_git.read_text(encoding="utf-8").splitlines()[0].strip()
            except (OSError, IndexError):
                return None
            if first.startswith("gitdir:"):
                target = Path(first[len("gitdir:") :].strip())
                git_dir = target if target.is_absolute() else (candidate / target)
                break
    if git_dir is None:
        return None

    try:
        head = (git_dir / "HEAD").read_text(encoding="utf-8").strip()
    except OSError:
        return None
    if head.startswith("ref: refs/heads/"):
        return head[len("ref: refs/heads/") :]
    return None


def check_inline_config(kv: str) -> str | None:
    """Inspect a `git -c key=value` pair."""
    if "=" not in kv:
        return None
    key, val = kv.split("=", 1)
    key_l = key.strip().lower()
    val_l = val.strip().lower()
    if key_l == "commit.gpgsign" and val_l not in TRUTHY_GIT_BOOLS:
        return "Blocked: do not disable commit.gpgsign. Use `laissez git commit --defer` instead."
    if key_l in SENSITIVE_CONFIG_KEYS - {"commit.gpgsign"}:
        return f"Blocked: do not override {key} with -c. Ask the person before changing Git signing settings."
    return None


def inspect_rebase(sub_args: list[str]) -> str | None:
    """Allow `--no-gpg-sign` on `git rebase` only when targeting `passport/pending/*`."""
    if "--no-gpg-sign" not in sub_args:
        return None
    positionals: list[str] = []
    has_root = False
    i = 0
    while i < len(sub_args):
        tok = sub_args[i]
        if tok == "--root":
            has_root = True
            i += 1
            continue
        if tok in REBASE_VALUE_OPTS:
            i += 2
            continue
        if tok.startswith("-"):
            i += 1
            continue
        positionals.append(tok)
        i += 1

    target: str | None = None
    if has_root and len(positionals) >= 1:
        target = positionals[0]
    elif not has_root and len(positionals) >= 2:
        target = positionals[1]

    if target is not None and is_pending_branch(target):
        return None
    return (
        "Blocked: do not pass --no-gpg-sign to git rebase except for Laissez's "
        "recovery command targeting passport/pending/<branch>."
    )


def inspect_push(sub_args: list[str], repo_dir: Path | None) -> str | None:
    """Block pushing unsigned pending stacks or bypassing push hooks."""
    is_delete = False
    all_or_mirror = False
    positionals: list[str] = []
    after_dash = False
    i = 0
    while i < len(sub_args):
        tok = sub_args[i]
        if not after_dash and tok == "--":
            after_dash = True
            i += 1
            continue
        if not after_dash:
            if tok == "--no-verify":
                return (
                    "Blocked: do not pass --no-verify to git push. Sign pending "
                    "commits first with `laissez git sign-pending --phone --squash`."
                )
            if tok in {"-d", "--delete"}:
                is_delete = True
                i += 1
                continue
            if tok in {"--all", "--mirror"}:
                all_or_mirror = True
                i += 1
                continue
            if tok in PUSH_VALUE_OPTS:
                i += 2
                continue
            if tok.startswith("-"):
                i += 1
                continue
        positionals.append(tok)
        i += 1

    if is_delete:
        return None

    branch = current_branch(repo_dir)
    on_pending = branch is not None and is_pending_branch(branch)

    if all_or_mirror and on_pending:
        return (
            "Blocked: do not push a passport/pending/* branch. Ask the person "
            "to sign with `laissez git sign-pending --phone --squash` first."
        )

    # `git push` or `git push <remote>` pushes the current branch.
    if len(positionals) <= 1:
        if on_pending:
            return (
                "Blocked: HEAD is on a passport/pending/* branch. Ask the person "
                "to sign with `laissez git sign-pending --phone --squash` before pushing."
            )
        return None

    # `git push <remote> <refspec>...`
    for refspec in positionals[1:]:
        if refspec.startswith(":"):
            # Remote ref deletion (`:passport/pending/<branch>`).
            continue
        src = refspec.split(":", 1)[0].lstrip("+")
        if "passport/pending/" in refspec:
            return (
                "Blocked: do not push a passport/pending/* branch. Ask the person "
                "to sign with `laissez git sign-pending --phone --squash` first."
            )
        if on_pending and (
            src in {"HEAD", "@"}
            or src.startswith("HEAD~")
            or src.startswith("HEAD^")
        ):
            return (
                "Blocked: HEAD is on a passport/pending/* branch. Ask the person "
                "to sign with `laissez git sign-pending --phone --squash` before pushing."
            )
    return None


def inspect_config(sub_args: list[str]) -> str | None:
    """Allow read-only `git config` queries; block changing signing keys."""
    if any(t in CONFIG_READ_FLAGS for t in sub_args):
        return None

    mutating = any(t in CONFIG_MUTATE_FLAGS for t in sub_args)
    positionals: list[str] = []
    i = 0
    while i < len(sub_args):
        tok = sub_args[i]
        if tok in CONFIG_VALUE_OPTS:
            i += 2
            continue
        if tok.startswith("-"):
            i += 1
            continue
        positionals.append(tok)
        i += 1

    if not positionals:
        return None

    # Modern Git 2.46+ subcommand forms: `git config get/list/set/unset ...`
    first_l = positionals[0].lower()
    if first_l in {"get", "list"}:
        return None
    if first_l in {"set", "unset"}:
        target_keys = [p.lower() for p in positionals[1:2]]
        if any(k in SENSITIVE_CONFIG_KEYS for k in target_keys):
            return "Blocked: do not change Git signing settings. Ask the person before changing local or global Git signing config."
        return None
    if first_l in {"remove-section", "rename-section"}:
        if any(p.lower() in SENSITIVE_CONFIG_SECTIONS for p in positionals[1:]):
            return "Blocked: do not change Git signing settings. Ask the person before changing local or global Git signing config."
        return None

    # Classic `git config [flags] <key> [<value>]`:
    # A single positional arg with no mutating flag is a read (`git config commit.gpgsign`).
    if not mutating and len(positionals) == 1:
        return None

    if first_l in SENSITIVE_CONFIG_KEYS or (
        mutating and first_l in SENSITIVE_CONFIG_SECTIONS
    ):
        return "Blocked: do not change Git signing settings. Ask the person before changing local or global Git signing config."
    return None


def inspect_git_segment(tokens: list[str], cwd: Path | None) -> str | None:
    """Return a denial reason if a single `git` invocation bypasses signing."""
    args = tokens[1:]
    repo_dir = cwd
    subcommand: str | None = None
    sub_idx = -1
    i = 0
    while i < len(args):
        tok = args[i]
        if tok == "--":
            break
        if tok == "-c" and i + 1 < len(args):
            reason = check_inline_config(args[i + 1])
            if reason:
                return reason
            i += 2
            continue
        if tok.startswith("-c") and len(tok) > 2:
            reason = check_inline_config(tok[2:])
            if reason:
                return reason
            i += 1
            continue
        if tok == "-C" and i + 1 < len(args):
            target = Path(args[i + 1])
            repo_dir = target if target.is_absolute() or repo_dir is None else (repo_dir / target)
            i += 2
            continue
        if tok.startswith("-C") and len(tok) > 2:
            target = Path(tok[2:])
            repo_dir = target if target.is_absolute() or repo_dir is None else (repo_dir / target)
            i += 1
            continue
        if tok in GIT_VALUE_OPTS and i + 1 < len(args):
            i += 2
            continue
        if tok.startswith("-"):
            i += 1
            continue
        subcommand = tok
        sub_idx = i
        break

    if subcommand is None:
        return None

    raw_sub_args = args[sub_idx + 1 :]
    before_dash: list[str] = []
    for tok in raw_sub_args:
        if tok == "--":
            break
        before_dash.append(tok)

    if subcommand in {"commit", "merge", "cherry-pick", "revert", "am"}:
        if "--no-gpg-sign" in before_dash:
            return "Blocked: do not pass --no-gpg-sign. Commit unsigned work with `laissez git commit --defer`."
        return None

    if subcommand == "rebase":
        return inspect_rebase(before_dash)

    if subcommand == "push":
        return inspect_push(raw_sub_args, repo_dir)

    if subcommand == "config":
        return inspect_config(before_dash)

    return None


def inspect_command(command: str, cwd: Path | None = None) -> str | None:
    """Return a denial reason if any segment of `command` should be blocked."""
    for seg in split_segments(command):
        cleaned = strip_env_prefix(seg)
        if not cleaned:
            continue
        exe = Path(cleaned[0]).name
        if exe == "git":
            reason = inspect_git_segment(cleaned, cwd)
            if reason:
                return reason
        elif exe in {"laissez", "lz"}:
            args = cleaned[1:]
            if len(args) >= 2 and args[0] == "git" and args[1] == "setup":
                if "--remove" in args:
                    return "Blocked: do not remove Laissez signing setup without the person asking."
                if "--global" in args or "--remote" in args or "--remote-from-repo" in args:
                    return "Blocked: do not change global Git signing settings without the person asking."
    return None


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except Exception:
        print(json.dumps({"decision": "allow"}))
        return 0

    tool_call = payload.get("toolCall") if isinstance(payload, dict) else None
    if not isinstance(tool_call, dict) or tool_call.get("name") != "run_command":
        print(json.dumps({"decision": "allow"}))
        return 0

    args = tool_call.get("args")
    command = args.get("CommandLine") if isinstance(args, dict) else None
    if not isinstance(command, str) or not command.strip():
        print(json.dumps({"decision": "allow"}))
        return 0

    cwd_val = payload.get("cwd")
    cwd = Path(cwd_val) if isinstance(cwd_val, str) and cwd_val else None

    reason = inspect_command(command, cwd)
    if reason:
        print(json.dumps({"decision": "deny", "reason": reason}))
    else:
        print(json.dumps({"decision": "allow"}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
