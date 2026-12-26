#!/usr/bin/env python3
"""Strictly read-only wrapper around devoltzz/devos-map-doctor.

Blocks all mutating subcommands so the pristine archive and map/extract/ sources
are never modified by external rewrite tools directly.
"""

import argparse
import os
import subprocess
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
DEFAULT_MAP = os.path.join(REPO_ROOT, "map", "base", "SurvivalChaosReborn_v1.59c.w3x")

READ_ONLY_COMMANDS = frozenset({
    "check",
    "diag",
    "card",
    "files",
    "rawcodes",
    "script",
})

MUTATING_COMMANDS = frozenset({
    "fix",
    "editor",
    "port",
    "cheat",
    "cheatpacks",
    "qol",
    "diagnose",
    "translation",
    "extract",
})


def resolve_doctor():
    candidates = [
        os.environ.get("MAP_DOCTOR_DIR", ""),
        os.path.join(REPO_ROOT, "tools", "devos-map-doctor"),
        os.path.join(REPO_ROOT, "..", "hellhalt_map_dev", "tools", "devos-map-doctor"),
    ]
    for base in candidates:
        if not base:
            continue
        entry = os.path.join(base, "DevosMapDoctor.py")
        if os.path.isfile(entry):
            venv_py = os.path.join(base, ".venv", "bin", "python")
            py_bin = venv_py if os.path.isfile(venv_py) else sys.executable
            return base, entry, py_bin
    raise SystemExit(
        "devos-map-doctor not found. Run: bash scripts/setup_tools.sh --with-doctor "
        "or set MAP_DOCTOR_DIR."
    )


def main():
    parser = argparse.ArgumentParser(description="Read-only DevosMapDoctor audit wrapper")
    parser.add_argument("subcommand", help=f"One of: {sorted(READ_ONLY_COMMANDS)}")
    parser.add_argument("map_path", nargs="?", default=DEFAULT_MAP, help="Path to .w3x archive")
    parser.add_argument("--json", action="store_true", help="Emit raw JSON output")
    args = parser.parse_args()

    if args.subcommand in MUTATING_COMMANDS or args.subcommand not in READ_ONLY_COMMANDS:
        raise SystemExit(
            f"[BLOCKED] '{args.subcommand}' is not allowed in read-only wrapper. "
            f"Allowed: {sorted(READ_ONLY_COMMANDS)}"
        )

    doc_dir, entry, py_bin = resolve_doctor()
    cmd = [py_bin, entry, args.subcommand, os.path.abspath(args.map_path)]
    if args.json:
        cmd.append("--json")
    proc = subprocess.run(cmd, cwd=doc_dir)
    sys.exit(proc.returncode)


if __name__ == "__main__":
    main()
