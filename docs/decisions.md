# Decisions

One dated line each, with the reason. Newest at the bottom.

- 2026-12-12: No automation unlocks a door. A person does each unlock. Reason: owner's ruling, lock-out and break-in risk.
- 2026-12-12: No automation sets the thermostat below 16 °C (61 °F) or above 26 °C (79 °F). Reason: owner's ruling, frozen pipes and comfort.
- 2026-12-19: The repository is public. Reason: owner's choice. Every file is written for a stranger.
- 2026-12-19: Checks use Python 3 standard library and plain git hooks only. Reason: no new dependency, works on any machine with Python.
- 2026-12-19: The commit hook folder is `.githooks`, switched on with `git config core.hooksPath .githooks`. Reason: git does not run hooks from a clone without this. The guard check fails when it is off.
- 2026-12-19: Private words (names, street, town, network names) live in the git-ignored file `.private-terms` and in the CI secret `PRIVATE_TERMS`. Reason: the list itself is private. CI fails when the secret is empty, so the check cannot be off by mistake.
- 2026-12-19: The copy of the project instructions in the repository writes "the owner" in place of the owner's name. Reason: the repository is public and holds no person's name. The first line (version) stays the same.
- 2026-12-19: The CI scan of pull request text leaves out the two attribution lines that the Claude app puts at the top of each pull request. Reason: the app requires them and one holds a first name. All other lines are scanned.
- 2026-12-19: The scan does not read git history. Reason: a history scan would fail on every run after one leak, and force push is not allowed. A leaked secret is replaced instead.
- 2026-12-19: The scan reports the file, the line and the rule, never the matched text. Reason: CI logs of a public repository are public.
