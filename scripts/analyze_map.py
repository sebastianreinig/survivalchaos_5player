#!/usr/bin/env python3
"""Read-only analyzer for Survival Chaos Reborn .w3x archives and extracted sources.

Parses HM3W header, war3map.w3i (format 25 and format 33), war3map.w3e (ver 11 & 12),
object data headers (w3u/w3a/w3t/w3b/w3d/w3h/w3q), war3map.doo, war3map.wpm, and
war3map.j (Wurst packages, post-1.26 natives by WC3 patch, Player() & 4-player hotspots).
"""

import argparse
import ctypes
import json
import os
import re
import struct
import sys
from collections import Counter, defaultdict

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
DEFAULT_MAP = os.path.join(REPO_ROOT, "map", "base", "SurvivalChaosReborn_v1.59c.w3x")
DEFAULT_EXTRACT = os.path.join(REPO_ROOT, "map", "extract")
STORMLIB_PATH = "/opt/homebrew/lib/libStorm.dylib"

FALLBACK_PATCH_MAP = {
    "BlzCreateDestructableWithSkin": "1.32.0",
    "BlzSetUnitSkin": "1.32.0",
    "BlzStartUnitAbilityCooldown": "1.32.0",
    "BlzGetEventIsAttack": "1.32.0",
    "SetEnemyStartLocPrioCount": "1.32.0",
    "ORIGIN_FRAME_SIMPLE_UI_PARENT": "1.32.0",
    "BlzFrameGetChildrenCount": "1.32.10",
    "BlzFrameGetChild": "1.32.10",
    "BlzGetAbilityId": "1.32.10",
    "BlzGetTriggerFrameValue": "1.31.1",
    "BlzGetUnitZ": "1.30.0",
    "BlzPlaySpecialEffect": "1.30.0",
    "ANIM_TYPE_DEATH": "1.30.0",
    "ANIM_TYPE_DECAY": "1.30.0",
}


def find_natives_patch_json():
    candidates = [
        os.environ.get("MAP_DOCTOR_DIR", ""),
        os.path.join(REPO_ROOT, "tools", "devos-map-doctor"),
        os.path.join(REPO_ROOT, "..", "hellhalt_map_dev", "tools", "devos-map-doctor"),
    ]
    for base in candidates:
        if not base:
            continue
        p = os.path.join(base, "doctor", "ref", "natives_patch.json")
        if os.path.isfile(p):
            return p
    return None


def load_patch_map():
    path = find_natives_patch_json()
    if not path:
        return dict(FALLBACK_PATCH_MAP), None
    with open(path, "r", encoding="utf-8") as f:
        patches = json.load(f).get("patches", {})
    sym_to_patch = {}
    for patch, syms in patches.items():
        for s in syms:
            if s not in sym_to_patch:
                sym_to_patch[s] = patch
    return sym_to_patch, path


def _load_storm():
    storm = ctypes.CDLL(STORMLIB_PATH)
    storm.SFileOpenArchive.argtypes = [ctypes.c_char_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.POINTER(ctypes.c_void_p)]
    storm.SFileOpenArchive.restype = ctypes.c_bool
    storm.SFileCloseArchive.argtypes = [ctypes.c_void_p]
    storm.SFileCloseArchive.restype = ctypes.c_bool
    storm.SFileOpenFileEx.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_uint32, ctypes.POINTER(ctypes.c_void_p)]
    storm.SFileOpenFileEx.restype = ctypes.c_bool
    storm.SFileGetFileSize.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint32)]
    storm.SFileGetFileSize.restype = ctypes.c_uint32
    storm.SFileReadFile.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint32, ctypes.POINTER(ctypes.c_uint32), ctypes.c_void_p]
    storm.SFileReadFile.restype = ctypes.c_bool
    storm.SFileCloseFile.argtypes = [ctypes.c_void_p]
    storm.SFileCloseFile.restype = ctypes.c_bool
    return storm


