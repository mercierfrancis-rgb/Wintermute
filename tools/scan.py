#!/usr/bin/env python3
"""Scan text for secrets and private details.

The repository is public. This scan stops secrets (tokens, passwords,
keys) and private details (addresses, network names, camera addresses,
e-mail addresses) before they reach GitHub.

Modes:
  scan.py --staged            scan the files staged for commit (commit hook)
  scan.py --all               scan every tracked file (CI)
  scan.py --stdin NAME        scan text on standard input (commit message, PR text)
  scan.py FILE [FILE ...]     scan the named files

Private words (names, street, town, network names) are not in the
repository. The scan reads them from:
  - the file .private-terms in the repository root (git ignores it), one word per line
  - the environment variable PRIVATE_TERMS, one word per line (CI reads a GitHub secret)
With --require-terms the scan fails when neither source gives a word.

Exit code: 0 clean, 1 findings, 2 usage or setup error.
Standard library only.
"""
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Files that must never be tracked.
FORBIDDEN_FILES = re.compile(
    r"(^|/)(secrets\.yaml|\.private-terms|known_devices\.yaml|ip_bans\.yaml"
    r"|home-assistant_v2\.db.*|\.storage/.*|.*\.pem|.*\.key)$"
)

# Addresses kept for documentation and loopback. They are safe to show.
SAFE_IPS = re.compile(
    r"^(127\.0\.0\.1|0\.0\.0\.0|255\.255\.255\.\d+"
    r"|192\.0\.2\.\d+|198\.51\.100\.\d+|203\.0\.113\.\d+)$"
)
SAFE_EMAIL = re.compile(
    r"(noreply|no-reply)@|@users\.noreply\.github\.com$|@example\.(com|org|net)$",
    re.IGNORECASE,
)

NOT_SECRET_REF = r"(?!\s*!secret\b)(?!\s*!env_var\b)"
SECRET_KEYS = (
    r"password|passwd|pwd|passphrase|token|access[_-]?token|api[_-]?key|apikey"
    r"|secret|client[_-]?secret|private[_-]?key|access[_-]?key|psk"
    r"|pin|pin[_-]?code|door[_-]?code|lock[_-]?code|alarm[_-]?code|code"
)

# (rule name, regex). Each rule names what it finds.
RULES = [
    ("private key block", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("JSON web token (Home Assistant token)",
     re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}")),
    ("GitHub token", re.compile(r"\b(gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{20,})")),
    ("AWS access key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("Slack token", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}")),
    ("secret value written in clear (use !secret)",
     re.compile(
         r"(?i)(?<![A-Za-z0-9_])(" + SECRET_KEYS + r")[\"']?\s*[:=]" + NOT_SECRET_REF +
         r"\s*[\"']?[A-Za-z0-9_\-+/=.@!$%^&*~]{4,}[\"']?\s*(#.*)?$"
     )),
    ("network name (use !secret)",
     re.compile(r"(?i)(?<![A-Za-z0-9_])(ssid|wifi[_-]?(name|ssid)|network[_-]?name)[\"']?\s*[:=]"
                + NOT_SECRET_REF + r"\s*[\"']?[^\s\"'#]{2,}")),
    ("webhook id (use !secret)",
     re.compile(r"(?i)(?<![A-Za-z0-9_])webhook_id\s*:" + NOT_SECRET_REF + r"\s*[\"']?[A-Za-z0-9_-]{8,}")),
    ("URL with user and password", re.compile(r"[a-z][a-z0-9+.-]*://[^/\s:@\"']+:[^/\s@\"']+@")),
    ("camera stream address", re.compile(r"(?i)\b(rtsp|rtmp)s?://[^\s\"']+")),
    ("remote access address", re.compile(r"(?i)\b[a-z0-9-]+\.(duckdns\.org|ui\.nabu\.casa)\b")),
    ("IP address", re.compile(r"(?<![\d.])(?:(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)\.){3}(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)(?![\d.])")),
    ("MAC address", re.compile(r"\b[0-9A-Fa-f]{2}(?::[0-9A-Fa-f]{2}){5}\b")),
    ("e-mail address", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")),
    ("phone number", re.compile(r"(?<!\d)(\+?1[\s.-]?)?\(?\d{3}\)?[\s.-]\d{3}[\s.-]\d{4}(?!\d)")),
    ("map position (latitude or longitude)",
     re.compile(r"(?i)\b(latitude|longitude|lat|lon|lng)[\"']?\s*[:=]" + NOT_SECRET_REF + r"\s*-?\d{1,3}\.\d{2,}")),
    ("map position (number pair)", re.compile(r"-?\d{1,3}\.\d{4,}\s*,\s*-?\d{1,3}\.\d{4,}")),
    ("street address",
     re.compile(r"\b\d{1,6}\s+(?:[A-Z][a-z]+\s+){1,3}(?:Street|St|Avenue|Ave|Road|Rd|Boulevard|Blvd"
                r"|Lane|Ln|Drive|Dr|Court|Ct|Crescent|Cres|Way|Place|Pl|Terrace)\b")),
    ("street address (French)",
     re.compile(r"(?i)\b\d{1,6},?\s+(?:rue|chemin|ch\.|boulevard|boul\.|avenue|av\.|rang|mont[ée]e|place|route)\s+\S+")),
    ("postal code (Canada)", re.compile(r"\b[ABCEGHJ-NPRSTVXY]\d[ABCEGHJ-NPRSTV-Z][ -]?\d[ABCEGHJ-NPRSTV-Z]\d\b")),
]


def load_terms():
    """Return the private words, lower case. Empty list if none."""
    terms = []
    path = os.path.join(ROOT, ".private-terms")
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as fh:
            terms += fh.read().splitlines()
    terms += os.environ.get("PRIVATE_TERMS", "").splitlines()
    out = []
    for t in terms:
        t = t.strip()
        if t and not t.startswith("#") and len(t) >= 3:
            out.append(t.lower())
    return sorted(set(out))


def scan_text(name, text, terms):
    """Return a list of (name, line number, rule). Never returns the matched text."""
    findings = []
    term_res = [re.compile(r"(?<![A-Za-z0-9])" + re.escape(t) + r"(?![A-Za-z0-9])", re.IGNORECASE)
                for t in terms]
    for num, line in enumerate(text.splitlines(), 1):
        for rule, rx in RULES:
            for m in rx.finditer(line):
                hit = m.group(0)
                if rule == "IP address" and SAFE_IPS.match(hit):
                    continue
                if rule == "e-mail address" and SAFE_EMAIL.search(hit):
                    continue
                findings.append((name, num, rule))
                break
        for trx in term_res:
            if trx.search(line):
                findings.append((name, num, "private word from the private list"))
                break
    return findings


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, check=True,
                          capture_output=True).stdout


