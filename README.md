# Laissez coding-agent plugin

Your agents work all night, and you approve once on your phone. Require Gatekeeper's check in GitHub, and unsigned commits can't merge.

This repository contains one shared set of agent instructions ([INSTRUCTIONS.md](INSTRUCTIONS.md)) and thin packaging for Claude Code, Codex, Antigravity, and Cursor. It instructs coding agents to commit with `laissez git commit --defer`, report the exact signing command (`laissez git sign-pending --phone --squash`), never push unsigned commits, and never bypass or alter signing settings.

No hook runs downloaded code, and nothing changes your global Git or agent settings unless you ask.

## Layout and status

| Tool | Directory | Packaging format | Status |
|---|---|---|---|
| Shared source | `INSTRUCTIONS.md` | Plain Markdown (single source of truth) | Verified against the `laissez` CLI |
| Claude Code | `claude-code/` | `.claude-plugin/plugin.json` + `skills/laissez-commits/SKILL.md` | Verified with `claude plugin validate --strict` |
| Codex | `codex/` | `skills/laissez-commits/SKILL.md` + `agents/openai.yaml` | Verified against Codex's `skill-creator` format |
| Antigravity | `antigravity/` | `plugin.json` + `rules/AGENTS.md` + `skills/laissez-commits/SKILL.md` + local `hooks.json` | Verified with `agy plugin validate --strict` |
| Cursor | `cursor/` | Plain Markdown `laissez-commits.md` | **Unverified** (manual Markdown only; verify your Cursor version's rule format before adding frontmatter) |

After editing `INSTRUCTIONS.md`, regenerate the packaged files and verify parity:

```sh
python3 sync.py
python3 sync.py --check
```

## Prerequisites

1. A Laissez organization (hosted plans are $10 per member a month after a 14-day trial). See `https://laissez.iqlusion.io/docs/quickstart-hosted/`.
2. The `laissez` CLI installed on your computer and enrolled with your organization, with your phone added. Check with `laissez ready`.
3. For GitHub pull request enforcement, install Gatekeeper (`https://laissez.iqlusion.io/docs/github-gatekeeper/`) and mark its check as required in GitHub branch protection or rulesets. Gatekeeper blocks nothing until its check is required in GitHub.
4. **Enforcing phone-only signing on hosted organizations:** organizations created from 2026-12-22 have **Computer git signing** turned on by default. While it is on, a member's first computer signs with its own key without a phone (where that key needs no biometric, a local agent can sign too), and the generated `.github/laissez.toml` sets `allow_device_key = true`. To require phone-signed commits only, do both:
   - Have an owner turn **Computer git signing** off under **Features** (`/manage/rules#features`) while keeping **Phone git signing** on. Turning it off stops new computer signing certificates; certificates already issued remain valid for commits dated within their window unless the device is revoked.
   - Ensure the repository's `.github/laissez.toml` does not set `allow_device_key = true`.

## Install

```sh
git clone https://github.com/iqlusioninc/laissez-plugins
```

Then choose your tool below. In these commands, `path/to` is the folder you cloned. All repository-scoped options leave your global Git and agent settings untouched.

### Claude Code

Install it from this repository's marketplace. In Claude Code (2.1.275 or later):

```
/plugin install laissez --marketplace iqlusioninc/laissez-plugins
```

Or try it for one session with no configuration changes:

```sh
claude --plugin-dir path/to/claude-code
```

Or add the skill to one repository:

```sh
mkdir -p .claude/skills
cp -R path/to/claude-code/skills/laissez-commits .claude/skills/laissez-commits
```

### Codex

Repository-only (no change to `$CODEX_HOME`): copy `INSTRUCTIONS.md` into your repository's `AGENTS.md`.

Or install as a Codex skill in `$CODEX_HOME/skills` (defaults to `~/.codex/skills`):

```sh
mkdir -p "${CODEX_HOME:-$HOME/.codex}/skills"
cp -R path/to/codex/skills/laissez-commits "${CODEX_HOME:-$HOME/.codex}/skills/laissez-commits"
```

### Antigravity

Repository-only (no change to `~/.gemini/config`):

```sh
mkdir -p .agents/plugins
cp -R path/to/antigravity .agents/plugins/laissez
```

Or install into your user profile with the Antigravity CLI:

```sh
agy plugin install path/to/antigravity
```

The Antigravity package includes a local-only `PreToolUse` hook (`antigravity/scripts/guard-git.py`, Python 3 standard library only, no network calls) that runs from the plugin directory (`hooks.json` working directory) and blocks `--no-gpg-sign` (except Laissez's `passport/pending/*` rebase recovery command), `-c commit.gpgsign=false/off/no/0`, pushing `passport/pending/*` or `--no-verify`, and unrequested signing-config changes while allowing `laissez git commit --defer`.

### Cursor (unverified)

Cursor-specific packaging is not verified. Copy `cursor/laissez-commits.md` into your repository's instructions file, or wrap it with Cursor's rule frontmatter after verifying the format against your installed Cursor version.

## Two-minute trial in a throwaway repository

This trial never modifies your global Git config or existing repositories.

1. Confirm Laissez is ready on your computer:
   ```sh
   laissez ready
   ```
   To test phone signing before creating any repository, you can also run `laissez git test-commit --ca https://<your-org-address> --phone`.

2. Create a throwaway repository, configure phone signing locally, and make one initial commit (`laissez git commit --defer` builds on an existing commit):
   ```sh
   mkdir /tmp/laissez-agent-trial && cd /tmp/laissez-agent-trial
   git init -b main
   printf 'start\n' > notes.txt
   git add notes.txt
   laissez git setup --ca https://<your-org-address> --phone
   git commit -m "Initial signed commit"
   ```
   Approve the initial commit on your phone.

3. Start your coding agent inside `/tmp/laissez-agent-trial` with the plugin loaded (for example `claude --plugin-dir path/to/claude-code`, or copy `antigravity/` to `.agents/plugins/laissez`).

4. Ask the agent to make two small edits to `notes.txt` and commit each edit.
   - Check that the agent deferred both commits:
     ```sh
     git branch --show-current
     laissez git pending
     git log --oneline main
     ```
     You should see `passport/pending/main` checked out, two commits listed by `laissez git pending`, and `main` still at the single initial commit.

5. Review the pending changes and sign the whole stack with one phone approval:
   ```sh
   git diff main..passport/pending/main
   laissez git sign-pending --phone --squash
   ```
   Approve once on your phone.

6. Confirm `main` moved to one signed commit and clean up:
   ```sh
   git log --show-signature -n 2 main
   rm -rf /tmp/laissez-agent-trial
   ```

## Contributing

We maintain these files alongside the `laissez` CLI, so each command is checked against the real program, and copy each release here. Issues and pull requests are welcome; we carry accepted changes over by hand.

## License

[Apache-2.0](LICENSE). This covers the files in this repository only, not the Laissez apps, CLI or service.
