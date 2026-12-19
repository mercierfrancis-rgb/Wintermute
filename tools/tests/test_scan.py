"""Tests that prove the secret and private-detail scan fires.

Every sample is built from pieces (J joins them) so that this file
itself passes the scan. All samples are invented.
"""
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import scan  # noqa: E402


def J(*parts):
    return "".join(parts)


def rules_hit(text, terms=()):
    return {rule for (_, _, rule) in scan.scan_text("sample", text, list(terms))}


# (rule that must fire, invented sample)
MUST_FIRE = [
    ("private key block", J("-----BEGIN ", "RSA PRIVATE KEY-----")),
    ("JSON web token (Home Assistant token)",
     J("ey", "JhbGciOiJIUzI1NiJ9", ".", "eyJpc3MiOiJmYWtlIn0", ".", "c2lnbmF0dXJlZmFrZQ")),
    ("GitHub token", J("gh", "p_", "A1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6Q7r8")),
    ("AWS access key", J("AK", "IA", "ABCDEFGHIJKLMNOP")),
    ("Google API key", J("AI", "za", "A" * 35)),
    ("Slack token", J("xo", "xb-", "1234567890-abcdef")),
    ("secret value written in clear (use !secret)", J("pass", "word: ", "hunter22")),
    ("secret value written in clear (use !secret)", J("api", "_key = ", "'abcd1234'")),
    ("secret value written in clear (use !secret)", J("co", "de: ", "4321")),
    ("network name (use !secret)", J("ss", "id: ", "MyHomeNet")),
    ("webhook id (use !secret)", J("webhook", "_id: ", "a1b2c3d4e5f6")),
    ("URL with user and password", J("http", "://", "user:pw", "@", "host/path")),
    ("camera stream address", J("rt", "sp", "://", "cam.local/stream")),
    ("remote access address", J("myhouse", ".duck", "dns.org")),
    ("remote access address", J("abcdefghijklmnopqrstuv", ".ui.nabu", ".casa")),
    ("IP address", J("192", ".168", ".1", ".50")),
    ("IP address", J("10", ".0", ".0", ".7")),
    ("MAC address", J("a4:", "c1:38:", "9f:01:2b")),
    ("e-mail address", J("someone", "@", "gmail.com")),
    ("phone number", J("(514) ", "555-", "0199")),
    ("phone number", J("514", "-555-", "0199")),
    ("map position (latitude or longitude)", J("lati", "tude: ", "45.5017")),
    ("map position (number pair)", J("45.50", "17, ", "-73.56", "73")),
    ("street address", J("12", " Maple ", "Street")),
    ("street address (French)", J("1234", " rue ", "Sainte-Catherine")),
    ("postal code (Canada)", J("H2", "X 1", "Y4")),
]

# Text that must not fire.
MUST_PASS = [
    J("pass", "word: !secret ", "door_password"),
    J("api", "_key: !secret ", "weather_key"),
    J("ss", "id: !secret ", "wifi_name"),
    J("lati", "tude: !secret ", "home_lat"),
    "token = match.group(1)",
    "secret = os.environ['X']",
    J("127", ".0.0", ".1"),
    J("192", ".0", ".2", ".10"),
    J("Co-Authored-By: Claude <", "noreply", "@", "anthropic.com>"),
    J("user", "@", "example.com"),
    "Python 3.13 and version 2026-12-12-a",
    "light.kitchen turns on at 18:30",
]


class ScanFires(unittest.TestCase):
    def test_each_rule_fires(self):
        for rule, sample in MUST_FIRE:
            with self.subTest(rule=rule):
                self.assertIn(rule, rules_hit(sample))

    def test_every_rule_has_a_sample(self):
        tested = {rule for rule, _ in MUST_FIRE}
        for rule, _ in scan.RULES:
            self.assertIn(rule, tested, f"rule has no test sample: {rule}")

    def test_clean_text_passes(self):
        for sample in MUST_PASS:
            with self.subTest(sample=sample):
                self.assertEqual(rules_hit(sample), set())

    def test_private_word_fires(self):
        self.assertIn("private word from the private list",
                      rules_hit("Welcome to Zorblax house", ["zorblax"]))
        self.assertEqual(rules_hit("Zorblaxian", ["zorblax"]), set())

    def test_forbidden_files(self):
        for p in ["secrets.yaml", "config/secrets.yaml", ".private-terms",
                  ".storage/core.config", "known_devices.yaml"]:
            with self.subTest(path=p):
                self.assertTrue(scan.FORBIDDEN_FILES.search(p))
        self.assertFalse(scan.FORBIDDEN_FILES.search("docs/secrets-howto.md"))


class ScanCommandLine(unittest.TestCase):
    def run_scan(self, *args, stdin=None, env=None):
        e = dict(os.environ)
        e.pop("PRIVATE_TERMS", None)
        e.update(env or {})
        return subprocess.run([sys.executable, os.path.join(ROOT, "tools", "scan.py"), *args],
                              input=stdin, text=True, capture_output=True, env=e)

    def test_file_with_secret_fails_and_hides_value(self):
        token = J("gh", "p_", "Z9y8X7w6V5u4T3s2R1q0P9o8N7m6L5k4J3i2")
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "x.yaml")
            with open(p, "w") as fh:
                fh.write("a: 1\nb: " + token + "\n")
            r = self.run_scan(p)
        self.assertEqual(r.returncode, 1)
        self.assertIn("x.yaml:2", r.stderr)
        self.assertNotIn(token, r.stderr + r.stdout)

    def test_clean_file_passes(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "ok.yaml")
            with open(p, "w") as fh:
                fh.write("light:\n  - platform: group\n")
            r = self.run_scan(p)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_stdin_mode(self):
        r = self.run_scan("--stdin", "msg", stdin=J("ss", "id: ", "MyHomeNet\n"))
        self.assertEqual(r.returncode, 1)

    def test_private_words_from_env(self):
        r = self.run_scan("--stdin", "msg", stdin="hello zorblax\n",
                          env={"PRIVATE_TERMS": "zorblax\n"})
        self.assertEqual(r.returncode, 1)

    def test_require_terms_fails_without_words(self):
        if os.path.exists(os.path.join(ROOT, ".private-terms")):
            self.skipTest("local .private-terms present")
        r = self.run_scan("--require-terms", "--stdin", "msg", stdin="hello\n")
        self.assertEqual(r.returncode, 2)


if __name__ == "__main__":
    unittest.main()