def read_blob(spec):
    data = git("show", spec)
    if b"\0" in data[:8000]:
        return None  # binary file
    return data.decode("utf-8", errors="replace")


def scan_paths(paths, read, terms):
    findings = []
    for p in paths:
        if FORBIDDEN_FILES.search(p):
            findings.append((p, 0, "file must never be in the repository"))
            continue
        text = read(p)
        if text is None:
            continue
        findings += scan_text(p, text, terms)
        # The file name can leak a detail too.
        findings += [(p, 0, r + " (in the file name)") for (_, _, r) in scan_text(p, p, terms)]
    return findings


def main(argv):
    require_terms = "--require-terms" in argv
    argv = [a for a in argv if a != "--require-terms"]
    terms = load_terms()
    if require_terms and not terms:
        print("SCAN SETUP ERROR: no private words. Set the PRIVATE_TERMS secret "
              "(CI) or write .private-terms (local).", file=sys.stderr)
        return 2
    if not terms:
        print("scan: warning: no private words loaded. Names and places are not checked "
              "on this machine. CI checks them.", file=sys.stderr)

    if not argv:
        print(__doc__, file=sys.stderr)
        return 2
    if argv[0] == "--staged":
        names = git("diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z")
        paths = [p for p in names.decode().split("\0") if p]
        findings = scan_paths(paths, lambda p: read_blob(":" + p), terms)
    elif argv[0] == "--all":
        names = git("ls-files", "-z")
        paths = [p for p in names.decode().split("\0") if p]
        findings = scan_paths(paths, _read_worktree, terms)
    elif argv[0] == "--stdin":
        label = argv[1] if len(argv) > 1 else "stdin"
        findings = scan_text(label, sys.stdin.read(), terms)
    else:
        findings = scan_paths(argv, _read_file, terms)

    for name, num, rule in findings:
        where = f"{name}:{num}" if num else name
        print(f"SCAN FAIL {where}: {rule}", file=sys.stderr)
    if findings:
        print(f"scan: {len(findings)} finding(s). Remove the detail or move it to "
              "secrets.yaml and use !secret. If it was already pushed, replace the "
              "secret (new password or token), do not only delete it.", file=sys.stderr)
        return 1
    print("scan: clean", file=sys.stderr)
    return 0


def _read_file(p):
    with open(p, "rb") as fh:
        data = fh.read()
    if b"\0" in data[:8000]:
        return None
    return data.decode("utf-8", errors="replace")


def _read_worktree(p):
    return _read_file(os.path.join(ROOT, p))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
