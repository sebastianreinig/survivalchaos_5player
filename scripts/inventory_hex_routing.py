#!/usr/bin/env python3
"""Inventory every HgT[] / HT[] / vkR[] / lvR[] / LtR[] / gaT routing, spawn, and arena
function in map/extract/war3map.j to prepare Step 1b (4-corner -> 6-corner Hexagon routing).

Read-only: outputs docs/hex_6p_routing_inventory.json.
"""

import json
import os
import re
from collections import Counter

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
JASS_PATH = os.path.join(REPO_ROOT, "map", "extract", "war3map.j")
OUT_PATH = os.path.join(REPO_ROOT, "docs", "hex_6p_routing_inventory.json")


def classify_function(fn_name, fn_lines):
    joined = "\n".join(fn_lines)
    if fn_name == "LYs":
        return "rect_center_table_init"
    if fn_name == "main":
        return "rect_declarations"
    if "IssuePointOrder(" in joined and '"attack"' in joined:
        if "GetEnteringUnit()" in joined:
            return "waypoint_enter_trigger"
        return "waypoint_attack_move"
    if "if brs==gaT" in joined or "CreateTrigger" in joined:
        return "arena_or_trigger_router"
    if "Rts(" in joined:
        return "distance_check"
    if any(tok in joined for tok in ("mU", "IRT", "N1T", "c8T", "BsR")):
        return "player_corner_logic"
    return "other_rect_ref"


def main():
    lines = open(JASS_PATH, "r", encoding="latin1").read().splitlines()

    # 1. Extract HgT[1..61] index -> rect var -> Rect(minx,miny,maxx,maxy)
    rect_vars = {}
    rx_rect_def = re.compile(r"^set\s+(\w+)=Rect\(([^)]+)\)")
    for i, l in enumerate(lines, 1):
        m = rx_rect_def.match(l)
        if m:
            try:
                coords = [float(x.strip()) for x in m.group(2).split(",")]
                rect_vars[m.group(1)] = {"line": i, "coords": coords}
            except ValueError:
                continue

    hgt_table = {}
    rx_hgt_set = re.compile(r"^set\s+HgT\[(\d+)\]=(\w+)")
    for i, l in enumerate(lines, 1):
        m = rx_hgt_set.match(l)
        if m:
            idx = int(m.group(1))
            var = m.group(2)
            meta = rect_vars.get(var, {"line": None, "coords": None})
            cx = cy = None
            if meta["coords"] and len(meta["coords"]) == 4:
                x1, y1, x2, y2 = meta["coords"]
                cx, cy = round((x1 + x2) / 2.0, 1), round((y1 + y2) / 2.0, 1)
            hgt_table[str(idx)] = {
                "var": var,
                "def_line": meta["line"],
                "coords": meta["coords"],
                "center": [cx, cy] if cx is not None else None,
            }

    # 2. Group all HgT/HT/vkR/lvR/LtR/gaT references by enclosing function
    rx_fn_start = re.compile(r"^(?:constant\s+)?function\s+(\w+)\s+takes\b")
    rx_hit = re.compile(r"\b(?:HgT|HT|vkR|lvR|LtR)\[(\d+)\]|(?:\b(?:HgT|HT|vkR|lvR|LtR)\[|\bgaT\b)")
    rx_idx = re.compile(r"\b(?:HgT|HT|vkR|lvR|LtR)\[(\d+)\]")

    cur_fn = "<top>"
    cur_start = 1
    cur_lines = []
    funcs = []

    def flush(end_line):
        if not cur_lines:
            return
        hits = []
        idx_used = Counter()
        for off, l in enumerate(cur_lines):
            if rx_hit.search(l):
                ln = cur_start + off
                hits.append({"line": ln, "text": l.strip()[:140]})
                for im in rx_idx.finditer(l):
                    idx_used[int(im.group(1))] += 1
        if hits:
            role = classify_function(cur_fn, cur_lines)
            funcs.append({
                "function": cur_fn,
                "role": role,
                "start_line": cur_start,
                "end_line": end_line,
                "hit_count": len(hits),
                "indices_used": sorted(idx_used.keys()),
                "has_gaT": any("gaT" in h["text"] for h in hits),
                "has_player_globals": any(re.search(r"\b(?:mU|IRT|N1T|c8T|BsR)\b", l) for l in cur_lines),
                "sample_hits": hits[:4],
            })

    for i, l in enumerate(lines, 1):
        m = rx_fn_start.match(l)
        if m:
            flush(i - 1)
            cur_fn = m.group(1)
            cur_start = i
            cur_lines = [l]
        else:
            cur_lines.append(l)
    flush(len(lines))

    role_counts = Counter(f["role"] for f in funcs)
    funcs.sort(key=lambda x: (-x["hit_count"], x["function"]))

    inv = {
        "schema": "hex6p-routing-inventory-v1",
        "source": "map/extract/war3map.j",
        "hgt_count": len(hgt_table),
        "hgt_table": hgt_table,
        "functions_total": len(funcs),
        "role_summary": dict(role_counts),
        "functions": funcs,
    }
    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(inv, f, indent=2)

    print(f"[OK] Wrote {OUT_PATH}")
    print(f"  HgT entries: {len(hgt_table)}")
    print(f"  Functions referencing HgT/HT/vkR/lvR/LtR/gaT: {len(funcs)}")
    print(f"  Roles: {dict(role_counts)}")
    print("  Top 12 functions:")
    for fn in funcs[:12]:
        print(f"    {fn['function']:8s} [{fn['role']}] hits={fn['hit_count']} idx={fn['indices_used'][:8]} pglob={fn['has_player_globals']}")


if __name__ == "__main__":
    main()