def read_archive_files(mpq_path, names):
    storm = _load_storm()
    h_mpq = ctypes.c_void_p()
    if not storm.SFileOpenArchive(mpq_path.encode("utf-8"), 0, 0x100, ctypes.byref(h_mpq)):
        raise RuntimeError(f"StormLib could not open {mpq_path}")
    out = {}
    try:
        for name in names:
            h_file = ctypes.c_void_p()
            if not storm.SFileOpenFileEx(h_mpq, name.encode("utf-8"), 0, ctypes.byref(h_file)):
                continue
            size = storm.SFileGetFileSize(h_file, None)
            buf = ctypes.create_string_buffer(size)
            rb = ctypes.c_uint32()
            if storm.SFileReadFile(h_file, buf, size, ctypes.byref(rb), None):
                out[name] = buf.raw[: rb.value]
            storm.SFileCloseFile(h_file)
    finally:
        storm.SFileCloseArchive(h_mpq)
    return out


def parse_hm3w(mpq_path):
    with open(mpq_path, "rb") as f:
        hdr = f.read(1024)
    magic = hdr[:4]
    if magic != b"HM3W":
        return {"valid": False, "magic": repr(magic)}
    name_end = hdr.find(b"\x00", 8)
    name = hdr[8:name_end].decode("utf-8", errors="replace")
    flags, max_players = struct.unpack_from("<II", hdr, name_end + 1)
    mpq_off = hdr.find(b"MPQ\x1a")
    mpq_info = {}
    if mpq_off >= 0:
        sig, hdr_sz, arch_sz, fmt_ver, sec_shift, hpos, bpos, hcnt, bcnt = struct.unpack_from(
            "<4sIIHHIIII", hdr, mpq_off
        )
        mpq_info = {
            "offset": mpq_off,
            "archive_size": arch_sz,
            "format_version": fmt_ver,
            "sector_size": 512 << sec_shift,
            "hash_table_entries": hcnt,
            "block_table_entries": bcnt,
        }
    return {
        "valid": True,
        "map_name": name,
        "flags": f"0x{flags:08x}",
        "max_players": max_players,
        "file_size": os.path.getsize(mpq_path),
        "mpq": mpq_info,
    }


