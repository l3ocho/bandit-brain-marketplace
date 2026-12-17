#!/usr/bin/env python3
"""Test fixture: stands in for a project's dev standard check (a fleet's own script). It prints the check's
format: `== repo path: PASS` or `N gap(s)`, then one `  GAP  text` line per gap. `pass` exits 0, `fail` exits 1
with two gaps, `quiet` exits 2 printing only an error on stderr."""
import sys

mode = sys.argv[1] if len(sys.argv) > 1 else "pass"
if mode == "pass":
    print("== fixture-app .: PASS")
elif mode == "fail":
    print("== fixture-app .: 2 gap(s)")
    print("  GAP  agent code-reviewer: model is not sonnet")
    print("  GAP  CLAUDE.md: no test command named")
    sys.exit(1)
else:
    print("dev-check: manifest unreadable", file=sys.stderr)
    sys.exit(2)
