#!/usr/bin/env python3
"""Automated multi-gate integrity validator for Survival Chaos Reborn v1.59c workspace.

Gates:
  1. Pristine base archive SHA-1 matches map/extract/MANIFEST.json
  2. All required extracted core files exist in map/extract/
  3. war3map.j balanced globals/functions, zero duplicate function names, config() & main()
  4. war3map.j zero unescaped single backslashes inside string literals
  5. Strict Windows CRLF on .wts, .txt, .toc, .fdf, .slk files
  6. Units/AbilityData.slk valid SYLK B;X/Y bounds
  7. war3map.w3i valid player & force table
  8. pjass static syntax & native type check (3.0 headers for extract, or 1.29 with --target legacy-129)
"""

import argparse
import json
import os
import re
import subprocess
import sys
from collections import Counter

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from analyze_map import parse_w3i  # noqa: E402
from audit_mpq import check_slk_bounds  # noqa: E402
from extract_map import DEFAULT_BASE_MAP, DEFAULT_OUT_DIR, MANIFEST_NAME, hash_file  # noqa: E402

PJASS_BIN = os.path.join(REPO_ROOT, "tools", "jass", "pjass")
HEADERS_30 = (
    os.path.join(REPO_ROOT, "tools", "jass", "3.0", "common.j"),
    os.path.join(REPO_ROOT, "tools", "jass", "3.0", "blizzard.j"),
)
HEADERS_129 = (
    os.path.join(REPO_ROOT, "tools", "jass", "1.29", "common.j"),
    os.path.join(REPO_ROOT, "tools", "jass", "1.29", "blizzard.j"),
)
HEADERS_130 = (
    os.path.join(REPO_ROOT, "tools", "jass", "1.30", "common.j"),
    os.path.join(REPO_ROOT, "tools", "jass", "1.30", "blizzard.j"),
)

CRLF_REL_FILES = [
    "war3map.wts",
    "war3mapSkin.txt",
    "war3mapMisc.txt",
    "TableLayout.toc",
    "TableLayout.fdf",
    "Units/AbilityData.slk",
    "Units/CampaignAbilityFunc.txt",
]


def _check_unescaped_backslashes(jass_text):
    """Detects invalid single backslash escape sequences inside JASS string literals."""
    valid_escapes = set('\\nrtbf"')
    bad = []
    # Match double-quoted string literals per line (JASS strings can span lines in rare cases, check line-by-line)
    in_str = False
    for line_no, line in enumerate(jass_text.splitlines(), 1):
        i = 0
        n = len(line)
        while i < n:
            ch = line[i]
            if not in_str:
                if ch == "/" and i + 1 < n and line[i + 1] == "/":
                    break
                if ch == '"':
                    in_str = True
            else:
                if ch == "\\":
                    if i + 1 < n:
                        nxt = line[i + 1]
                        if nxt not in valid_escapes:
                            bad.append((line_no, f"\\{nxt}", line.strip()[:100]))
                        i += 1
                    else:
                        bad.append((line_no, "\\<EOL>", line.strip()[:100]))
                elif ch == '"':
                    in_str = False
            i += 1
    return bad


def run_pjass(jass_path, target="reforged"):
    if not os.path.isfile(PJASS_BIN):
        return False, f"pjass binary not found at {PJASS_BIN} (run: bash scripts/setup_tools.sh)"
    if target == "legacy-130":
        common_j, blizzard_j = HEADERS_130
    elif target in ("legacy-129", "legacy"):
        common_j, blizzard_j = HEADERS_129
    else:
        common_j, blizzard_j = HEADERS_30
    for h in (common_j, blizzard_j):
        if not os.path.isfile(h):
            return False, f"Missing JASS header: {h} (run: bash scripts/setup_tools.sh)"
    proc = subprocess.run(
        [PJASS_BIN, common_j, blizzard_j, jass_path],
        capture_output=True,
        text=True,
    )
    out = (proc.stdout + "\n" + proc.stderr).strip()
    return proc.returncode == 0, out