def parse_w3i(data):
    """Parses war3map.w3i format 18/25 (Classic 1.29/1.30) and format 28/31/32/33 (Reforged)."""
    off = 0

    def u32():
        nonlocal off
        v = struct.unpack_from("<I", data, off)[0]
        off += 4
        return v

    def i32():
        nonlocal off
        v = struct.unpack_from("<i", data, off)[0]
        off += 4
        return v

    def f32():
        nonlocal off
        v = struct.unpack_from("<f", data, off)[0]
        off += 4
        return v

    def cstr():
        nonlocal off
        e = data.find(b"\x00", off)
        if e < 0:
            raise ValueError("Unterminated string in war3map.w3i")
        s = data[off:e].decode("utf-8", errors="replace")
        off = e + 1
        return s

    fmt = u32()
    saves = u32()
    editor_version = u32()
    game_version = None
    if fmt >= 28:
        game_version = [u32(), u32(), u32(), u32()]

    name = cstr()
    author = cstr()
    description = cstr()
    recommended_players = cstr()
    cam_bounds = [f32() for _ in range(8)]
    cam_comp = [i32() for _ in range(4)]
    playable_w = i32()
    playable_h = i32()
    flags = u32()
    tileset = data[off:off + 1].decode("latin1")
    off += 1

    loading_preset = i32()
    loading_model = cstr() if fmt >= 25 else None
    loading_text = cstr()
    loading_title = cstr()
    loading_subtitle = cstr()
    game_data_set = i32()
    prologue_model = cstr() if fmt >= 25 else None
    prologue_text = cstr()
    prologue_title = cstr()
    prologue_subtitle = cstr()

    fog_style = i32() if fmt >= 25 else 0
    if fmt >= 25:
        _fog_z1, _fog_z2, _fog_dens = f32(), f32(), f32()
        off += 4  # fog rgba
        off += 4  # weather id
        _sound_env = cstr()
        off += 1  # light env
        off += 4  # water rgba

    script_lang = None
    supported_modes = None
    game_data_ver = None
    if fmt >= 28:
        script_lang = u32()
    if fmt >= 31:
        supported_modes = u32()
        game_data_ver = u32()
    if fmt >= 33:
        # Format 33 (WC3 2.0+) carries additional 12 bytes before num_players
        # Probe until num_players is sane (1..28) and followed by a valid player entry.
        saved_off = off
        for skip in (0, 4, 8, 12, 16, 20):
            cand_off = saved_off + skip
            if cand_off + 20 > len(data):
                break
            np_cand = struct.unpack_from("<I", data, cand_off)[0]
            if 1 <= np_cand <= 28:
                p_num, p_type, p_race, p_fixed = struct.unpack_from("<4I", data, cand_off + 4)
                if p_num <= 27 and p_type in (1, 2, 3, 4) and p_race in (0, 1, 2, 3, 4):
                    off = cand_off
                    break

    num_players = u32()
    players = []
    for _ in range(num_players):
        p_num = u32()
        p_type = u32()
        p_race = u32()
        p_fixed = u32()
        p_name = cstr()
        px, py = f32(), f32()
        ally_lo, ally_hi = u32(), u32()
        if fmt >= 31:
            _el_lo, _el_hi = u32(), u32()
        players.append({
            "slot": p_num,
            "type": {1: "human", 2: "computer", 3: "neutral", 4: "rescuable"}.get(p_type, str(p_type)),
            "race": p_race,
            "fixed_start": p_fixed,
            "name": p_name,
            "start": [round(px, 1), round(py, 1)],
            "ally_prio": [f"0x{ally_lo:x}", f"0x{ally_hi:x}"],
        })

    num_forces = u32()
    forces = []
    for _ in range(num_forces):
        f_flags = u32()
        f_mask = u32()
        f_name = cstr()
        slots = [b for b in range(32) if f_mask & (1 << b)]
        forces.append({"name": f_name, "flags": f"0x{f_flags:02x}", "slots": slots})

    return {
        "format": fmt,
        "saves": saves,
        "editor_version": editor_version,
        "game_version": game_version,
        "name": name,
        "author": author,
        "description": description,
        "recommended_players": recommended_players,
        "playable_size": [playable_w, playable_h],
        "camera_bounds": cam_bounds,
        "camera_complement": cam_comp,
        "flags": f"0x{flags:08x}",
        "tileset": tileset,
        "loading_model": loading_model,
        "script_language": {0: "JASS", 1: "Lua"}.get(script_lang, "JASS") if script_lang is not None else "JASS",
        "supported_modes": f"0x{supported_modes:x}" if supported_modes is not None else None,
        "game_data_version": game_data_ver,
        "players": players,
        "forces": forces,
    }


def parse_w3e(data):
    sig, ver, main_ts, cust_ts = struct.unpack_from("<4sIcI", data, 0)
    pos = 13
    n_ground = struct.unpack_from("<I", data, pos)[0]
    pos += 4 + 4 * n_ground
    n_cliff = struct.unpack_from("<I", data, pos)[0]
    pos += 4 + 4 * n_cliff
    w, h, cx, cy = struct.unpack_from("<IIff", data, pos)
    pos += 16
    verts = w * h
    rem = len(data) - pos
    return {
        "signature": sig.decode("latin1", errors="replace"),
        "version": ver,
        "tileset": main_ts.decode("latin1", errors="replace"),
        "custom_tileset": cust_ts,
        "ground_tiles": n_ground,
        "cliff_tiles": n_cliff,
        "grid": [w, h],
        "cells": [w - 1, h - 1],
        "center_offset": [cx, cy],
        "bytes_per_vertex": round(rem / verts, 4) if verts else 0,
    }


