#!/bin/sh
# Full check. The commit hook and CI both run it.
#   tools/check_all.sh           check the staged files (commit hook)
#   tools/check_all.sh --all     check every tracked file (CI)
set -eu
cd "$(dirname "$0")/.."

mode="${1:---staged}"
shift 2>/dev/null || true

echo "== guard check"
python3 tools/guard_check.py

echo "== tests"
python3 -m unittest discover -s tools/tests -t . -q

echo "== secret and private-detail scan ($mode)"
python3 tools/scan.py "$mode" "$@"