def validate_all(base_map=DEFAULT_BASE_MAP, extract_dir=DEFAULT_OUT_DIR, jass_override=None, target="reforged", verbose=True):
    errors = []
    results = []

    def record(gate, ok, msg):
        results.append((gate, ok, msg))
        if not ok:
            errors.append(f"[{gate}] {msg}")

    # Gate 1: Pristine base archive SHA-1 check
    manifest_path = os.path.join(extract_dir, MANIFEST_NAME)
    manifest = None
    if not os.path.isfile(manifest_path):
        record("Gate 1: Pristine Base", False, f"Missing manifest {manifest_path}")
    else:
        with open(manifest_path, "r", encoding="utf-8") as f:
            manifest = json.load(f)
        if not os.path.isfile(base_map):
            record("Gate 1: Pristine Base", False, f"Base archive missing: {base_map}")
        else:
            cur = hash_file(base_map)
            exp = manifest["base_archive"]
            ok = cur["sha1"] == exp["sha1"] and cur["size"] == exp["size"]
            record(
                "Gate 1: Pristine Base",
                ok,
                f"SHA-1 {cur['sha1'][:12]} ({cur['size']:,} B)" if ok else f"SHA-1 mismatch! expected {exp['sha1']}, got {cur['sha1']}",
            )

    # Gate 2: Required extracted files present
    if manifest is not None:
        missing = [rel for rel in manifest["files"] if not os.path.isfile(os.path.join(extract_dir, rel))]
        record(
            "Gate 2: Extract Complete",
            not missing,
            f"{len(manifest['files'])}/{len(manifest['files'])} core files present" if not missing else f"Missing: {missing}",
        )
    else:
        record("Gate 2: Extract Complete", False, "Cannot check extracted files without MANIFEST.json")

    # Gate 3: war3map.j structural checks
    jass_path = jass_override or os.path.join(extract_dir, "war3map.j")
    jass_text = None
    if not os.path.isfile(jass_path):
        record("Gate 3: JASS Structure", False, f"Missing {jass_path}")
    else:
        with open(jass_path, "r", encoding="utf-8", errors="replace") as f:
            jass_text = f.read()
        g_open = len(re.findall(r"^\s*globals\b", jass_text, re.M))
        g_close = len(re.findall(r"^\s*endglobals\b", jass_text, re.M))
        f_names = re.findall(r"^\s*(?:constant\s+)?function\s+(\w+)\s+takes\b", jass_text, re.M)
        f_close = len(re.findall(r"^\s*endfunction\b", jass_text, re.M))
        dups = [name for name, c in Counter(f_names).items() if c > 1]
        has_cfg = "config" in f_names
        has_main = "main" in f_names
        ok = (g_open == 1 and g_close == 1 and len(f_names) == f_close and not dups and has_cfg and has_main)
        record(
            "Gate 3: JASS Structure",
            ok,
            f"{len(f_names):,} functions, 0 dups, balanced globals/functions, config+main OK"
            if ok
            else f"globals=({g_open},{g_close}) funcs=({len(f_names)},{f_close}) dups={dups[:5]} cfg={has_cfg} main={has_main}",
        )

    # Gate 4: String escape safety
    if jass_text is not None:
        bad_esc = _check_unescaped_backslashes(jass_text)
        record(
            "Gate 4: JASS String Escapes",
            not bad_esc,
            "Zero invalid backslash escapes in string literals"
            if not bad_esc
            else f"{len(bad_esc)} invalid escape(s), e.g. L{bad_esc[0][0]} {bad_esc[0][1]}",
        )
    else:
        record("Gate 4: JASS String Escapes", False, "Skipped (missing war3map.j)")

    # Gate 5: Strict Windows CRLF on text/table files
    crlf_bad = []
    for rel in CRLF_REL_FILES:
        fp = os.path.join(extract_dir, rel)
        if not os.path.isfile(fp):
            crlf_bad.append(f"{rel} (missing)")
            continue
        with open(fp, "rb") as f:
            raw = f.read()
        if b"\n" in raw.replace(b"\r\n", b""):
            crlf_bad.append(rel)
    record(
        "Gate 5: CRLF Tables",
        not crlf_bad,
        f"All {len(CRLF_REL_FILES)} WTS/TXT/TOC/FDF/SLK files CRLF-clean" if not crlf_bad else f"Non-CRLF: {crlf_bad}",
    )

    # Gate 6: AbilityData.slk SYLK B;X/Y bounds
    ad_path = os.path.join(extract_dir, "Units", "AbilityData.slk")
    if os.path.isfile(ad_path):
        with open(ad_path, "rb") as f:
            ad_raw = f.read()
        b_err = check_slk_bounds("Units/AbilityData.slk", ad_raw)
        record("Gate 6: SYLK Bounds", b_err is None, "AbilityData.slk B;X/Y bounds valid" if b_err is None else b_err)
    else:
        record("Gate 6: SYLK Bounds", False, "Missing Units/AbilityData.slk")

    # Gate 7: war3map.w3i player/force sanity
    w3i_path = os.path.join(extract_dir, "war3map.w3i")
    if os.path.isfile(w3i_path):
        try:
            with open(w3i_path, "rb") as f:
                w3i_raw = f.read()
            info = parse_w3i(w3i_raw)
            n_p = len(info["players"])
            n_f = len(info["forces"])
            ok = 1 <= n_p <= 24 and 1 <= n_f <= 24
            record("Gate 7: war3map.w3i", ok, f"format={info['format']}, players={n_p}, forces={n_f}, lang={info['script_language']}")
        except Exception as exc:
            record("Gate 7: war3map.w3i", False, f"Parse error: {exc}")
    else:
        record("Gate 7: war3map.w3i", False, "Missing war3map.w3i")

    # Gate 8: pjass static check
    if os.path.isfile(jass_path):
        ok, out = run_pjass(jass_path, target=target)
        summary_line = out.splitlines()[-1] if out else ""
        record("Gate 8: pjass Type Check", ok, f"[{target}] {summary_line}" if ok else f"[{target}] FAILED:\n{out[:1200]}")
    else:
        record("Gate 8: pjass Type Check", False, "Skipped (missing war3map.j)")

    if verbose:
        print("=" * 72)
        print(f"VALIDATION REPORT (target={target})")
        print("=" * 72)
        for gate, ok, msg in results:
            tag = "[PASS]" if ok else "[FAIL]"
            print(f"  {tag} {gate}: {msg}")
        print("-" * 72)
        print(f"Result: {'ALL GATES PASSED' if not errors else f'{len(errors)} GATE(S) FAILED'} ({len(results) - len(errors)}/{len(results)})")
        print("=" * 72)

    return len(errors) == 0, results


def main():
    parser = argparse.ArgumentParser(description="Validate Survival Chaos Reborn workspace & JASS")
    parser.add_argument("--base", default=DEFAULT_BASE_MAP)
    parser.add_argument("--extract", default=DEFAULT_OUT_DIR)
    parser.add_argument("--jass-path", default=None, help="Optional override path for war3map.j")
    parser.add_argument("--target", choices=("reforged", "legacy-129", "legacy"), default="reforged")
    args = parser.parse_args()
    ok, _ = validate_all(args.base, args.extract, jass_override=args.jass_path, target=args.target, verbose=True)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
