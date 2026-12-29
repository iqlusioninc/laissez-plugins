# Laissez commit policy

When committing in a repository using Laissez, follow the `laissez-commits` skill:

- Commit with `laissez git commit --defer -m "<message>"` instead of plain `git commit`.
- Tell the person to sign pending work with `laissez git sign-pending --phone --squash`.
- Never push `passport/pending/*`, never pass `--no-gpg-sign` or `commit.gpgsign=false`, never remove signing setup, and never change global Git or agent settings without being asked.
