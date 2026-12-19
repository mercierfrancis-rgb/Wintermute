#!/usr/bin/env python3
"""Claude Code PreToolUse hook for the Bash tool.

It reads the tool call as JSON on standard input. It blocks commands that
skip or weaken the checks. Exit 2 blocks the command and shows the reason
to Claude. Exit 0 lets it run.

Blocked:
  - git commit or git push with --no-verify (or git commit -n)
  - any force push (--force, -f, --force-with-lease, +refspec)
  - a change to core.hooksPath (it turns the commit hook off)
  - git push straight to main
"""
import json
import re
import shlex
import sys

BLOCKS = [
    (re.compile(r"--no-verify\b"), "--no-verify skips the commit hook. Never use it."),
    (re.compile(r"\bgit\b[^;&|]*\bcommit\b[^;&|]*\s-[A-Za-z]*n[A-Za-z]*\b"),
     "git commit -n skips the commit hook. Never use it."),
    (re.compile(r"\bgit\b[^;&|]*\bpush\b[^;&|]*(\s--force(-with-lease)?\b|\s-[A-Za-z]*f[A-Za-z]*\b|\s\+\S)"),
     "Force push is not allowed."),
    (re.compile(r"\bgit\b[^;&|]*\bconfig\b[^;&|]*\bcore\.hooksPath\s+(?!\.githooks/?(\s|$))[^\s;&|]"),
     "core.hooksPath must stay .githooks. Changing it turns the commit hook off."),
    (re.compile(r"\bgit\b[^;&|]*\bconfig\b[^;&|]*--unset[^;&|]*\bcore\.hooksPath\b"),
     "core.hooksPath must stay .githooks. Changing it turns the commit hook off."),
    (re.compile(r"\bgit\b[^;&|]*\bpush\b[^;&|]*\s(origin\s+)?(HEAD:)?(refs/heads/)?main(\s|$)"),
     "Do not push to main. Open a pull request. Only the owner merges."),
]


def reason_for(command):
    """Return the block reason for a shell command, or None if allowed."""
    # Look at the command with quoted text removed, so that a commit
    # message that mentions a flag is not blocked.
    try:
        tokens = shlex.split(command, posix=True)
        flat = " ".join(t if not re.search(r"\s", t) else "'…'" for t in tokens)
    except ValueError:
        flat = command
    for rx, why in BLOCKS:
        if rx.search(flat):
            return why
    return None


def main():
    try:
        data = json.load(sys.stdin)
    except json.JSONDecodeError:
        print("guard: hook input is not JSON. Blocking to be safe.", file=sys.stderr)
        return 2
    if data.get("tool_name") != "Bash":
        return 0
    command = (data.get("tool_input") or {}).get("command", "")
    why = reason_for(command)
    if why:
        print(f"BLOCKED by repository guard: {why} Stop and report to the owner. "
              "Do not reach the same end another way.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
