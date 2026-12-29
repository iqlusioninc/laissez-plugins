# Laissez plugin for Antigravity

Lets Antigravity commit unsigned work with `laissez git commit --defer` so you review once and sign on your phone with `laissez git sign-pending --phone --squash`.

## What is included

- `plugin.json`: Antigravity plugin manifest.
- `rules/AGENTS.md`: short always-on rule pointing the agent to `laissez-commits`.
- `skills/laissez-commits/SKILL.md`: full instructions synced from `../INSTRUCTIONS.md`.
- `hooks.json` and `scripts/guard-git.py`: local-only `PreToolUse` hook (Python 3 standard library only, no network calls or downloaded code) that blocks `git ... --no-gpg-sign`, `git -c commit.gpgsign=false`, `git push` of `passport/pending/*` or `--no-verify`, and unrequested signing-config changes while allowing `laissez git commit --defer`.

## Install

Install into a single repository (no global changes):

```sh
mkdir -p .agents/plugins
cp -R path/to/antigravity .agents/plugins/laissez
```

Or install for your user profile with the Antigravity CLI:

```sh
agy plugin install path/to/antigravity
```
