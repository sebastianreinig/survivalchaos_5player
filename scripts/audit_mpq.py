#!/usr/bin/env python3
"""Post-build StormLib MPQ integrity verifier for Survival Chaos Reborn .w3x archives.

Supports:
  --target reforged     Reforged / Patch 2.0/3.0 dev archive checks
  --target legacy-129   Patch 1.29.2 / 1.30.4 Classic archive checks
                        (w3i v25, w3e v11, object files v<=2, MDX <=v800, 0 DDS)
"""

import argparse
import ctypes
import hashlib
import json
import os
import re
import struct
import sys
import zlib

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
STORMLIB_PATH = "/opt/homebrew/lib/libStorm.dylib"

DEFAULT_REFORGED = os.path.join(REPO_ROOT, "map", "publish", "SurvivalChaosReborn_v1.59c_DEV_REFORGED.w3x")
DEFAULT_LEGACY = os.path.join(REPO_ROOT, "map", "publish", "SurvivalChaosReborn_v1.59c_LEGACY_129_130.w3x")

CRLF_FILES = [
    "war3map.wts",
    "war3mapSkin.txt",
    "war3mapMisc.txt",
    "Units\\AbilityData.slk",
    "Units\\CampaignAbilityFunc.txt",
]
OBJECT_EXTS = ("w3u", "w3a", "w3t", "w3b", "w3d", "w3h", "w3q")
LEVEL_OBJECT_EXTS = {"w3a", "w3d", "w3q"}
LEGACY_OBJ_STR_LIMIT = 1000


def _check_obj_string_lengths(raw_bytes, ext, limit=LEGACY_OBJ_STR_LIMIT):
    """Parses a v2 WC3 object file and verifies all NUL-terminated strings are <= limit bytes."""
    if len(raw_bytes) < 4:
        return 0, [f"war3map.{ext}: truncated header ({len(raw_bytes)} B)"]
    ver = struct.unpack_from("<I", raw_bytes, 0)[0]
    if ver > 2:
        return 0, [f"war3map.{ext}: expected v<=2 for legacy string scan, got v{ver}"]
    is_lvl = ext in LEVEL_OBJECT_EXTS
    off = 4
    max_len = 0
    violations = []
    for tname in ("orig", "custom"):
        if off + 4 > len(raw_bytes):
            return max_len, [f"war3map.{ext}: truncated {tname} count at {off:#x}"]
        n_obj = struct.unpack_from("<I", raw_bytes, off)[0]
        off += 4
        for oi in range(n_obj):
            if off + 12 > len(raw_bytes):
                return max_len, [f"war3map.{ext}: truncated {tname}[{oi}] header at {off:#x}"]
            oid = raw_bytes[off : off + 4].decode("latin1")
            nid = raw_bytes[off + 4 : off + 8].decode("latin1")
            n_mod = struct.unpack_from("<I", raw_bytes, off + 8)[0]
            off += 12
            for mi in range(n_mod):
                if off + 8 > len(raw_bytes):
                    return max_len, [f"war3map.{ext}: truncated mod {mi} in {oid}/{nid}"]
                fid = raw_bytes[off : off + 4].decode("latin1")
                vtype = struct.unpack_from("<I", raw_bytes, off + 4)[0]
                off += 8
                if is_lvl:
                    off += 8
                if vtype in (0, 1, 2):
                    off += 4
                elif vtype == 3:
                    z = raw_bytes.find(b"\x00", off)
                    if z < 0:
                        return max_len, [f"war3map.{ext}: unterminated string in {oid}/{nid}.{fid}"]
                    slen = z - off
                    if slen > max_len:
                        max_len = slen
                    if slen > limit:
                        violations.append(f"{tname} #{oi} {oid}/{nid}.{fid}: {slen} B > {limit} B")
                    off = z + 1
                else:
                    return max_len, [f"war3map.{ext}: invalid vtype={vtype} in {oid}/{nid}.{fid}"]
                off += 4
    if off != len(raw_bytes):
        return max_len, [f"war3map.{ext}: trailing bytes ({len(raw_bytes) - off} B)"]
    return max_len, violations


