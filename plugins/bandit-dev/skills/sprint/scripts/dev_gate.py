#!/usr/bin/env python3
"""The dev standard gate: `run` and `debug` start only while the repo passes the project's dev check.

The command is the recipe's `dev_check` key (`bandit.yaml`, read through recipe.py). The plugin never
names the command itself: the project's recipe holds it. Contract: references/bandit-yaml.md.

Usage:
  dev_gate.py [--file PATH]     run the recipe's dev_check in the repo root and judge it

Prints one line when the recipe has no `dev_check` (exit 0, the command goes on) or when the check
passes (exit 0). When the check exits non-zero, prints the refusal and every `GAP` line the check
printed (or its last lines when it printed none) and exits 1: the command does not start.
Exit codes: 0 go on · 1 refused (the check failed) · 3 no recipe file or unreadable recipe.
"""
import os
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import recipe  # noqa: E402

KEY = "dev_check"
TIMEOUT = 300


def gaps(output):
    """The check's GAP lines, as printed; its last lines when it printed none."""
    lines = [ln.rstrip() for ln in output.splitlines() if ln.strip()]
    found = [ln.strip() for ln in lines if ln.strip().startswith("GAP")]
    return found or [ln.strip() for ln in lines[-5:]] or ["(the check printed nothing)"]


def main(argv):
    path = Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()) / "bandit.yaml"
    if len(argv) >= 2 and argv[0] == "--file":
        path, argv = Path(argv[1]), argv[2:]
    if argv:
        print(__doc__)
        return 2
    data = recipe.load(path)
    if recipe.absent(data, KEY):
        print(f"Dev standard: no `{KEY}` in bandit.yaml, not checked; going on.")
        return 0
    cmd = str(data[KEY])
    try:
        r = subprocess.run(cmd, shell=True, cwd=path.parent, capture_output=True, text=True, timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        print(f"Dev standard: `{cmd}` did not finish in {TIMEOUT} s; run and debug do not start.")
        return 1
    if r.returncode == 0:
        print(f"Dev standard: pass (`{cmd}`).")
        return 0
    print(f"Dev standard: the repo fails `{cmd}` (exit {r.returncode}); run and debug do not start until it passes:")
    for line in gaps(r.stdout + "\n" + r.stderr):
        print(f"  {line}")
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
