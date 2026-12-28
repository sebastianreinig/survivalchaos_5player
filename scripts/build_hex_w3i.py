#!/usr/bin/env python3
"""Build 6-player Hexagon war3map.w3i files (Reforged format 33 & Legacy format 25).

Reads pristine map/extract/war3map.w3i and docs/hex_6p_layout.json, preserves all
loading screen, prologue, fog, weather, water, sound, and trailing force/tech/upgrade
metadata verbatim, and expands the player/force tables to:
  - 12 players (0..5 human, 6..11 one lane bot per team): WC3 1.29/1.30 Classic lobbies offer 12 slots
    for this map (the 4P map shows 4 humans + 8 bots there), so the 6P map uses exactly 12
  - 6 forces (Red, Blue, Teal, Purple, Yellow, Orange), each [p, p+6]
  - Playable area / camera bounds from scripts/hex6p_geometry.py (150x130 cells inside the 160x160 grid)

Self-verifies both outputs with analyze_map.parse_w3i().
"""

import argparse
import json
import os
import struct
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from analyze_map import parse_w3i  # noqa: E402
import hex6p_geometry as geo  # noqa: E402

DEFAULT_BASE_W3I = os.path.join(REPO_ROOT, "map", "extract", "war3map.w3i")
DEFAULT_LAYOUT = os.path.join(REPO_ROOT, "docs", "hex_6p_layout.json")
DEFAULT_REFORGED_DIR = os.path.join(REPO_ROOT, "map", "work", "hex6p_reforged")
DEFAULT_LEGACY_DIR = os.path.join(REPO_ROOT, "map", "work", "hex6p_legacy")

NEW_MAP_NAME = "|cFF00FF00Survival Chaos Reborn v1.59c [6P Hex T15]|r"
NEW_REC_PLAYERS = "6"
LEGACY_EDITOR_VERSION = 6060   # 1.29.x World Editor (same as the 4P legacy build)
NUM_PLAYERS = 12


def read_cstr(data, off):
    end = data.find(b"\x00", off)
    if end < 0:
        raise ValueError(f"Unterminated string at offset {off}")
    return data[off:end], end + 1


def cstr(s):
    return s.encode("utf-8") + b"\x00"


def split_w3i_v33(data):
    """Splits pristine format-33 war3map.w3i into structural segments."""
    off = 0
    fmt, saves, ed_ver = struct.unpack_from("<III", data, off)
    off += 12
    if fmt != 33:
        raise ValueError(f"Expected format 33 base w3i, got {fmt}")
    game_ver = data[off : off + 16]
    off += 16

    name_b, off = read_cstr(data, off)
    author_b, off = read_cstr(data, off)
    desc_b, off = read_cstr(data, off)
    rec_b, off = read_cstr(data, off)

    # cam_bounds (8f) + cam_comp (4i) + playable_w/h (2i) + flags (u32) + tileset (1B)
    cam_and_flags_start = off
    off += 8 * 4 + 4 * 4 + 2 * 4
    flags_and_tileset = data[off : off + 5]
    off += 5

    # Middle block (loading screen, prologue, fog, weather, sound, light, water)
    mid_start = off
    off += 4  # loading preset
    _, off = read_cstr(data, off)  # loading model
    _, off = read_cstr(data, off)  # loading text
    _, off = read_cstr(data, off)  # loading title
    _, off = read_cstr(data, off)  # loading subtitle
    off += 4  # game_data_set
    _, off = read_cstr(data, off)  # prologue model
    _, off = read_cstr(data, off)  # prologue text
    _, off = read_cstr(data, off)  # prologue title
    _, off = read_cstr(data, off)  # prologue subtitle
    off += 4 + 12 + 4 + 4  # fog style, z1/z2/dens, fog rgba, weather id
    _, off = read_cstr(data, off)  # sound env
    off += 1 + 4  # light env + water rgba
    mid_block = data[mid_start:off]

    # v28/v31/v33 block before num_players
    v33_pre_start = off
    off += 12  # script_lang, supported_modes, game_data_ver
    # Locate num_players exactly (same heuristic as analyze_map.parse_w3i)
    np_off = None
    for skip in (0, 4, 8, 12, 16, 20):
        cand = off + skip
        if cand + 20 > len(data):
            break
        np_cand = struct.unpack_from("<I", data, cand)[0]
        if 1 <= np_cand <= 28:
            p_num, p_type, p_race, p_fixed = struct.unpack_from("<4I", data, cand + 4)
            if p_num <= 27 and p_type in (1, 2, 3, 4) and p_race in (0, 1, 2, 3, 4):
                np_off = cand
                break
    if np_off is None:
        raise ValueError("Could not locate num_players in war3map.w3i")
    v33_pre = data[v33_pre_start:np_off]

    # Skip existing players
    off = np_off
    num_players = struct.unpack_from("<I", data, off)[0]
    off += 4
    for _ in range(num_players):
        off += 16  # num, type, race, fixed_start
        _, off = read_cstr(data, off)
        off += 8 + 8 + 8  # x,y + ally_prio(2) + enemy_prio(2 for fmt>=31)

    # Skip existing forces
    num_forces = struct.unpack_from("<I", data, off)[0]
    off += 4
    for _ in range(num_forces):
        off += 8  # flags, mask
        _, off = read_cstr(data, off)

    # Everything after forces (upgrades, techs, random unit/item tables, etc.)
    tail = data[off:]
    return {
        "saves": saves,
        "editor_version": ed_ver,
        "game_ver": game_ver,
        "author": author_b,
        "description": desc_b,
        "flags_and_tileset": flags_and_tileset,
        "mid_block": mid_block,
        "v33_pre": v33_pre,
        "tail": tail,
        "orig_players": num_players,
        "orig_forces": num_forces,
        "orig_tail_len": len(tail),
    }


