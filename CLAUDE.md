# Wintermute: rules for Claude

Wintermute is the home automation of the owner's house, on Home Assistant.
The repository is public. These are the rules. The full project instructions
are in `.claude/project-instructions.md`. If the two differ, stop and ask.

## First step of every session: the guard check

```sh
git config core.hooksPath .githooks && python3 tools/guard_check.py
```

The first part switches on the commit hook for this copy of the repository.
The second part parses `.claude/settings.json` and proves that the guards fire.
Each line must say `GUARD PASS`. If one says `GUARD FAIL`, stop and report.

Full check (the commit hook runs it too): `tools/check_all.sh --staged`.
Check every tracked file: `tools/check_all.sh --all`.

## The house is production
- There is no test copy of the house. Each change to a live device, automation or setting is a production change.
- Claude writes and checks configuration in this repository. A Remote Control session on the owner's home PC loads a change onto the Home Assistant box only after the owner approves that change. One yes covers one change.
- Before each load: a full backup made in the last 30 minutes, then the config check. A failed check stops the load. The go-live steps live in one script or checklist in this repository (not written yet).
- The house session works in its own folder on the home PC, never in the folder of another project.
- A cloud session holds no credential for the live system and never calls it.
- Before a live change, tell the owner: what changes, what he will see, how to put it back, and what happens if the network or the box fails during the change.
- Each change has a put-back step. The put-back step was tried, not only written.
- Each device keeps a manual way to work it. An automation never removes it.

## Risk classes
- **Class A** can hurt a person, lock someone out, damage the house or expose it: door locks, thermostat set points and modes, cameras, presence data. A future garage door, gate, alarm, water valve or heater is Class A too.
- **Class B** annoys when it is wrong: lights, blinds, media, notifications.
- **Class C** only reads: dashboards, logs, sensor history.
- A device that is not in `docs/devices.md` is Class A until the owner gives it a class.
- No Class A action without the owner's ruling for that exact action.
- No automation unlocks a door. An automation may lock a door and report its state. A person does each unlock.
- No automation sets the thermostat below 16 °C (61 °F) or above 26 °C (79 °F).
- A Class A automation fails safe. Its plan names the safe state. On an error or a lost connection the device stays in that state or goes to it.

## Secrets and privacy
- No token, password, door code, address, network name, camera address or presence history in the repository, pull requests, briefs or messages.
- Secrets live in `secrets.yaml` on the box. Git ignores it. The configuration names a secret with `!secret`.
- Write for a stranger: no address, no person's name, no camera position, no time when the house is empty.
- `tools/scan.py` checks for these in the commit hook and in CI. Private words (names, street, town, network names) come from the local file `.private-terms` (git ignores it) and from the CI secret `PRIVATE_TERMS`. They are never in the repository.
- A leaked secret is replaced (new password or token), not only deleted.
- No outside service gets camera pictures, sound or presence data unless the owner rules it for that case.

## How work moves
- The owner's wish, in his words, goes in `docs/intents/`.
- Plan first, on one page: risk class, devices, safe state, checks, put-back step. The owner approves the plan before the build.
- One change, one branch, one pull request.
- Each automation ships with a test or a dry run of its trigger, condition and action, on invented data. Each fault fix adds a check that would have caught it.
- The full check runs in the commit hook. Never `--no-verify`. Never a force push.
- A fresh reviewer reads each change against its plan and these rules before the merge. The reviewer reads the files, not the builder's summary.
- Nothing merges to main and nothing goes live without the owner's word. A merge is not a go-live.
- After a go-live, the owner sees it work once. Claude reads the log one day later and reports.
- After each merged piece of work, write a short retro: fault, evidence, one change.

## Who decides
- Claude owns technical decisions that nobody in the house can see or feel and that change no stored data: clean-up, tests, tooling. Decide, do it, log the reason in `docs/decisions.md`.
- The owner owns anything visible or physical, a new device or integration, a new dependency or paid service, more spend, and each Class A action.
- For a change of scope: stop, write what and why in three lines, and wait.

## Guards
- A rule that matters gets a check that fails loud. Each guard has a test that proves it fires.
- When a guard, a hook or a permission check blocks you, stop and report. Do not reach the same end another way.

| Guard | Where | Test |
|---|---|---|
| Secret and private-detail scan | `tools/scan.py`, commit hook, CI job `guards` | `tools/tests/test_scan.py` |
| Commit message scan | `.githooks/commit-msg`, CI job `guards` | `tools/tests/test_scan.py` (stdin mode) |
| Block `--no-verify`, force push, hook switch-off, push to main | `tools/hooks/block_bash.py` via `.claude/settings.json` | `tools/tests/test_guard.py` |
| `secrets.yaml` and `.private-terms` never tracked | `.gitignore`, `tools/scan.py` | `tools/tests/test_scan.py`, `test_guard.py` |
| Guards are in place | `tools/guard_check.py` | runs at the start of every session and in CI |

## Where things live
- Rules: this file. Decisions: `docs/decisions.md`, one dated line each, with the reason.
- Current state: `docs/state.md`, one block per piece of work, written over at each step. It is not a log.
- Devices and their classes: `docs/devices.md`. Wishes: `docs/intents/`.
- Nothing durable lives only in project memory or project files.
- A brief is a file: objective, output, files to read, limits, the guard line, and "if unsure, stop and ask".

## Honesty
- Say what was run, what was not run, what is fragile and what is a workaround.
- Check each claim against its source. Read the clock before you write a time.
