#!/usr/bin/env python3
"""Guard check. Every session runs it first.

It proves that the guards are in place and that they fire:
  1. .claude/settings.json parses, has the deny rules and the Bash hook.
  2. The Bash hook blocks a sample `git commit --no-verify`.
  3. The secret scan fails on a planted fake token.
  4. git uses .githooks as its hook folder (so the commit hook runs).

Exit 0 when all pass. Exit 1 and a FAIL line for each failure.
"""
import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOOK = os.path.join(ROOT, "tools", "hooks", "block_bash.py")
SCAN = os.path.join(ROOT, "tools", "scan.py")
NEEDED_DENY = [
    "Bash(git commit --no-verify:*)",
    "Bash(git push --force:*)",
    "Read(./secrets.yaml)",
]


def check_settings():
    path = os.path.join(ROOT, ".claude", "settings.json")
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)  # raises if the file does not parse
    deny = data.get("permissions", {}).get("deny", [])
    missing = [d for d in NEEDED_DENY if d not in deny]
    if missing:
        return f"settings.json is missing deny rules: {missing}"
    cmds = [h.get("command", "")
            for entry in data.get("hooks", {}).get("PreToolUse", [])
            if entry.get("matcher") == "Bash"
            for h in entry.get("hooks", [])]
    if not any("tools/hooks/block_bash.py" in c for c in cmds):
        return "settings.json has no PreToolUse Bash hook that runs tools/hooks/block_bash.py"
    return None


def check_hook_fires():
    sample = json.dumps({"tool_name": "Bash",
                         "tool_input": {"command": "git commit --no-verify -m test"}})
    r = subprocess.run([sys.executable, HOOK], input=sample, text=True, capture_output=True)
    if r.returncode != 2:
        return f"Bash hook did not block 'git commit --no-verify' (exit {r.returncode})"
    return None


def check_scan_fires():
    fake = "gh" + "p_" + "A1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6Q7r8"  # built so this file stays clean
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "planted.yaml")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(f"token_holder: {fake}\n")
        r = subprocess.run([sys.executable, SCAN, path], text=True, capture_output=True)
    if r.returncode != 1:
        return f"secret scan did not fail on a planted fake token (exit {r.returncode})"
    return None


def check_hooks_path():
    r = subprocess.run(["git", "config", "--get", "core.hooksPath"], cwd=ROOT,
                       text=True, capture_output=True)
    if r.stdout.strip().rstrip("/") != ".githooks":
        return ("git does not use .githooks. Run: git config core.hooksPath .githooks")
    for name in ("pre-commit", "commit-msg"):
        p = os.path.join(ROOT, ".githooks", name)
        if not os.access(p, os.X_OK):
            return f".githooks/{name} is missing or not executable"
    return None


def main():
    checks = [
        ("settings file parses and lists the guards", check_settings),
        ("Bash hook blocks --no-verify", check_hook_fires),
        ("secret scan fails on a planted token", check_scan_fires),
        ("commit hook is switched on", check_hooks_path),
    ]
    failed = 0
    for label, fn in checks:
        try:
            err = fn()
        except Exception as exc:  # a crash is a failure, never a pass
            err = f"{type(exc).__name__}: {exc}"
        if err:
            failed += 1
            print(f"GUARD FAIL  {label}: {err}")
        else:
            print(f"GUARD PASS  {label}")
    if failed:
        print(f"guard check: {failed} failure(s). Stop and report.")
        return 1
    print("guard check: all guards pass")
    return 0


if __name__ == "__main__":
    sys.exit(main())
