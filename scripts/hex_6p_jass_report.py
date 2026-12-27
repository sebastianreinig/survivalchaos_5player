#!/usr/bin/env python3
"""Generate a verified machine-readable audit of every war3map.j & legacy_129_patcher.py
hotspot involved in converting Survival Chaos Reborn v1.59c to 6 players (24/24 stride 6).

Read-only: does NOT modify war3map.j or legacy_129_patcher.py.
Outputs docs/hex_6p_jass_audit.json.
"""

import json
import os
import re

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
JASS_PATH = os.path.join(REPO_ROOT, "map", "extract", "war3map.j")
PATCHER_PATH = os.path.join(REPO_ROOT, "scripts", "legacy_129_patcher.py")
OUT_PATH = os.path.join(REPO_ROOT, "docs", "hex_6p_jass_audit.json")


def find_lines(lines, pattern, case_sensitive=True):
    flags = 0 if case_sensitive else re.IGNORECASE
    rx = re.compile(pattern, flags)
    return [{"line": i, "text": l.strip()[:160]} for i, l in enumerate(lines, 1) if rx.search(l)]


def main():
    jass_lines = open(JASS_PATH, "r", encoding="latin1").read().splitlines()
    patcher_lines = open(PATCHER_PATH, "r", encoding="utf-8").read().splitlines()

    # Classify exitwhen ==/>= 4 loops by context
    player_loop_vars = {"Gam", "W2A", "Ytu", "y2s", "rUs", "pCs", "YNu", "hSu", "i2m", "JlA", "llA", "Wiu", "uhs", "upA", "bpA"}
    ex4_all = find_lines(jass_lines, r"exitwhen\s+\w+\s*(?:==|>=)\s*4\b")
    for item in ex4_all:
        m = re.search(r"exitwhen\s+(\w+)", item["text"])
        var = m.group(1) if m else ""
        item["var"] = var
        item["classification"] = "likely_player_loop" if var in player_loop_vars else "review_non_player_or_stride"

    le3_all = find_lines(jass_lines, r"<=\s*3\b")
    for item in le3_all:
        t = item["text"].replace(" ", "")
        if ">=0and" in t or "VOm<=3" in t:
            item["classification"] = "likely_player_bound"
        else:
            item["classification"] = "review"

    audit = {
        "schema": "hex6p-jass-audit-v1",
        "jass_file": "map/extract/war3map.j",
        "total_lines": len(jass_lines),
        "player_globals": {
            "mU_count": len(find_lines(jass_lines, r"\bmU\b")),
            "IRT_count": len(find_lines(jass_lines, r"\bIRT\b")),
            "N1T_count": len(find_lines(jass_lines, r"\bN1T\b")),
            "c8T_count": len(find_lines(jass_lines, r"\bc8T\b")),
        },
        "helper_players_to_refactor": {
            "BsR_refs_count": len(find_lines(jass_lines, r"\bBsR\b")),
            "BsR_init": find_lines(jass_lines, r"\bset BsR="),
            "Edm_refs": find_lines(jass_lines, r"\bEdm\b"),
            "c3A_init": find_lines(jass_lines, r"\bset c3A=Player\("),
            "QeT_dummy": find_lines(jass_lines, r"CreateUnit\(Player\(23\)"),
            "FLO_checks": find_lines(jass_lines, r'"FLO"'),
            "Player_16_to_23_literals": find_lines(jass_lines, r"\bPlayer\((?:1[6-9]|2[0-3])\)"),
        },
        "bot_arrays_case_sensitive": {
            "DvR_HtR_NSR_IgR_hiR_doR": find_lines(jass_lines, r"\b(?:DvR|HtR|NSR|IgR|hiR|doR)\["),
        },
        "config_and_camera": {
            "config_fn": find_lines(jass_lines, r"^function config\b"),
            "SetPlayers_SetTeams": find_lines(jass_lines, r"\bSet(?:Players|Teams)\("),
            "SetCameraBounds": find_lines(jass_lines, r"\bSetCameraBounds\("),
            "b3A_fn": find_lines(jass_lines, r"^function b3A\b"),
        },
        "rect_system": {
            "HgT_set_count": len(find_lines(jass_lines, r"set HgT\[")),
            "Rect_call_count": len(find_lines(jass_lines, r"\bRect\(")),
            "pos_name_strings": find_lines(jass_lines, r'"(?:Top|Right|Bottom|Left) Player"'),
        },
        "exitwhen_4_loops": {
            "total": len(ex4_all),
            "likely_player_loops": sum(1 for x in ex4_all if x["classification"] == "likely_player_loop"),
            "items": ex4_all,
        },
        "le_3_bounds": {
            "total": len(le3_all),
            "likely_player_bounds": sum(1 for x in le3_all if x["classification"] == "likely_player_bound"),
            "items": le3_all,
        },
        "legacy_129_patcher_0_to_3": [
            {"line": i, "text": l.strip()}
            for i, l in enumerate(patcher_lines, 1)
            if re.search(r"pid > 3|i > 3|i <= 3", l)
        ],
    }

    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(audit, f, indent=2)

    print(f"[OK] Wrote {OUT_PATH}")
    print(f"  player_globals: {audit['player_globals']}")
    print(f"  BsR refs: {audit['helper_players_to_refactor']['BsR_refs_count']}, Player(16..23) literals: {len(audit['helper_players_to_refactor']['Player_16_to_23_literals'])}")
    print(f"  bot array refs (case-sensitive): {len(audit['bot_arrays_case_sensitive']['DvR_HtR_NSR_IgR_hiR_doR'])}")
    print(f"  exitwhen==4: {audit['exitwhen_4_loops']['total']} ({audit['exitwhen_4_loops']['likely_player_loops']} likely player loops)")
    print(f"  <=3 bounds: {audit['le_3_bounds']['total']} ({audit['le_3_bounds']['likely_player_bounds']} likely player bounds)")
    print(f"  legacy_129_patcher.py 0..3 spots: {len(audit['legacy_129_patcher_0_to_3'])}")


if __name__ == "__main__":
    main()