def _load_stormlib():
    if not os.path.exists(STORMLIB_PATH):
        raise FileNotFoundError(f"StormLib not found at {STORMLIB_PATH} (run: brew install stormlib)")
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


def read_mpq_file(storm, h_mpq, inner_name):
    h_file = ctypes.c_void_p()
    if not storm.SFileOpenFileEx(h_mpq, inner_name.encode("utf-8"), 0, ctypes.byref(h_file)):
        return None
    size = storm.SFileGetFileSize(h_file, None)
    if size == 0:
        storm.SFileCloseFile(h_file)
        return b""
    buf = ctypes.create_string_buffer(size)
    read_bytes = ctypes.c_uint32()
    ok = storm.SFileReadFile(h_file, buf, size, ctypes.byref(read_bytes), None)
    storm.SFileCloseFile(h_file)
    if not ok:
        return None
    return buf.raw[: read_bytes.value]


def _has_non_crlf(raw_bytes):
    return b"\n" in raw_bytes.replace(b"\r\n", b"")


def check_slk_bounds(name, raw_bytes):
    """Handles BOTH B;Y<rows>;X<cols>;D... and B;X<cols>;Y<rows>;D... SYLK headers."""
    lines = raw_bytes.decode("latin1", errors="ignore").splitlines()
    bx = by = dy = dx = None
    max_x = max_y = 0
    y_re = re.compile(r";Y(\d+)")
    x_re = re.compile(r";X(\d+)")
    d_re = re.compile(r";D0 0 (\d+) (\d+)")
    for line in lines:
        if line.startswith("B;"):
            mx = x_re.search(line)
            my = y_re.search(line)
            if mx:
                bx = int(mx.group(1))
            if my:
                by = int(my.group(1))
            md = d_re.search(line)
            if md:
                dy, dx = int(md.group(1)), int(md.group(2))
        elif line.startswith("C;"):
            my = y_re.search(line)
            mx = x_re.search(line)
            if my:
                max_y = max(max_y, int(my.group(1)))
            if mx:
                max_x = max(max_x, int(mx.group(1)))
    if bx is None or by is None:
        return f"{name}: missing B;X/Y bounds header"
    if by < max_y or bx < max_x:
        return f"{name}: SYLK bounds too small B;X{bx};Y{by} vs max X{max_x} Y{max_y}"
    if dy is not None and dx is not None and (dy != by - 1 or dx != bx - 1):
        return f"{name}: SYLK D bounds mismatch D0 0 {dy} {dx} vs B;X{bx};Y{by}"
    return None


def _scan_asset_refs(storm, h_mpq):
    """Scans core files + (listfile) for .mdx/.dds entries inside the archive."""
    candidates = set()
    lf = read_mpq_file(storm, h_mpq, "(listfile)")
    if lf:
        for line in lf.decode("utf-8", errors="replace").splitlines():
            s = line.strip()
            if s.lower().endswith((".mdx", ".dds")):
                candidates.add(s)
    path_re = re.compile(rb'([A-Za-z0-9_\-./\\ ]+\.(?:mdx|mdl|dds))', re.I)
    for fn in ["war3map.j", "war3mapSkin.txt", "war3map.w3i", "war3map.w3u", "war3map.w3a", "war3map.w3t", "war3map.w3b", "war3map.w3d", "war3map.w3h", "war3map.w3q"]:
        d = read_mpq_file(storm, h_mpq, fn)
        if not d:
            continue
        for m in path_re.finditer(d):
            s = m.group(1).decode("latin1", errors="ignore").strip().replace("\\\\", "\\").replace("/", "\\")
            if len(s) < 200:
                candidates.add(s)
                if s.lower().endswith(".mdl"):
                    candidates.add(s[:-4] + ".mdx")
                if not s.lower().startswith("war3mapimported\\"):
                    candidates.add("war3mapImported\\" + s)

    seen = set()
    mdx_v_gt_800 = []
    dds_present = []
    mdx_checked = 0
    for c in sorted(candidates):
        key = c.lower()
        if key in seen:
            continue
        if not (key.endswith(".mdx") or key.endswith(".dds")):
            continue
        data = read_mpq_file(storm, h_mpq, c)
        if data is None:
            continue
        seen.add(key)
        if key.endswith(".dds"):
            dds_present.append(c)
        elif key.endswith(".mdx") and data[:4] == b"MDLX":
            mdx_checked += 1
            vp = data.find(b"VERS")
            if vp != -1 and vp + 12 <= len(data):
                mv = struct.unpack_from("<I", data, vp + 8)[0]
                if mv > 800:
                    mdx_v_gt_800.append((c, mv))
    return mdx_checked, mdx_v_gt_800, dds_present