def parse_object_header(data):
    ver, orig_cnt = struct.unpack_from("<II", data, 0)
    return {"version": ver, "original_table_entries": orig_cnt, "size": len(data)}


def analyze_jass(text):
    lines = text.splitlines()
    funcs = re.findall(r"^function\s+(\w+)\s+takes\b", text, re.M)
    g_start = text.find("globals")
    g_end = text.find("endglobals")
    global_lines = len(text[g_start:g_end].splitlines()) - 1 if g_start >= 0 and g_end > g_start else 0

    pkgs = sorted(set(re.findall(r"Could not initialize package ([A-Za-z0-9_]+)\.", text)))

    clean = re.sub(r'"(?:[^"\\\n]|\\.)*"|//[^\n]*', " ", text)
    tokens = Counter(re.findall(r"\b[A-Za-z_][A-Za-z0-9_]*\b", clean))
    sym_to_patch, patch_source = load_patch_map()

    by_patch = defaultdict(list)
    for sym, cnt in tokens.items():
        p = sym_to_patch.get(sym)
        if p and p not in ("1.00", "1.07", "1.13", "1.15", "1.17a", "1.18a", "1.24a", "1.24b", "1.26a"):
            by_patch[p].append((sym, cnt))

    patch_summary = {}
    for p in sorted(by_patch.keys()):
        items = sorted(by_patch[p], key=lambda x: (-x[1], x[0]))
        patch_summary[p] = {
            "unique_symbols": len(items),
            "total_occurrences": sum(c for _, c in items),
            "symbols": [{"name": s, "count": c} for s, c in items],
        }

    player_calls = {int(k): v for k, v in Counter(re.findall(r"\bPlayer\((\d+)\)", clean)).items()}
    four_player_loops = len(re.findall(r"exitwhen\s+\w+\s*(?:==|>=)\s*4\b", clean))
    four_player_bounds = len(re.findall(r"<=\s*3\b", clean))
    scrdy_hits = [i for i, l in enumerate(lines, 1) if '"SCRDY"' in l]

    cmds = Counter(re.findall(r'"(-[a-zA-Z][a-zA-Z0-9_]{0,18})"', text))

    return {
        "bytes": len(text.encode("utf-8")),
        "lines": len(lines),
        "functions": len(funcs),
        "duplicate_functions": sum(1 for _, c in Counter(funcs).items() if c > 1),
        "global_lines": global_lines,
        "wurst_packages_count": len(pkgs),
        "wurst_packages_sample": pkgs[:20],
        "patch_map_source": patch_source,
        "symbols_by_patch": patch_summary,
        "player_literal_calls": {str(k): player_calls[k] for k in sorted(player_calls)},
        "four_player_hotspots": {
            "exitwhen_eq_or_ge_4": four_player_loops,
            "le_3_checks": four_player_bounds,
            "scrdy_lines": scrdy_hits,
        },
        "chat_commands_top30": [{"cmd": k, "count": v} for k, v in cmds.most_common(30)],
    }


