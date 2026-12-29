# Laissez skill for Codex

Lets Codex commit unsigned work with `laissez git commit --defer` so you review once and sign on your phone with `laissez git sign-pending --phone --squash`.

## What is included

- `skills/laissez-commits/SKILL.md`: agent instructions for checking Laissez setup, deferring commits, reporting the signing command, handling signing failures without bypassing, and pairing cloud sessions.
- `skills/laissez-commits/agents/openai.yaml`: Codex UI metadata for the skill.

No hooks, no network calls, and no changes to your global Git settings.

## Install

Install the skill into your Codex skills directory (`$CODEX_HOME/skills`, defaulting to `~/.codex/skills`):

```sh
mkdir -p "${CODEX_HOME:-$HOME/.codex}/skills"
cp -R path/to/codex/skills/laissez-commits "${CODEX_HOME:-$HOME/.codex}/skills/laissez-commits"
```

If you prefer repository-only instructions without changing `$CODEX_HOME`, copy `../INSTRUCTIONS.md` into your repository's `AGENTS.md`.
