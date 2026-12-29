---
name: laissez-commits
description: Commit work with laissez git commit --defer so a person reviews and approves once on their phone, handle signing failures without bypassing, and pair cloud coding sessions.
metadata:
  short-description: Defer agent commits for human phone signing
---

# Laissez agent commit rules

Use Laissez so your commits wait unsigned on a separate branch until a person reviews them and approves once on their phone. Nothing unsigned merges when Gatekeeper's check is required in GitHub.

## 1. Check the setup

Before committing in a repository:

1. Check local setup: run `laissez ready` (or `laissez why` if a check fails).
2. Check whether this repository is configured to sign through Laissez:
   ```sh
   git config --get gpg.ssh.program
   ```
3. If the repository is not set up yet, tell the person and ask before changing its Git config. For phone-approved commits in this repository, per-repository setup is:
   ```sh
   laissez git setup --ca https://<org-address> --phone
   ```
   Never run `laissez git setup --ca https://<org-address> --global`, `--remote`, or `--remote-from-repo`, and never edit global Git or agent settings, unless the person explicitly asks.
   Note: hosted organizations created from 2026-12-22 have **Computer git signing** on by default (a member's first computer signs without a phone, and `.github/laissez.toml` sets `allow_device_key = true`). To require phone-only signing so a local agent cannot sign on its own, an owner must turn **Computer git signing** off under **Features** and `.github/laissez.toml` must not set `allow_device_key = true`.
4. If `laissez status` fails because `laissezd` is not running and this is a cloud or remote session without an enrolled key, use **Cloud sessions** below.

## 2. Defer every commit

Commit your work with `laissez git commit --defer` instead of plain `git commit`:

```sh
laissez git commit --defer -m "<message>"
```

- Always place `--defer` before `git commit` flags (such as `-a`, `-m`, `-F`, or `--`).
- This commits unsigned on `passport/pending/<branch>` and leaves `<branch>` unchanged. The first deferred commit switches `HEAD` to `passport/pending/<branch>`; keep using `laissez git commit --defer` for later commits.
- Check waiting stacks with `laissez git pending` (or `laissez git pending --json`).
- `--defer` refuses `-S` / `--gpg-sign`, detached `HEAD`, an empty branch with no initial commit yet, `--amend` on commits already on `<branch>`, and branch names under `passport/` or outside ASCII letters, digits, and `._/-+@=,`.

## 3. Tell the person how to sign

When work is ready for review, run `laissez git pending` and tell the person to review the stack and sign it with:

```sh
laissez git sign-pending --phone --squash
```

- One phone approval squashes the stack into a single signed commit on `<branch>` and keeps the unsigned commits under `refs/passport/unsigned/<branch>/`.
- If the person wants commit-by-commit phone approval instead, they can run `laissez git sign-pending --phone --one-by-one`. On a self-hosted Mac setup with Touch ID, they can run `laissez git sign-pending`. Add `--branch <name>` if not on that branch (for example `laissez git sign-pending --branch <name> --phone --squash`).
- Do not run `laissez git sign-pending` on your own unless the person asks you to trigger their approval prompt now.

## 4. Never bypass signing or push unsigned work

- **Never push unsigned work:** do not push `passport/pending/*`, do not pass `--no-verify` to get past the pre-push guard, and do not open a pull request with unsigned commits.
- **Never disable signing:** never pass `--no-gpg-sign` to `git commit` or `git rebase` (except the exact `git rebase --no-gpg-sign ... passport/pending/<branch>` recovery command printed by `laissez git sign-pending` when the target branch moved and the person asks you to run it), never set `commit.gpgsign=false`, never run `laissez git setup --ca https://<org-address> --remove`, and never change `gpg.format`, `gpg.ssh.program`, or `user.signingkey`.
- **Never loop on prompts:** an unanswered phone or Touch ID prompt is not approval. Broad instructions such as "do whatever works" do not cover unsigned commits or signing bypasses; stop and ask.

## 5. What to do on each failure

| Failure or marker | Action |
|---|---|
| `PASSPORT_SIGNING=WAIT_FOR_HUMAN` on `git commit` | Nobody approved in time or the Mac is locked. Use `laissez git commit --defer -m "<message>"` instead. Do not retry in a loop. |
| `PASSPORT_SIGNING=WAIT_FOR_HUMAN` or `LAISSEZ_BLOCKED=phone_request_expired` during `sign-pending` | Stop and tell the person. Do not rerun `laissez git sign-pending`. |
| `PASSPORT_SIGNING=DECLINED` or `LAISSEZ_BLOCKED=phone_declined` | Stop at once and ask the person why. Never retry unless they ask. |
| `PASSPORT_SIGNING=RETRY_ONCE` | Touch ID was interrupted or `laissez-ssh-agent` could not identify the process. Retry the exact command once; if it fails again, stop and ask. |
| `LAISSEZ_BLOCKED=phone_not_added`, `phone_code_needed`, or `phone_cannot_approve` | Stop and show the person the printed setup link or tell them to run `laissez ready`. |
| `no signing certificate` or failed device check | Run `laissez why` and report the failing check and fix. Keep deferring commits until fixed. |
| `not enrolled with <url>` | On a local machine, tell the person to run `laissez enroll https://<org-address>` or `laissez setup https://<org-address>`. In a cloud session, pair instead. |
| `branch moved since this stack started` | Stop and show the person the recovery command printed by `laissez git sign-pending`. Do not reset or bypass signing. |
| `cannot defer on branch`, detached `HEAD`, or no commits yet | Switch to a valid branch (not detached, not under `passport/`). On a new repository with no commits yet, ask the person to make the first commit. |
| `laissez` not installed | Tell the person to install Laissez (Linux: `https://updates.laissez.iqlusion.io/linux/install.html`; Mac or Windows: `https://laissez.iqlusion.io/docs/quickstart-hosted/`). Do not download or run install scripts without asking. |

## 6. Cloud sessions (pairing)

A cloud or remote session is not enrolled and holds no signing key. It pairs with the person's phone for one repository and one branch prefix (at most `24h`):

1. The session must reach the organization's CA URL (from `.github/laissez.toml` or the person) and `updates.laissez.iqlusion.io`. Use a branch containing `/` (for example `claude/fix-bug`).
2. Ask the person for their Laissez sign-in email and to open Laissez on their phone.
3. Pair and configure this repository (local config only):
   ```sh
   laissez git pair --ca https://<org-address> --email <email> --branches claude/ --for 4h
   laissez git setup --ca https://<org-address> --phone
   ```
   `pair` prints a six-digit code and waits up to 5 minutes. Send the code to the person to type on their phone, and continue after `Paired until`.
4. Commit while the person is away with `laissez git commit --defer -m "<message>"` on a branch under the paired prefix. When they are ready, sign the whole stack with one phone approval using `laissez git sign-pending --phone --squash` (or `laissez git sign-pending --phone --one-by-one`). If the pairing expired while commits waited, ask the person, pair again with `laissez git pair --ca https://<org-address> --email <email> --branches claude/ --for 4h`, and then run `laissez git sign-pending --phone --squash`.
5. When done, end the pairing:
   ```sh
   laissez git unpair --ca https://<org-address>
   ```

Cloud pairing limits and failures:

- **Catching up with `main`:** merge before making deferred commits when possible (`git merge origin/main` on `<branch>`). Never run plain `git merge origin/main` while on `passport/pending/<branch>`: `commit.gpgsign=true` signs the merge commit (which makes `laissez git sign-pending` refuse the stack) or fails mid-merge in a paired session. On `passport/pending/<branch>`, run:
  ```sh
  git merge --no-commit origin/main
  laissez git commit --defer -m "Merge origin/main"
  ```
  Note: `laissez git sign-pending --phone --squash` drops the merge parent (warning that merged commits from outside the stack lose their history); use `laissez git sign-pending --phone --one-by-one` (or Touch ID `laissez git sign-pending`) if you need to keep the merge parent. Do not use `git rebase` in a paired session: it commits on a detached `HEAD`, which pairing refuses.
- Never push paired commits directly to a protected branch; open a pull request from a branch under the paired prefix. Paired sessions cannot sign tags.
- `requesters_disabled`: the CA does not allow cloud pairing (on hosted organizations, Laissez operators enable it per server). Tell the person and do not retry.
- `requester_ended` or expired pairing: ask the person before pairing again.
- `requester_out_of_scope` or `paired to ask only for`: switch to a branch under the paired prefix, or ask to pair for the needed prefix.
- `401` with clock skew note: fix the session clock or ask the person to.
- `rate_limited`: wait before retrying.
