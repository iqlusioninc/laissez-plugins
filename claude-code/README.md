# Laissez plugin for Claude Code

Lets Claude Code commit unsigned work with `laissez git commit --defer` so you review once and sign on your phone with `laissez git sign-pending --phone --squash`.

## What is included

- `skills/laissez-commits/SKILL.md`: agent instructions for checking Laissez setup, deferring commits, reporting the signing command, handling signing failures without bypassing, and pairing cloud sessions.

No hooks, no network calls, and no changes to your global Git or Claude Code settings.

## Install

Install it from this repository's marketplace. In Claude Code (2.1.275 or later):

```
/plugin install laissez --marketplace iqlusioninc/laissez-plugins
```

Or try it for one session without changing global settings:

```sh
claude --plugin-dir path/to/claude-code
```

Or copy the skill into one repository:

```sh
mkdir -p .claude/skills
cp -R path/to/claude-code/skills/laissez-commits .claude/skills/laissez-commits
```

See the top-level [README.md](../README.md) for the two-minute throwaway repository trial.
