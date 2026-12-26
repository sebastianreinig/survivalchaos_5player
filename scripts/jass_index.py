#!/usr/bin/env python3
"""Read-only JASS symbol indexer for map/extract/war3map.j.

Subcommands:
  fourcc <code|0xhex|$hex|int>   Convert FourCC <-> decimal <-> Wurst $hex & count hits
  func <name>                    Show signature, line range, callers & callees
  global <name>                  Show declaration & reference count/lines
  package <pattern>              Search embedded Wurst package names
  players                        List Player(n) counts & 4-player loop hotspots
  summary                        Quick overview of war3map.j
"""

import argparse
import os
import re
import sys
from collections import Counter

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
DEFAULT_JASS = os.path.join(REPO_ROOT, "map", "extract", "war3map.j")


def load_jass(path):
    if not os.path.isfile(path):
        raise SystemExit(f"war3map.j not found at {path}. Run: python3 scripts/extract_map.py")
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        return f.read()


def parse_fourcc_arg(val):
    s = val.strip().strip("'\"")
    if s.startswith("$"):
        num = int(s[1:], 16)
    elif s.lower().startswith("0x"):
        num = int(s[2:], 16)
    elif s.isdigit() and len(s) != 4:
        num = int(s, 10)
    elif len(s) == 4:
        num = int.from_bytes(s.encode("latin1"), "big")
    else:
        num = int(s, 10)
    raw = num.to_bytes(4, "big") if 0 <= num <= 0xFFFFFFFF else None
    ascii_cc = raw.decode("latin1") if raw and all(0x21 <= b <= 0x7E for b in raw) else None
    return num, f"${num:x}", f"0x{num:08x}", ascii_cc


def cmd_fourcc(text, args):
    num, wurst_hex, std_hex, ascii_cc = parse_fourcc_arg(args.value)
    print(f"FourCC : {repr(ascii_cc) if ascii_cc else 'N/A'}")
    print(f"Decimal: {num}")
    print(f"Hex    : {std_hex} (Wurst: {wurst_hex})")
    patterns = [re.escape(wurst_hex), re.escape(str(num))]
    if ascii_cc:
        patterns.append(re.escape(f"'{ascii_cc}'"))
        patterns.append(re.escape(f'"{ascii_cc}"'))
    lines = text.splitlines()
    hits = []
    combined = re.compile("(?:" + "|".join(patterns) + ")", re.I)
    for idx, line in enumerate(lines, 1):
        if combined.search(line):
            hits.append((idx, line.strip()[:140]))
    print(f"Hits in war3map.j: {len(hits)}")
    for idx, line in hits[: args.limit]:
        print(f"  L{idx}: {line}")


def cmd_func(text, args):
    target = args.name
    lines = text.splitlines()
    start = end = None
    sig = None
    pat_start = re.compile(rf"^function\s+{re.escape(target)}\s+takes\b")
    for idx, line in enumerate(lines, 1):
        if start is None and pat_start.match(line):
            start = idx
            sig = line
        elif start is not None and line.strip() == "endfunction":
            end = idx
            break
    if start is None:
        print(f"Function '{target}' not found.")
        return 1
    print(f"Signature: {sig}")
    print(f"Lines    : {start}..{end} ({end - start + 1} lines)")
    body = "\n".join(lines[start - 1 : end])
    callees = sorted(set(re.findall(r"\bcall\s+(\w+)\s*\(", body)))
    print(f"Callees ({len(callees)}): {', '.join(callees[:30])}")
    call_re = re.compile(rf"\b(?:call|function)\s+{re.escape(target)}\b")
    callers = []
    cur_fn = None
    for idx, line in enumerate(lines, 1):
        m = re.match(r"^function\s+(\w+)\s+takes\b", line)
        if m:
            cur_fn = m.group(1)
        elif not (start <= idx <= end) and call_re.search(line):
            callers.append((idx, cur_fn or "<global>", line.strip()[:120]))
    print(f"Callers ({len(callers)}):")
    for idx, fn, preview in callers[: args.limit]:
        print(f"  L{idx} ({fn}): {preview}")


