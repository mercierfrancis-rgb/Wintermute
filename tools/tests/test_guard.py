"""Tests that prove the Bash guard hook fires, and that the guard check works."""
import json
import os
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools", "hooks"))
import block_bash  # noqa: E402

HOOK = os.path.join(ROOT, "tools", "hooks", "block_bash.py")

MUST_BLOCK = [
    "git commit --no-verify -m x",
    "git commit -n -m x",
    "git commit -anm x",
    "git push --no-verify origin feature",
    "git push --force origin feature",
    "git push -f origin feature",
    "git push --force-with-lease origin feature",
    "git push origin +feature",
    "cd repo && git push -u -f origin feature",
    "git config core.hooksPath /dev/null",
    "git config --unset core.hooksPath",
    "git push origin main",
    "git push origin HEAD:main",
]

MUST_ALLOW = [
    "git commit -m 'fix: no --no-verify here'",
    "git commit -am 'update docs'",
    "git push -u origin claude/feature-branch",
    "git push origin maintenance",
    "git config core.hooksPath .githooks",
    "git config --get core.hooksPath",
    "python3 tools/guard_check.py",
    "ls -la",
]


class HookBlocks(unittest.TestCase):
    def test_blocks(self):
        for cmd in MUST_BLOCK:
            with self.subTest(cmd=cmd):
                self.assertIsNotNone(block_bash.reason_for(cmd))

    def test_allows(self):
        for cmd in MUST_ALLOW:
            with self.subTest(cmd=cmd):
                self.assertIsNone(block_bash.reason_for(cmd))

    def run_hook(self, payload):
        return subprocess.run([sys.executable, HOOK], input=payload, text=True,
                              capture_output=True)

    def test_hook_exit_codes(self):
        block = json.dumps({"tool_name": "Bash", "tool_input": {"command": "git push -f"}})
        allow = json.dumps({"tool_name": "Bash", "tool_input": {"command": "git status"}})
        other = json.dumps({"tool_name": "Read", "tool_input": {"file_path": "x"}})
        self.assertEqual(self.run_hook(block).returncode, 2)
        self.assertEqual(self.run_hook(allow).returncode, 0)
        self.assertEqual(self.run_hook(other).returncode, 0)

    def test_bad_input_blocks(self):
        self.assertEqual(self.run_hook("not json").returncode, 2)


class SettingsFile(unittest.TestCase):
    def test_settings_parse_and_name_hook(self):
        with open(os.path.join(ROOT, ".claude", "settings.json")) as fh:
            data = json.load(fh)
        self.assertIn("Bash(git commit --no-verify:*)", data["permissions"]["deny"])
        cmds = json.dumps(data["hooks"]["PreToolUse"])
        self.assertIn("tools/hooks/block_bash.py", cmds)


class GitIgnore(unittest.TestCase):
    def test_secrets_ignored(self):
        with open(os.path.join(ROOT, ".gitignore")) as fh:
            lines = {l.strip() for l in fh}
        self.assertIn("secrets.yaml", lines)
        self.assertIn(".private-terms", lines)


if __name__ == "__main__":
    unittest.main()