def build_w3i(parts, layout, fmt=33):
    cam = layout["map"]["camera_bounds"]  # [minx, miny, maxx, maxy]
    minx, miny, maxx, maxy = cam
    cam8 = struct.pack("<8f", minx, miny, maxx, maxy, minx, maxy, maxx, miny)
    cam_comp = struct.pack("<4i", *layout["map"]["camera_complement"])
    playable = struct.pack("<2i", *layout["map"]["playable_cells"])

    out = bytearray()
    if fmt == 33:
        out += struct.pack("<III", 33, parts["saves"], parts["editor_version"])
        out += parts["game_ver"]
    else:
        # Format 25 (WC3 Classic 1.29.2 / 1.30.4). Editor version must be >= 6060 (1.29 World Editor):
        # with 6059 (<= 1.28) WC3 runs the map in 12-player mode (lobby 0..11, neutrals = Player(12..15)).
        out += struct.pack("<III", 25, parts["saves"], LEGACY_EDITOR_VERSION)

    out += cstr(NEW_MAP_NAME)
    out += parts["author"] + b"\x00"
    out += parts["description"] + b"\x00"
    out += cstr(NEW_REC_PLAYERS)
    out += cam8 + cam_comp + playable
    out += parts["flags_and_tileset"]
    out += parts["mid_block"]

    if fmt == 33:
        out += parts["v33_pre"]

    # 12 players: 0..5 human, 6..11 lane bot of the team
    players_meta = layout["positions"]
    out += struct.pack("<I", NUM_PLAYERS)
    for role_idx, role_key in enumerate(("human", "bot")):
        for p in players_meta:
            slot = p["slots"][role_key]
            ptype = 1 if role_idx == 0 else 2
            prace = 0 if role_idx == 0 else 1
            pfixed = 1
            px, py = float(p["base"][0]), float(p["base"][1])
            pname = f"Player {slot}"
            out += struct.pack("<4I", slot, ptype, prace, pfixed)
            out += cstr(pname)
            out += struct.pack("<ffII", px, py, 0, 0)
            if fmt >= 31:
                out += struct.pack("<II", 0, 0)

    # 6 forces (flags=0x07: allied | allied victory | shared vision)
    out += struct.pack("<I", 6)
    for p in players_meta:
        s = p["slots"]
        mask = (1 << s["human"]) | (1 << s["bot"])
        out += struct.pack("<II", 0x07, mask)
        out += cstr(geo.FORCE_NAMES[p["g"]])

    out += parts["tail"]
    return bytes(out)


def main():
    parser = argparse.ArgumentParser(description="Build 6P Hexagon war3map.w3i for Reforged (v33) & Legacy (v25).")
    parser.add_argument("--base-w3i", default=DEFAULT_BASE_W3I)
    parser.add_argument("--layout", default=DEFAULT_LAYOUT)
    parser.add_argument("--reforged-dir", default=DEFAULT_REFORGED_DIR)
    parser.add_argument("--legacy-dir", default=DEFAULT_LEGACY_DIR)
    args = parser.parse_args()

    raw = open(args.base_w3i, "rb").read()
    layout = geo.build_layout()
    parts = split_w3i_v33(raw)
    print(f"[INFO] Base w3i split OK: players={parts['orig_players']}, forces={parts['orig_forces']}, v33_pre={len(parts['v33_pre'])}B, tail={parts['orig_tail_len']}B")

    for fmt, out_dir in ((33, args.reforged_dir), (25, args.legacy_dir)):
        os.makedirs(out_dir, exist_ok=True)
        w3i_bytes = build_w3i(parts, layout, fmt=fmt)
        out_path = os.path.join(out_dir, "war3map.w3i")
        with open(out_path, "wb") as f:
            f.write(w3i_bytes)
        parsed = parse_w3i(w3i_bytes)
        assert parsed["format"] == fmt, f"Format mismatch: {parsed['format']} != {fmt}"
        assert parsed["editor_version"] >= 6060, "editor version < 6060 -> WC3 12-player mode"
        assert len(parsed["players"]) == NUM_PLAYERS, f"Expected {NUM_PLAYERS} players, got {len(parsed['players'])}"
        assert len(parsed["forces"]) == 6, f"Expected 6 forces, got {len(parsed['forces'])}"
        assert parsed["playable_size"] == list(layout["map"]["playable_cells"])
        assert parsed["forces"][0]["slots"] == [0, 6]
        assert parsed["forces"][5]["slots"] == [5, 11]
        print(f"[OK] {out_path} ({len(w3i_bytes)} B, fmt={fmt}, players={NUM_PLAYERS}, forces=6, playable={parsed['playable_size']}, verified)")


if __name__ == "__main__":
    main()