def cmd_global(text, args):
    name = args.name
    lines = text.splitlines()
    g_end = text.find("endglobals")
    g_end_line = text[:g_end].count("\n") + 1 if g_end >= 0 else 0
    decl = None
    decl_re = re.compile(rf"^(?:constant\s+)?\w+(?:\s+array)?\s+{re.escape(name)}(?:\s*=.*)?$")
    for idx in range(min(g_end_line, len(lines))):
        if decl_re.match(lines[idx].strip()):
            decl = (idx + 1, lines[idx])
            break
    if decl:
        print(f"Declaration: L{decl[0]}: {decl[1]}")
    else:
        print(f"Global '{name}' not found in globals block.")
        return 1
    ref_re = re.compile(rf"\b{re.escape(name)}\b")
    refs = []
    for idx, line in enumerate(lines, 1):
        if idx == decl[0]:
            continue
        if ref_re.search(line):
            refs.append((idx, line.strip()[:120]))
    print(f"References ({len(refs)}):")
    for idx, preview in refs[: args.limit]:
        print(f"  L{idx}: {preview}")


def cmd_package(text, args):
    pkgs = sorted(set(re.findall(r"Could not initialize package ([A-Za-z0-9_]+)\.", text)))
    pat = re.compile(args.pattern, re.I)
    matches = [p for p in pkgs if pat.search(p)]
    print(f"Matched {len(matches)}/{len(pkgs)} Wurst packages:")
    for p in matches[: args.limit]:
        print(f"  {p}")


def cmd_players(text, args):
    lines = text.splitlines()
    clean = re.sub(r'"(?:[^"\\\n]|\\.)*"|//[^\n]*', " ", text)
    pcounts = Counter(int(x) for x in re.findall(r"\bPlayer\((\d+)\)", clean))
    print("Literal Player(n) call counts:")
    for k in sorted(pcounts):
        print(f"  Player({k:2d}): {pcounts[k]}")

    loop4 = [(i, l.strip()) for i, l in enumerate(lines, 1) if re.search(r"exitwhen\s+\w+\s*(?:==|>=)\s*4\b", l)]
    print(f"\n`exitwhen <var> ==/>= 4` occurrences: {len(loop4)}")
    for i, l in loop4[: args.limit]:
        print(f"  L{i}: {l[:120]}")

    scrdy = [(i, l.strip()) for i, l in enumerate(lines, 1) if '"SCRDY"' in l]
    print(f"\n`SCRDY` occurrences: {len(scrdy)}")
    for i, l in scrdy:
        print(f"  L{i}: {l[:120]}")


def cmd_summary(text, _args):
    lines = text.splitlines()
    funcs = re.findall(r"^function\s+(\w+)\s+takes\b", text, re.M)
    g_end = text.find("endglobals")
    g_lines = text[:g_end].count("\n") if g_end >= 0 else 0
    pkgs = sorted(set(re.findall(r"Could not initialize package ([A-Za-z0-9_]+)\.", text)))
    print(f"Lines          : {len(lines):,}")
    print(f"Bytes          : {len(text.encode('utf-8')):,}")
    print(f"Globals lines  : {g_lines:,}")
    print(f"Functions      : {len(funcs):,} (duplicates: {sum(1 for _, c in Counter(funcs).items() if c > 1)})")
    print(f"Wurst packages : {len(pkgs):,}")


def main():
    parser = argparse.ArgumentParser(description="Read-only JASS indexer for war3map.j")
    parser.add_argument("--jass", default=DEFAULT_JASS, help="Path to war3map.j")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_cc = sub.add_parser("fourcc")
    p_cc.add_argument("value")
    p_cc.add_argument("--limit", type=int, default=20)

    p_fn = sub.add_parser("func")
    p_fn.add_argument("name")
    p_fn.add_argument("--limit", type=int, default=20)

    p_gl = sub.add_parser("global")
    p_gl.add_argument("name")
    p_gl.add_argument("--limit", type=int, default=20)

    p_pk = sub.add_parser("package")
    p_pk.add_argument("pattern")
    p_pk.add_argument("--limit", type=int, default=50)

    p_pl = sub.add_parser("players")
    p_pl.add_argument("--limit", type=int, default=20)

    sub.add_parser("summary")

    args = parser.parse_args()
    text = load_jass(args.jass)
    handlers = {
        "fourcc": cmd_fourcc,
        "func": cmd_func,
        "global": cmd_global,
        "package": cmd_package,
        "players": cmd_players,
        "summary": cmd_summary,
    }
    rc = handlers[args.cmd](text, args)
    sys.exit(rc or 0)


if __name__ == "__main__":
    main()