def audit_archive(mpq_path, target="reforged", verbose=True):
    errors = []
    warnings = []
    if not os.path.isfile(mpq_path):
        print(f"[FAIL] Archive not found: {mpq_path}")
        return False, {"errors": ["Archive not found"]}

    with open(mpq_path, "rb") as f:
        archive_bytes = f.read()
    if archive_bytes[:4] != b"HM3W":
        errors.append(f"Missing 512-byte HM3W header (magic={archive_bytes[:4]!r})")

    storm = _load_stormlib()
    h_mpq = ctypes.c_void_p()
    if not storm.SFileOpenArchive(mpq_path.encode("utf-8"), 0, 0x100, ctypes.byref(h_mpq)):
        print(f"[FAIL] StormLib failed to open archive: {mpq_path}")
        return False, {"errors": ["StormLib open failed"]}

    details = {}
    try:
        wj = read_mpq_file(storm, h_mpq, "war3map.j")
        if wj is None or len(wj) == 0:
            errors.append("Missing or empty war3map.j inside MPQ")
        else:
            details["war3map_j_bytes"] = len(wj)

        for rel in CRLF_FILES:
            data = read_mpq_file(storm, h_mpq, rel)
            if data is None:
                errors.append(f"Missing {rel} inside MPQ")
            elif _has_non_crlf(data):
                errors.append(f"{rel} contains non-CRLF line endings")

        ad = read_mpq_file(storm, h_mpq, "Units\\AbilityData.slk")
        ad_cols = None
        if ad is not None:
            b_err = check_slk_bounds("Units\\AbilityData.slk", ad)
            if b_err:
                errors.append(b_err)
            for line in ad.decode("latin1", errors="ignore").splitlines():
                if line.startswith("B;"):
                    mx = re.search(r";X(\d+)", line)
                    if mx:
                        ad_cols = int(mx.group(1))
                    break
        details["ability_slk_cols"] = ad_cols

        w3i = read_mpq_file(storm, h_mpq, "war3map.w3i")
        w3i_fmt = struct.unpack_from("<I", w3i, 0)[0] if w3i and len(w3i) >= 4 else None
        details["w3i_format"] = w3i_fmt
        w3i_editor = struct.unpack_from("<I", w3i, 8)[0] if w3i and len(w3i) >= 12 else None
        details["w3i_editor_version"] = w3i_editor

        w3e = read_mpq_file(storm, h_mpq, "war3map.w3e")
        w3e_ver = struct.unpack_from("<I", w3e, 4)[0] if w3e and len(w3e) >= 8 else None
        details["w3e_version"] = w3e_ver

        obj_vers = {}
        for ext in OBJECT_EXTS:
            d = read_mpq_file(storm, h_mpq, f"war3map.{ext}")
            if d and len(d) >= 4:
                obj_vers[ext] = struct.unpack_from("<I", d, 0)[0]
        details["object_versions"] = obj_vers

        is_legacy = target in ("legacy-129", "legacy")
        if is_legacy:
            if w3i_fmt != 25:
                errors.append(f"Legacy 1.29/1.30 requires war3map.w3i format 25, got {w3i_fmt}")
            # editor version <= 6059 (1.28 WE) makes 1.29+ run the map in 12-player mode
            if w3i_editor is None or w3i_editor < 6060:
                errors.append(f"Legacy 1.29/1.30 requires war3map.w3i editor version >= 6060 (24-player mode), got {w3i_editor}")
            if w3e_ver != 11:
                errors.append(f"Legacy 1.29/1.30 requires war3map.w3e version 11, got {w3e_ver}")
            for ext, ver in obj_vers.items():
                if ver > 2:
                    errors.append(f"Legacy 1.29/1.30 requires war3map.{ext} version <= 2, got {ver}")
            if ad_cols is None or ad_cols > 96:
                errors.append(
                    f"Legacy 1.29/1.30 requires Units\\AbilityData.slk <= 96 columns "
                    f"(hardcoded 97-dword SLKRow stride), got {ad_cols}"
                )
            obj_max_str = 0
            obj_str_violations = []
            for ext in OBJECT_EXTS:
                d = read_mpq_file(storm, h_mpq, f"war3map.{ext}")
                if not d:
                    continue
                ml, viol = _check_obj_string_lengths(d, ext, limit=LEGACY_OBJ_STR_LIMIT)
                if ml > obj_max_str:
                    obj_max_str = ml
                obj_str_violations.extend(viol)
            details["object_max_str_len"] = obj_max_str
            details["object_str_violations"] = obj_str_violations
            if obj_str_violations:
                errors.append(
                    f"Legacy object string limit exceeded ({len(obj_str_violations)} violation(s), max={obj_max_str} B): "
                    f"{obj_str_violations[:3]}"
                )
            mdx_checked, mdx_gt800, dds_found = _scan_asset_refs(storm, h_mpq)
            details["mdx_checked"] = mdx_checked
            details["mdx_gt_800"] = mdx_gt800
            details["dds_present"] = dds_found
            if mdx_gt800:
                errors.append(f"Legacy archive contains {len(mdx_gt800)} MDX > v800: {mdx_gt800[:5]}")
            if dds_found:
                warnings.append(f"Legacy archive still contains {len(dds_found)} referenced DDS file(s): {dds_found}")
        else:
            if w3i_fmt is None or w3i_fmt < 28:
                errors.append(f"Reforged archive expected war3map.w3i format >= 28, got {w3i_fmt}")
    finally:
        storm.SFileCloseArchive(h_mpq)

    crc_hex = f"{zlib.crc32(archive_bytes) & 0xffffffff:08x}"
    sha1_hex = hashlib.sha1(archive_bytes).hexdigest()
    details.update({
        "size": len(archive_bytes),
        "checksum": crc_hex,
        "sha1": sha1_hex,
        "errors": errors,
        "warnings": warnings,
    })

    if verbose:
        print("=" * 72)
        print(f"MPQ AUDIT [{target}]: {mpq_path} ({len(archive_bytes):,} bytes)")
        if errors:
            for e in errors:
                print(f"  [FAIL] {e}")
        else:
            print("  [OK] HM3W header intact")
            print(f"  [OK] war3map.j present ({details.get('war3map_j_bytes', 0):,} bytes)")
            print("  [OK] CRLF clean on WTS/Skin/Misc/AbilityData.slk/CampaignAbilityFunc.txt")
            print(f"  [OK] Units\\AbilityData.slk SYLK B;X/Y bounds valid (cols={details.get('ability_slk_cols')})")
            print(f"  [OK] w3i fmt={details['w3i_format']}, w3e ver={details['w3e_version']}, objects={details['object_versions']}")
            if target in ("legacy-129", "legacy"):
                print(
                    f"  [OK] Legacy object string limit: max={details.get('object_max_str_len', 0)} B "
                    f"(<= {LEGACY_OBJ_STR_LIMIT} B across 7 object files)"
                )
                print(f"  [OK] Legacy asset check: {details.get('mdx_checked', 0)} MDX checked, {len(details.get('mdx_gt_800', []))} > v800, {len(details.get('dds_present', []))} DDS")
        for w in warnings:
            print(f"  [WARN] {w}")
        print(json.dumps({"checksum": crc_hex, "sha1": sha1_hex}, indent=2))
        print("=" * 72)

    return len(errors) == 0, details


def main():
    parser = argparse.ArgumentParser(description="Verify built .w3x MPQ integrity via StormLib")
    parser.add_argument("mpq_path", nargs="?", default=None, help="Path to .w3x archive")
    parser.add_argument("--target", choices=("reforged", "legacy-129", "legacy"), default="reforged")
    args = parser.parse_args()
    path = args.mpq_path or (DEFAULT_LEGACY if args.target in ("legacy-129", "legacy") else DEFAULT_REFORGED)
    ok, _ = audit_archive(path, target=args.target, verbose=True)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