def analyze_map(mpq_path=DEFAULT_MAP, extract_dir=DEFAULT_EXTRACT):
    report = {
        "archive_path": mpq_path,
        "hm3w": parse_hm3w(mpq_path),
    }

    want = [
        "war3map.w3i", "war3map.w3e", "war3map.doo", "war3map.wpm",
        "war3map.w3u", "war3map.w3a", "war3map.w3t", "war3map.w3b",
        "war3map.w3d", "war3map.w3h", "war3map.w3q", "war3map.j",
    ]
    data = read_archive_files(mpq_path, want)

    if "war3map.w3i" in data:
        report["w3i"] = parse_w3i(data["war3map.w3i"])
    if "war3map.w3e" in data:
        report["w3e"] = parse_w3e(data["war3map.w3e"])
    if "war3map.doo" in data:
        d = data["war3map.doo"]
        report["doo"] = {
            "magic": d[:4].decode("latin1", errors="replace"),
            "version": struct.unpack_from("<I", d, 4)[0],
            "subversion": struct.unpack_from("<I", d, 8)[0],
            "count": struct.unpack_from("<I", d, 12)[0],
            "size": len(d),
        }
    if "war3map.wpm" in data:
        d = data["war3map.wpm"]
        report["wpm"] = {
            "magic": d[:4].decode("latin1", errors="replace"),
            "version": struct.unpack_from("<I", d, 4)[0],
            "dims": list(struct.unpack_from("<II", d, 8)),
            "size": len(d),
        }

    obj = {}
    for ext in ("w3u", "w3a", "w3t", "w3b", "w3d", "w3h", "w3q"):
        key = f"war3map.{ext}"
        if key in data:
            obj[ext] = parse_object_header(data[key])
    report["object_files"] = obj

    if "war3map.j" in data:
        report["jass"] = analyze_jass(data["war3map.j"].decode("utf-8", errors="replace"))

    if os.path.isdir(extract_dir):
        report["extract_dir"] = extract_dir

    return report


def print_summary(rep):
    h = rep["hm3w"]
    print(f"# Map Analysis: {h.get('map_name', '?')}")
    print(f"- File: `{os.path.basename(rep['archive_path'])}` ({h.get('file_size', 0):,} bytes)")
    print(f"- HM3W flags: `{h.get('flags')}` | max_players: `{h.get('max_players')}` | MPQ blocks: `{h.get('mpq', {}).get('block_table_entries')}`")
    if "w3i" in rep:
        w = rep["w3i"]
        print(f"- `war3map.w3i`: format `{w['format']}`, editor `{w['editor_version']}`, game `{w['game_version']}`, modes `{w['supported_modes']}`, playable `{w['playable_size']}`, players `{len(w['players'])}`, forces `{len(w['forces'])}`")
        for f in w["forces"]:
            print(f"  - Force `{f['name']}`: slots `{f['slots']}`")
    if "w3e" in rep:
        e = rep["w3e"]
        print(f"- `war3map.w3e`: ver `{e['version']}`, grid `{e['grid'][0]}x{e['grid'][1]}` ({e['bytes_per_vertex']} B/vert), tileset `{e['tileset']}`")
    if "object_files" in rep:
        parts = [f"{k}=v{v['version']}({v['original_table_entries']})" for k, v in rep["object_files"].items()]
        print(f"- Objects: {', '.join(parts)}")
    if "jass" in rep:
        j = rep["jass"]
        print(f"- `war3map.j`: {j['lines']:,} lines, {j['functions']:,} functions (dups={j['duplicate_functions']}), {j['global_lines']:,} global lines, {j['wurst_packages_count']} Wurst packages")
        print("- Symbols introduced after 1.26a:")
        for p, info in j["symbols_by_patch"].items():
            top = ", ".join(x["name"] for x in info["symbols"][:6])
            print(f"  - Patch `{p}`: {info['unique_symbols']} unique / {info['total_occurrences']} occ. (e.g. {top})")
        hp = j["four_player_hotspots"]
        print(f"- 4-player hotspots: `exitwhen ==/>=4`={hp['exitwhen_eq_or_ge_4']}, `<=3`={hp['le_3_checks']}, `SCRDY` lines={hp['scrdy_lines']}")


def main():
    parser = argparse.ArgumentParser(description="Analyze a Survival Chaos Reborn .w3x archive")
    parser.add_argument("map_path", nargs="?", default=DEFAULT_MAP, help="Path to .w3x archive")
    parser.add_argument("--json", action="store_true", help="Output JSON report")
    args = parser.parse_args()

    rep = analyze_map(args.map_path)
    if args.json:
        print(json.dumps(rep, indent=2))
    else:
        print_summary(rep)


if __name__ == "__main__":
    main()
