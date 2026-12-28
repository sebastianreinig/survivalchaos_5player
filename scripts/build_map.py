#!/usr/bin/env python3
"""Build pipeline for Survival Chaos Reborn v1.59c (Reforged & Legacy 1.29/1.30).

Targets:
  reforged    Single-pass StormLib delta injection from map/extract/ into a copy
              of pristine SurvivalChaosReborn_v1.59c.w3x
              -> map/publish/SurvivalChaosReborn_v1.59c_DEV_REFORGED.w3x
  legacy-129  Staging Reforged build -> devos-map-doctor 1.29.2 downport
              (w3i v33->v25, w3e v12->v11, w3t/w3b/w3d v3->v2, MDX v1200->v800,
               DDS->BLP, JASS 1.29.2 shims) + SCRDY startup-gate patch + pjass 1.29
              -> map/publish/SurvivalChaosReborn_v1.59c_LEGACY_129_130.w3x
  both        Builds both targets.

Never modifies the pristine base archive SurvivalChaosReborn_v1.59c.w3x.
"""

import argparse
import ctypes
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from analyze_map import parse_w3e, parse_w3i  # noqa: E402
from audit_mpq import LEVEL_OBJECT_EXTS, OBJECT_EXTS, audit_archive, check_slk_bounds, read_mpq_file  # noqa: E402
from extract_map import DEFAULT_BASE_MAP, DEFAULT_OUT_DIR, MANIFEST_NAME, STORMLIB_PATH  # noqa: E402
from legacy_129_patcher import apply_legacy_129_runtime  # noqa: E402
from validate_map import run_pjass, validate_all  # noqa: E402

PUBLISH_DIR = os.path.join(REPO_ROOT, "map", "publish")
WORK_DIR = os.path.join(REPO_ROOT, "map", "work")
REFORGED_OUT = os.path.join(PUBLISH_DIR, "SurvivalChaosReborn_v1.59c_DEV_REFORGED.w3x")
LEGACY_OUT = os.path.join(PUBLISH_DIR, "SurvivalChaosReborn_v1.59c_LEGACY_129_130.w3x")
HEX6P_REFORGED_WORK = os.path.join(WORK_DIR, "hex6p_reforged")
HEX6P_LEGACY_WORK = os.path.join(WORK_DIR, "hex6p_legacy")
HEX6P_REFORGED_OUT = os.path.join(PUBLISH_DIR, "SurvivalChaosReborn_v1.59c_6P_HEX_REFORGED.w3x")
HEX6P_LEGACY_OUT = os.path.join(PUBLISH_DIR, "SurvivalChaosReborn_v1.59c_6P_HEX_LEGACY_129_130.w3x")
HEX6P_STATIC_FILES = (
    "war3map.w3i",
    "war3map.w3e",
    "war3map.wpm",
    "war3map.shd",
    "war3map.doo",
    "war3mapPreview.tga",
    "war3mapMap.blp",
)

MPQ_FILE_REPLACEEXISTING = 0x80000000
MPQ_FILE_COMPRESS = 0x00000200
MPQ_COMPRESSION_ZLIB = 0x02


def _load_stormlib():
    if not os.path.exists(STORMLIB_PATH):
        raise FileNotFoundError(f"StormLib not found at {STORMLIB_PATH} (run: brew install stormlib)")
    storm = ctypes.CDLL(STORMLIB_PATH)
    storm.SFileOpenArchive.argtypes = [ctypes.c_char_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.POINTER(ctypes.c_void_p)]
    storm.SFileOpenArchive.restype = ctypes.c_bool
    storm.SFileAddFileEx.argtypes = [
        ctypes.c_void_p, ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_uint32
    ]
    storm.SFileAddFileEx.restype = ctypes.c_bool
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


def inject_files(mpq_path, file_pairs):
    """Injects (local_path, mpq_inner_path) pairs into mpq_path.

    Tries StormLib first for standard archives. Protected maps (such as
    SurvivalChaosReborn_v1.59c.w3x, flagged read_only with hdr_sz=0x200102)
    reject StormLib writes with error 1; in that case, falls back cleanly to
    devos-map-doctor's mpqadd.add_files().
    """
    if not file_pairs:
        return
    storm = _load_stormlib()
    h_mpq = ctypes.c_void_p()
    storm_ok = False
    if storm.SFileOpenArchive(mpq_path.encode("utf-8"), 0, 0, ctypes.byref(h_mpq)):
        try:
            storm_ok = True
            for local_path, inner_name in file_pairs:
                ok = storm.SFileAddFileEx(
                    h_mpq,
                    local_path.encode("utf-8"),
                    inner_name.encode("utf-8"),
                    MPQ_FILE_REPLACEEXISTING | MPQ_FILE_COMPRESS,
                    MPQ_COMPRESSION_ZLIB,
                    MPQ_COMPRESSION_ZLIB,
                )
                if not ok:
                    storm_ok = False
                    break
        finally:
            storm.SFileCloseArchive(h_mpq)

    if storm_ok:
        return

    doc_dir, py_bin = resolve_doctor()
    print(f"[INFO] StormLib write rejected (protected MPQ); injecting {len(file_pairs)} file(s) via mpqadd...")
    repl_spec = [(inner_name, local_path) for local_path, inner_name in file_pairs]
    helper = (
        "import json, sys\n"
        "sys.path.insert(0, sys.argv[1])\n"
        "from doctor.mpq import mpqadd\n"
        "mpq_path = sys.argv[2]\n"
        "pairs = json.loads(sys.argv[3])\n"
        "repl = [(name, open(path, 'rb').read()) for name, path in pairs]\n"
        "mpqadd.add_files(mpq_path, repl, log=lambda *a: None)\n"
    )
    proc = subprocess.run(
        [py_bin, "-c", helper, doc_dir, mpq_path, json.dumps(repl_spec)],
        cwd=doc_dir,
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"mpqadd injection failed:\n{proc.stderr or proc.stdout}")


def _fix_buttonpos_bytes(raw_bytes):
    """Normalizes half-written Buttonpos=,N -> Buttonpos=0,N and Buttonpos=N, -> Buttonpos=N,0."""
    text = raw_bytes.decode("latin1")
    text, c1 = re.subn(r"(?im)^(Buttonpos\s*=\s*),(\d+)(\r?)$", r"\g<1>0,\g<2>\g<3>", text)
    text, c2 = re.subn(r"(?im)^(Buttonpos\s*=\s*)(\d+),(\r?)$", r"\g<1>\g<2>,0\g<3>", text)
    return text.encode("latin1"), c1 + c2


def _collect_delta_pairs(extract_dir, tmp_dir, fix_30_buttonpos=False):
    """Collects only files that differ from MANIFEST.json (plus optional Buttonpos fix)."""
    manifest_path = os.path.join(extract_dir, MANIFEST_NAME)
    with open(manifest_path, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    pairs = []
    for rel_path, meta in manifest["files"].items():
        local_path = os.path.join(extract_dir, rel_path)
        mpq_name = meta.get("mpq_path", rel_path.replace("/", "\\"))
        if fix_30_buttonpos and mpq_name.lower() == "units\\campaignabilityfunc.txt":
            raw = open(local_path, "rb").read()
            fixed, count = _fix_buttonpos_bytes(raw)
            if count > 0:
                fixed_path = os.path.join(tmp_dir, "CampaignAbilityFunc.txt")
                with open(fixed_path, "wb") as out:
                    out.write(fixed)
                print(f"[INFO] Normalized {count} half-written Buttonpos entries in temp copy of CampaignAbilityFunc.txt")
                pairs.append((fixed_path, mpq_name))
                continue
        cur_sha1 = hashlib.sha1(open(local_path, "rb").read()).hexdigest()
        if cur_sha1 != meta["sha1"]:
            pairs.append((local_path, mpq_name))
    return pairs


def resolve_doctor():
    candidates = [
        os.environ.get("MAP_DOCTOR_DIR", ""),
        os.path.join(REPO_ROOT, "tools", "devos-map-doctor"),
        os.path.join(REPO_ROOT, "..", "hellhalt_map_dev", "tools", "devos-map-doctor"),
    ]
    for base in candidates:
        if not base:
            continue
        entry = os.path.join(base, "doctor", "port", "version_port.py")
        if os.path.isfile(entry):
            venv_py = os.path.join(base, ".venv", "bin", "python")
            py_bin = venv_py if os.path.isfile(venv_py) else sys.executable
            return base, py_bin
    raise RuntimeError(
        "devos-map-doctor not found for 1.29.2 downport. "
        "Run: bash scripts/setup_tools.sh --with-doctor or set MAP_DOCTOR_DIR."
    )


def patch_scrdy_gate(jass_text):
    """Structurally locates the SCRDY startup-gate function and bypasses the sync wait.

    Matches the enclosing function containing BlzSendSyncData("SCRDY", ...) so it
    does not depend on obfuscated identifiers if recompiled, while verifying the
    expected boolean return type.
    """
    if "/*SCRDY_BYPASS*/" in jass_text or "// [LEGACY-129] SCRDY startup gate bypassed" in jass_text:
        return jass_text, False, "already patched"

    # Match any function returning boolean that calls BlzSendSyncData("SCRDY"
    # Note: version_downport stubs BlzSendSyncData as a generated function call with the same args.
    marker_idx = jass_text.find('"SCRDY"')
    if marker_idx < 0:
        raise RuntimeError("Could not locate 'SCRDY' literal in downported war3map.j")

    # Specifically locate the function that sends "SCRDY" (not the init trigger registration)
    send_matches = list(re.finditer(r'BlzSendSyncData\([^)]*"SCRDY"|"SCRDY"\s*,\s*"1:startup"', jass_text))
    if not send_matches:
        raise RuntimeError('Could not locate SCRDY send call ("SCRDY","1:startup") in war3map.j')
    if len(send_matches) > 1:
        raise RuntimeError(f"Expected 1 SCRDY send call, found {len(send_matches)}")

    pos = send_matches[0].start()
    fn_start = jass_text.rfind("\nfunction ", 0, pos)
    if fn_start < 0:
        raise RuntimeError("Could not find enclosing function start for SCRDY gate")
    fn_start += 1
    fn_end = jass_text.find("\nendfunction", pos)
    if fn_end < 0:
        raise RuntimeError("Could not find enclosing endfunction for SCRDY gate")
    fn_end += len("\nendfunction")

    orig_fn = jass_text[fn_start:fn_end]
    header_match = re.match(r"function\s+(\w+)\s+takes\s+nothing\s+returns\s+boolean\b", orig_fn)
    if not header_match:
        raise RuntimeError(f"Unexpected SCRDY gate signature: {orig_fn.splitlines()[0]}")
    fn_name = header_match.group(1)

    # Extract the ready bool (hcT) and preparing bool (Rs) structurally from the function body
    # Original pattern:
    #   if not Rs then
    #   return false
    #   endif
    #   ...
    #   if (not hcT)and(not FeT) ...
    #   ...
    #   return hcT
    m_rs = re.search(r"if\s+not\s+(\w+)\s+then\s+return\s+false\s+endif", orig_fn)
    m_ret = re.search(r"\nreturn\s+(\w+)\s*\nendfunction$", orig_fn)
    if not m_rs or not m_ret:
        raise RuntimeError(f"Unexpected SCRDY gate body in function {fn_name}:\n{orig_fn}")

    rs_var = m_rs.group(1)
    hct_var = m_ret.group(1)

    patched_fn = (
        f"function {fn_name} takes nothing returns boolean\n"
        f"// [LEGACY-129] SCRDY startup gate bypassed (no BlzSendSyncData on 1.29/1.30)\n"
        f"if not {rs_var} then\n"
        f"return false\n"
        f"endif\n"
        f"set {hct_var}=true\n"
        f"return true\n"
        f"endfunction"
    )
    new_text = jass_text[:fn_start] + patched_fn + jass_text[fn_end:]
    return new_text, True, f"patched {fn_name} (prep={rs_var}, ready={hct_var})"


CLASSIC_ABILITY_SLK_COLS_95 = (
    "alias", "code", "comments", "version", "useInEditor",
    "hero", "item", "sort", "race", "checkDep",
    "levels", "reqLevel", "levelSkip", "priority",
) + tuple(
    col
    for lvl in (1, 2, 3, 4)
    for col in (
        f"targs{lvl}", f"Cast{lvl}", f"Dur{lvl}", f"HeroDur{lvl}",
        f"Cool{lvl}", f"Cost{lvl}", f"Area{lvl}", f"Rng{lvl}",
        f"DataA{lvl}", f"DataB{lvl}", f"DataC{lvl}", f"DataD{lvl}",
        f"DataE{lvl}", f"DataF{lvl}", f"DataG{lvl}", f"DataH{lvl}", f"DataI{lvl}",
        f"UnitID{lvl}", f"BuffID{lvl}", f"EfctID{lvl}",
    )
) + ("InBeta",)


def downport_ability_data_slk_95(raw_bytes):
    """Downports Reforged 202-col Units\\AbilityData.slk to Classic 1.29/1.30 95-col schema.

    WC3 1.30.1 has a hardcoded 97-dword SLKRow stride (count + 96 cell ptrs); keeping the
    202-column Reforged table overflows SLKRow and crashes CSLKFile::GetCell with NULL read.
    Preserves latin1 encoding, Windows CRLF line endings, and exact B;X95;Y<rows>;D0 bounds.
    """
    assert len(CLASSIC_ABILITY_SLK_COLS_95) == 95
    lines = raw_bytes.decode("latin1").splitlines()

    # Pass 1: read exact row-1 (Y1) column headers
    cur_y = 0
    row1 = {}
    for line in lines:
        if not line.startswith("C;"):
            continue
        my = re.search(r";Y(\d+)", line)
        if my:
            cur_y = int(my.group(1))
        if cur_y > 1:
            break
        if cur_y == 1:
            mx = re.search(r";X(\d+)", line)
            mk = re.search(r';K"([^"]*)"', line)
            if mx and mk:
                row1[int(mx.group(1))] = mk.group(1)

    name_to_old_x = {name: x for x, name in row1.items()}
    missing = [name for name in CLASSIC_ABILITY_SLK_COLS_95 if name not in name_to_old_x]
    if missing:
        raise ValueError(f"Units\\AbilityData.slk missing Classic columns: {missing}")
    old_to_new_x = {name_to_old_x[name]: idx for idx, name in enumerate(CLASSIC_ABILITY_SLK_COLS_95, 1)}

    # Pass 2: rewrite B-header and filter/remap C-records while preserving CRLF & row Y markers
    out_lines = []
    cur_y = 0
    emitted_y = 0
    max_y = 0
    kept_cells = 0
    dropped_cells = 0
    b_written = False

    for line in lines:
        if line.startswith("B;"):
            # Placeholder filled after max_y is known (or rewritten immediately if B;Y is accurate)
            my = re.search(r";Y(\d+)", line)
            by = int(my.group(1)) if my else 0
            out_lines.append(f"B;X95;Y{by};D0")
            b_written = True
            continue
        if line.startswith("C;"):
            my = re.search(r";Y(\d+)", line)
            if my:
                cur_y = int(my.group(1))
            if cur_y > max_y:
                max_y = cur_y
            mx = re.search(r";X(\d+)", line)
            if not mx:
                raise ValueError(f"Unexpected SLK cell without ;X: {line[:80]!r}")
            old_x = int(mx.group(1))
            new_x = old_to_new_x.get(old_x)
            if new_x is None:
                dropped_cells += 1
                continue
            rest = line[mx.end() :]
            # Strip existing ;Y<n> from rest and emit explicitly on first kept cell of each row
            rest = re.sub(r";Y\d+", "", rest, count=1)
            if cur_y != emitted_y:
                out_lines.append(f"C;X{new_x};Y{cur_y}{rest}")
                emitted_y = cur_y
            else:
                out_lines.append(f"C;X{new_x}{rest}")
            kept_cells += 1
            continue
        out_lines.append(line)

    if not b_written:
        raise ValueError("Units\\AbilityData.slk missing B; bounds header")
    for idx, line in enumerate(out_lines):
        if line.startswith("B;"):
            out_lines[idx] = f"B;X95;Y{max_y};D0"
            break

    out_bytes = ("\r\n".join(out_lines) + "\r\n").encode("latin1")
    b_err = check_slk_bounds("Units\\AbilityData.slk", out_bytes)
    if b_err:
        raise ValueError(f"Downported AbilityData.slk failed bounds check: {b_err}")
    if b"\n" in out_bytes.replace(b"\r\n", b""):
        raise ValueError("Downported AbilityData.slk contains non-CRLF line endings")

    stats = {
        "orig_cols": len(row1),
        "new_cols": 95,
        "rows": max_y,
        "kept_cells": kept_cells,
        "dropped_cells": dropped_cells,
    }
    return out_bytes, stats


def _truncate_wc3_string(s_bytes, max_len=990):
    """Safely truncates a WC3 latin1 tooltip string without splitting |cXXXXXXXX / |r / |n tags."""
    if len(s_bytes) <= max_len:
        return s_bytes
    cut = max_len - 5  # room for "|r..."
    window_start = max(0, cut - 120)
    nl_pos = s_bytes.rfind(b"|n", window_start, cut)
    if nl_pos == -1:
        nl_pos = s_bytes.rfind(b"|N", window_start, cut)
    sp_pos = s_bytes.rfind(b" ", window_start, cut)
    if nl_pos >= window_start:
        prefix = s_bytes[:nl_pos]
    elif sp_pos >= window_start:
        prefix = s_bytes[:sp_pos]
    else:
        prefix = s_bytes[:cut]

    # Step back past any partial WC3 escape code at the tail (| or |c + <8 hex chars)
    last_pipe = prefix.rfind(b"|")
    if last_pipe != -1:
        tail = prefix[last_pipe:]
        if len(tail) == 1:
            prefix = prefix[:last_pipe]
        elif len(tail) < 10 and tail[1:2].lower() == b"c":
            prefix = prefix[:last_pipe]
    prefix = prefix.rstrip(b" ")

    opens = len(re.findall(rb"\|[cC][0-9a-fA-F]{8}", prefix))
    closes = len(re.findall(rb"\|[rR]", prefix))
    out = prefix + (b"|r..." if opens > closes else b"...")
    assert len(out) <= max_len, f"Truncated string still too long: {len(out)} > {max_len}"
    assert b"\x00" not in out
    return out


def sanitize_legacy_obj_strings(raw_bytes, ext, max_len=990):
    """Trims vtype==3 strings exceeding max_len in a v2 WC3 object file (1024-byte 1.29/1.30 buffer fix)."""
    if len(raw_bytes) < 4:
        raise ValueError(f"war3map.{ext}: truncated header ({len(raw_bytes)} B)")
    ver = struct.unpack_from("<I", raw_bytes, 0)[0]
    if ver > 2:
        raise ValueError(f"war3map.{ext}: expected v<=2, got v{ver}")
    is_lvl = ext in LEVEL_OBJECT_EXTS
    out = bytearray(raw_bytes[:4])
    off = 4
    trimmed = 0
    max_before = 0
    max_after = 0

    for tname in ("orig", "custom"):
        if off + 4 > len(raw_bytes):
            raise ValueError(f"war3map.{ext}: truncated {tname} count at {off:#x}")
        n_obj = struct.unpack_from("<I", raw_bytes, off)[0]
        out += raw_bytes[off : off + 4]
        off += 4
        for oi in range(n_obj):
            if off + 12 > len(raw_bytes):
                raise ValueError(f"war3map.{ext}: truncated {tname}[{oi}] header at {off:#x}")
            n_mod = struct.unpack_from("<I", raw_bytes, off + 8)[0]
            out += raw_bytes[off : off + 12]
            off += 12
            for mi in range(n_mod):
                hdr_len = 16 if is_lvl else 8
                if off + hdr_len > len(raw_bytes):
                    raise ValueError(f"war3map.{ext}: truncated mod {mi} in {tname}[{oi}]")
                vtype = struct.unpack_from("<I", raw_bytes, off + 4)[0]
                out += raw_bytes[off : off + hdr_len]
                off += hdr_len
                if vtype in (0, 1, 2):
                    out += raw_bytes[off : off + 4]
                    off += 4
                elif vtype == 3:
                    z = raw_bytes.find(b"\x00", off)
                    if z < 0:
                        raise ValueError(f"war3map.{ext}: unterminated string in {tname}[{oi}] mod {mi}")
                    s_bytes = raw_bytes[off:z]
                    if len(s_bytes) > max_before:
                        max_before = len(s_bytes)
                    if len(s_bytes) > max_len:
                        s_bytes = _truncate_wc3_string(s_bytes, max_len=max_len)
                        trimmed += 1
                    if len(s_bytes) > max_after:
                        max_after = len(s_bytes)
                    out += s_bytes + b"\x00"
                    off = z + 1
                else:
                    raise ValueError(f"war3map.{ext}: invalid vtype={vtype} in {tname}[{oi}] mod {mi}")
                out += raw_bytes[off : off + 4]
                off += 4

    if off != len(raw_bytes):
        raise ValueError(f"war3map.{ext}: unparsed trailing bytes ({len(raw_bytes) - off} B)")
    return bytes(out), trimmed, max_before, max_after


def _collect_sanitized_obj_pairs(storm, h_mpq, tmp_dir, max_len=990):
    """Reads all 7 object files from open MPQ handle and emits temp files for any trimmed > max_len."""
    pairs = []
    stats = {}
    for ext in OBJECT_EXTS:
        raw = read_mpq_file(storm, h_mpq, f"war3map.{ext}")
        if not raw:
            continue
        cleaned, trimmed, max_b, max_a = sanitize_legacy_obj_strings(raw, ext, max_len=max_len)
        if trimmed > 0:
            tmp_path = os.path.join(tmp_dir, f"war3map.{ext}")
            with open(tmp_path, "wb") as f:
                f.write(cleaned)
            pairs.append((tmp_path, f"war3map.{ext}"))
            stats[ext] = {"trimmed": trimmed, "max_before": max_b, "max_after": max_a}
            print(f"[INFO] Sanitized {trimmed} oversized string(s) in war3map.{ext} (max {max_b} B -> {max_a} B)")
    return pairs, stats


def build_reforged(base_map=DEFAULT_BASE_MAP, extract_dir=DEFAULT_OUT_DIR, out_path=REFORGED_OUT, fix_30_buttonpos=False, skip_audit=False):
    print("\n=== BUILD TARGET: reforged ===")
    ok, _ = validate_all(base_map=base_map, extract_dir=extract_dir, target="reforged", verbose=True)
    if not ok:
        raise RuntimeError("Validation failed for reforged target")

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    shutil.copy2(base_map, out_path)

    with tempfile.TemporaryDirectory() as tmp_dir:
        pairs = _collect_delta_pairs(extract_dir, tmp_dir, fix_30_buttonpos=fix_30_buttonpos)
        if pairs:
            print(f"[INFO] Injecting {len(pairs)} delta file(s) into {out_path}...")
            inject_files(out_path, pairs)
        else:
            print(f"[INFO] Zero delta changes vs pristine base; copied cleanly to {out_path}")

    if not skip_audit:
        ok_audit, details = audit_archive(out_path, target="reforged", verbose=True)
        if not ok_audit:
            raise RuntimeError("Post-build MPQ audit failed for reforged target")
        return details
    raw = open(out_path, "rb").read()
    return {
        "checksum": f"{zlib.crc32(raw) & 0xffffffff:08x}",
        "sha1": hashlib.sha1(raw).hexdigest(),
        "size": len(raw),
    }


def build_legacy_129(base_map=DEFAULT_BASE_MAP, extract_dir=DEFAULT_OUT_DIR, out_path=LEGACY_OUT, bypass_scrdy=True, fix_30_buttonpos=False):
    print("\n=== BUILD TARGET: legacy-129 (WC3 1.29.2 / 1.30.4) ===")
    os.makedirs(WORK_DIR, exist_ok=True)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)

    staging_path = os.path.join(WORK_DIR, "staging_reforged.w3x")
    build_reforged(
        base_map=base_map,
        extract_dir=extract_dir,
        out_path=staging_path,
        fix_30_buttonpos=fix_30_buttonpos,
        skip_audit=True,
    )

    doc_dir, py_bin = resolve_doctor()
    print(f"[INFO] Running devos-map-doctor 1.29.2 downport via {doc_dir}...")

    port_script = (
        "import json, sys\n"
        "sys.path.insert(0, sys.argv[1])\n"
        "from doctor.port import version_port\n"
        "res = version_port.map_port(sys.argv[2], '1.29.2', sys.argv[3], log=lambda m: print('[doctor]', m, flush=True))\n"
        "with open(sys.argv[4], 'w', encoding='utf-8') as f:\n"
        "    json.dump(res, f, indent=2, default=str)\n"
        "if res.get('refusal'):\n"
        "    print('[REFUSAL]', res['refusal'], file=sys.stderr)\n"
        "    sys.exit(2)\n"
    )
    report_path = os.path.join(WORK_DIR, "legacy_129_downport_report.json")
    proc = subprocess.run(
        [py_bin, "-c", port_script, doc_dir, staging_path, out_path, report_path],
        cwd=doc_dir,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"devos-map-doctor downport failed (exit {proc.returncode})")

    with open(report_path, "r", encoding="utf-8") as f:
        port_report = json.load(f)
    print(f"[OK] Downport result: {port_report.get('resultado')} | warnings={len(port_report.get('warnings', []))}")
    for w in port_report.get("warnings", [])[:15]:
        print(f"  [doctor WARN] {w}")

    # Extract downported war3map.j + sanitize oversized object strings (>990 B for 1.29/1.30 1024-byte buffer)
    storm = _load_stormlib()
    h_mpq = ctypes.c_void_p()
    if not storm.SFileOpenArchive(out_path.encode("utf-8"), 0, 0x100, ctypes.byref(h_mpq)):
        raise RuntimeError(f"Failed reading downported archive: {out_path}")
    with tempfile.TemporaryDirectory() as tmp_obj_dir:
        try:
            jass_bytes = read_mpq_file(storm, h_mpq, "war3map.j")
            slk_bytes = read_mpq_file(storm, h_mpq, "Units\\AbilityData.slk")
            obj_pairs, sanitized_obj_stats = _collect_sanitized_obj_pairs(storm, h_mpq, tmp_obj_dir, max_len=990)
        finally:
            storm.SFileCloseArchive(h_mpq)
        if not jass_bytes:
            raise RuntimeError("Downported archive has no war3map.j")

        extra_pairs = list(obj_pairs)
        ability_slk_stats = None
        if slk_bytes:
            slk_95, ability_slk_stats = downport_ability_data_slk_95(slk_bytes)
            tmp_slk = os.path.join(tmp_obj_dir, "AbilityData.slk")
            with open(tmp_slk, "wb") as sf:
                sf.write(slk_95)
            extra_pairs.append((tmp_slk, "Units\\AbilityData.slk"))
            print(f"[INFO] Downported Units\\AbilityData.slk: {json.dumps(ability_slk_stats)}")

        jass_text = jass_bytes.decode("latin1")
        jass_text, rt_stats = apply_legacy_129_runtime(jass_text, bypass_scrdy=bypass_scrdy)
        scrdy_status = rt_stats["scrdy_status"]
        print(f"[INFO] Legacy 1.29/1.30 runtime engine applied: {json.dumps(rt_stats)}")

        tmp_jass = os.path.join(tmp_obj_dir, "war3map.j")
        with open(tmp_jass, "wb") as tf:
            tf.write(jass_text.encode("latin1"))

        pairs = [(tmp_jass, "war3map.j"), *extra_pairs]
        inject_files(out_path, pairs)
        print(f"[OK] Injected Legacy 1.29/1.30 runtime-patched war3map.j + {len(extra_pairs)} data file(s)")

        pj_ok, pj_out = run_pjass(tmp_jass, target="legacy-129")
        if not pj_ok:
            raise RuntimeError(f"pjass 1.29 validation FAILED:\n{pj_out[:2000]}")
        print(f"[OK] pjass 1.29 validation passed: {pj_out.splitlines()[-1]}")

        pj130_ok, pj130_out = run_pjass(tmp_jass, target="legacy-130")
        if not pj130_ok:
            raise RuntimeError(f"pjass 1.30 validation FAILED:\n{pj130_out[:2000]}")
        print(f"[OK] pjass 1.30 validation passed: {pj130_out.splitlines()[-1]}")

    ok_audit, details = audit_archive(out_path, target="legacy-129", verbose=True)
    if not ok_audit:
        raise RuntimeError("Post-build MPQ audit failed for legacy-129 target")
    details["scrdy_status"] = scrdy_status
    details["runtime_stats"] = rt_stats
    details["sanitized_obj_strings"] = sanitized_obj_stats
    details["ability_slk_downport"] = ability_slk_stats
    details["downport_result"] = port_report.get("resultado")
    details["downport_warning_count"] = len(port_report.get("warnings", []))
    return details


def _run_py_step(label, script_rel, extra_args=()):
    cmd = [sys.executable, os.path.join(REPO_ROOT, script_rel), *extra_args]
    print(f"[INFO] {label}: {' '.join(extra_args) or script_rel}")
    proc = subprocess.run(cmd, cwd=REPO_ROOT)
    if proc.returncode != 0:
        raise RuntimeError(f"Step failed ({label}, exit {proc.returncode})")


def generate_hex6p_assets(extract_dir=DEFAULT_OUT_DIR):
    """Generates Reforged & Legacy 6-player hexagon terrain, doodads, metadata, minimap and JASS."""
    os.makedirs(HEX6P_REFORGED_WORK, exist_ok=True)
    os.makedirs(HEX6P_LEGACY_WORK, exist_ok=True)
    base_w3e = os.path.join(extract_dir, "war3map.w3e")
    base_doo = os.path.join(extract_dir, "war3map.doo")
    base_w3i = os.path.join(extract_dir, "war3map.w3i")
    base_jass = os.path.join(extract_dir, "war3map.j")

    _run_py_step(
        "hex6p terrain + doodads (Reforged w3e v12)",
        "scripts/generate_hex_layout.py",
        ["--base-w3e", base_w3e, "--base-doo", base_doo, "--out-dir", HEX6P_REFORGED_WORK, "--w3e-version", "12", "--preview"],
    )
    _run_py_step(
        "hex6p terrain + doodads (Legacy w3e v11)",
        "scripts/generate_hex_layout.py",
        ["--base-w3e", base_w3e, "--base-doo", base_doo, "--out-dir", HEX6P_LEGACY_WORK, "--w3e-version", "11"],
    )
    _run_py_step(
        "hex6p war3map.w3i (fmt 33 + fmt 25)",
        "scripts/build_hex_w3i.py",
        ["--base-w3i", base_w3i, "--reforged-dir", HEX6P_REFORGED_WORK, "--legacy-dir", HEX6P_LEGACY_WORK],
    )
    _run_py_step("hex6p minimap (TGA + BLP1)", "scripts/build_hex_minimap.py")
    _run_py_step(
        "hex6p war3map.j conversion",
        "scripts/convert_6p_jass.py",
        ["--in-jass", base_jass, "--out-jass", os.path.join(HEX6P_REFORGED_WORK, "war3map.j")],
    )


def _verify_hex6p_mpq_meta(mpq_path, expected_w3i_fmt, expected_w3e_ver):
    storm = _load_stormlib()
    h_mpq = ctypes.c_void_p()
    if not storm.SFileOpenArchive(mpq_path.encode("utf-8"), 0, 0x100, ctypes.byref(h_mpq)):
        raise RuntimeError(f"Failed to open {mpq_path} for hex6p metadata check")
    try:
        w3i_bytes = read_mpq_file(storm, h_mpq, "war3map.w3i")
        w3e_bytes = read_mpq_file(storm, h_mpq, "war3map.w3e")
        doo_bytes = read_mpq_file(storm, h_mpq, "war3map.doo")
        blp_bytes = read_mpq_file(storm, h_mpq, "war3mapMap.blp")
        tga_bytes = read_mpq_file(storm, h_mpq, "war3mapPreview.tga")
    finally:
        storm.SFileCloseArchive(h_mpq)

    if not w3i_bytes or not w3e_bytes or not doo_bytes:
        raise RuntimeError("hex6p archive missing w3i/w3e/doo")
    w3i = parse_w3i(w3i_bytes)
    w3e = parse_w3e(w3e_bytes)
    if w3i["format"] != expected_w3i_fmt:
        raise RuntimeError(f"hex6p w3i format mismatch: expected {expected_w3i_fmt}, got {w3i['format']}")
    if len(w3i["players"]) != 12 or len(w3i["forces"]) != 6:
        raise RuntimeError(f"hex6p w3i expected 12 players / 6 forces, got {len(w3i['players'])} / {len(w3i['forces'])}")
    if w3e["version"] != expected_w3e_ver or w3e["grid"] != [161, 161]:
        raise RuntimeError(f"hex6p w3e expected v{expected_w3e_ver} 161x161, got v{w3e['version']} {w3e['grid']}")
    if doo_bytes[:4] != b"W3do" or struct.unpack_from("<I", doo_bytes, 12)[0] < 100:
        raise RuntimeError(f"hex6p war3map.doo invalid or without trees ({len(doo_bytes)} B)")
    if not blp_bytes or blp_bytes[:4] != b"BLP1":
        raise RuntimeError("hex6p war3mapMap.blp missing or invalid BLP1 header")
    if not tga_bytes:
        raise RuntimeError("hex6p war3mapPreview.tga missing")
    return {
        "players": len(w3i["players"]),
        "forces": len(w3i["forces"]),
        "grid": w3e["grid"],
        "doo_bytes": len(doo_bytes),
        "blp_bytes": len(blp_bytes),
        "tga_bytes": len(tga_bytes),
    }


def build_hex6p_reforged(
    base_map=DEFAULT_BASE_MAP,
    extract_dir=DEFAULT_OUT_DIR,
    out_path=HEX6P_REFORGED_OUT,
    fix_30_buttonpos=False,
    skip_audit=False,
    generate_assets=True,
):
    print("\n=== BUILD TARGET: hex6p-reforged ===")
    if generate_assets:
        generate_hex6p_assets(extract_dir=extract_dir)

    hex_jass = os.path.join(HEX6P_REFORGED_WORK, "war3map.j")
    pj_ok, pj_out = run_pjass(hex_jass, target="reforged")
    if not pj_ok:
        raise RuntimeError(f"pjass 3.0 validation FAILED for hex6p-reforged:\n{pj_out[:2000]}")
    print(f"[OK] pjass 3.0 validation passed: {pj_out.splitlines()[-1]}")

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    shutil.copy2(base_map, out_path)

    with tempfile.TemporaryDirectory() as tmp_dir:
        pairs = [(hex_jass, "war3map.j")]
        for fn in HEX6P_STATIC_FILES:
            p = os.path.join(HEX6P_REFORGED_WORK, fn)
            if not os.path.isfile(p):
                raise RuntimeError(f"Missing generated hex6p asset: {p}")
            pairs.append((p, fn))
        if fix_30_buttonpos:
            caf_path = os.path.join(extract_dir, "Units", "CampaignAbilityFunc.txt")
            with open(caf_path, "rb") as f:
                fixed, count = _fix_buttonpos_bytes(f.read())
            if count > 0:
                fixed_path = os.path.join(tmp_dir, "CampaignAbilityFunc.txt")
                with open(fixed_path, "wb") as out:
                    out.write(fixed)
                pairs.append((fixed_path, "Units\\CampaignAbilityFunc.txt"))
                print(f"[INFO] Normalized {count} half-written Buttonpos entries in temp copy")

        print(f"[INFO] Injecting {len(pairs)} hex6p file(s) into {out_path}...")
        inject_files(out_path, pairs)

    if not skip_audit:
        ok_audit, details = audit_archive(out_path, target="reforged", verbose=True)
        if not ok_audit:
            raise RuntimeError("Post-build MPQ audit failed for hex6p-reforged target")
        details["hex6p_meta"] = _verify_hex6p_mpq_meta(out_path, expected_w3i_fmt=33, expected_w3e_ver=12)
        print(f"[OK] hex6p-reforged meta verified: {json.dumps(details['hex6p_meta'])}")
        return details

    with open(out_path, "rb") as f:
        raw = f.read()
    return {
        "checksum": f"{zlib.crc32(raw) & 0xffffffff:08x}",
        "sha1": hashlib.sha1(raw).hexdigest(),
        "size": len(raw),
    }


def build_hex6p_legacy_129(
    base_map=DEFAULT_BASE_MAP,
    extract_dir=DEFAULT_OUT_DIR,
    out_path=HEX6P_LEGACY_OUT,
    bypass_scrdy=True,
    fix_30_buttonpos=False,
):
    print("\n=== BUILD TARGET: hex6p-legacy-129 (WC3 1.29.2 / 1.30.4) ===")
    os.makedirs(WORK_DIR, exist_ok=True)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)

    generate_hex6p_assets(extract_dir=extract_dir)
    staging_path = os.path.join(WORK_DIR, "staging_hex6p_reforged.w3x")
    build_hex6p_reforged(
        base_map=base_map,
        extract_dir=extract_dir,
        out_path=staging_path,
        fix_30_buttonpos=fix_30_buttonpos,
        skip_audit=True,
        generate_assets=False,
    )

    doc_dir, py_bin = resolve_doctor()
    print(f"[INFO] Running devos-map-doctor 1.29.2 downport for 6P Hexagon via {doc_dir}...")

    port_script = (
        "import json, sys\n"
        "sys.path.insert(0, sys.argv[1])\n"
        "from doctor.port import version_port\n"
        "res = version_port.map_port(sys.argv[2], '1.29.2', sys.argv[3], log=lambda m: print('[doctor]', m, flush=True))\n"
        "with open(sys.argv[4], 'w', encoding='utf-8') as f:\n"
        "    json.dump(res, f, indent=2, default=str)\n"
        "if res.get('refusal'):\n"
        "    print('[REFUSAL]', res['refusal'], file=sys.stderr)\n"
        "    sys.exit(2)\n"
    )
    report_path = os.path.join(WORK_DIR, "hex6p_legacy_129_downport_report.json")
    proc = subprocess.run(
        [py_bin, "-c", port_script, doc_dir, staging_path, out_path, report_path],
        cwd=doc_dir,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"devos-map-doctor 6P downport failed (exit {proc.returncode})")

    with open(report_path, "r", encoding="utf-8") as f:
        port_report = json.load(f)
    print(f"[OK] Downport result: {port_report.get('resultado')} | warnings={len(port_report.get('warnings', []))}")
    for w in port_report.get("warnings", [])[:15]:
        print(f"  [doctor WARN] {w}")

    storm = _load_stormlib()
    h_mpq = ctypes.c_void_p()
    if not storm.SFileOpenArchive(out_path.encode("utf-8"), 0, 0x100, ctypes.byref(h_mpq)):
        raise RuntimeError(f"Failed reading downported 6P archive: {out_path}")
    with tempfile.TemporaryDirectory() as tmp_obj_dir:
        try:
            jass_bytes = read_mpq_file(storm, h_mpq, "war3map.j")
            slk_bytes = read_mpq_file(storm, h_mpq, "Units\\AbilityData.slk")
            obj_pairs, sanitized_obj_stats = _collect_sanitized_obj_pairs(storm, h_mpq, tmp_obj_dir, max_len=990)
        finally:
            storm.SFileCloseArchive(h_mpq)
        if not jass_bytes:
            raise RuntimeError("Downported 6P archive has no war3map.j")

        extra_pairs = list(obj_pairs)
        ability_slk_stats = None
        if slk_bytes:
            slk_95, ability_slk_stats = downport_ability_data_slk_95(slk_bytes)
            tmp_slk = os.path.join(tmp_obj_dir, "AbilityData.slk")
            with open(tmp_slk, "wb") as sf:
                sf.write(slk_95)
            extra_pairs.append((tmp_slk, "Units\\AbilityData.slk"))
            print(f"[INFO] Downported Units\\AbilityData.slk: {json.dumps(ability_slk_stats)}")

        jass_text = jass_bytes.decode("latin1")
        jass_text, rt_stats = apply_legacy_129_runtime(jass_text, bypass_scrdy=bypass_scrdy, player_count=6)
        scrdy_status = rt_stats["scrdy_status"]
        print(f"[INFO] Legacy 1.29/1.30 6P runtime engine applied: {json.dumps(rt_stats)}")

        tmp_jass = os.path.join(tmp_obj_dir, "war3map.j")
        with open(tmp_jass, "wb") as tf:
            tf.write(jass_text.encode("latin1"))

        pairs = [(tmp_jass, "war3map.j"), *extra_pairs]
        for fn in HEX6P_STATIC_FILES:
            p = os.path.join(HEX6P_LEGACY_WORK, fn)
            if not os.path.isfile(p):
                raise RuntimeError(f"Missing generated hex6p legacy asset: {p}")
            pairs.append((p, fn))
        inject_files(out_path, pairs)
        print(
            f"[OK] Injected Legacy 1.29/1.30 6P runtime war3map.j + {len(extra_pairs)} data file(s) "
            f"+ {len(HEX6P_STATIC_FILES)} hex6p legacy asset(s)"
        )

        pj_ok, pj_out = run_pjass(tmp_jass, target="legacy-129")
        if not pj_ok:
            raise RuntimeError(f"pjass 1.29 validation FAILED for hex6p-legacy-129:\n{pj_out[:2000]}")
        print(f"[OK] pjass 1.29 validation passed: {pj_out.splitlines()[-1]}")

        pj130_ok, pj130_out = run_pjass(tmp_jass, target="legacy-130")
        if not pj130_ok:
            raise RuntimeError(f"pjass 1.30 validation FAILED for hex6p-legacy-129:\n{pj130_out[:2000]}")
        print(f"[OK] pjass 1.30 validation passed: {pj130_out.splitlines()[-1]}")

    ok_audit, details = audit_archive(out_path, target="legacy-129", verbose=True)
    if not ok_audit:
        raise RuntimeError("Post-build MPQ audit failed for hex6p-legacy-129 target")
    details["hex6p_meta"] = _verify_hex6p_mpq_meta(out_path, expected_w3i_fmt=25, expected_w3e_ver=11)
    print(f"[OK] hex6p-legacy-129 meta verified: {json.dumps(details['hex6p_meta'])}")
    details["scrdy_status"] = scrdy_status
    details["runtime_stats"] = rt_stats
    details["sanitized_obj_strings"] = sanitized_obj_stats
    details["ability_slk_downport"] = ability_slk_stats
    details["downport_result"] = port_report.get("resultado")
    details["downport_warning_count"] = len(port_report.get("warnings", []))
    return details


def main():
    parser = argparse.ArgumentParser(description="Build Survival Chaos Reborn v1.59c archives")
    parser.add_argument(
        "--target",
        choices=("reforged", "legacy-129", "legacy", "both", "hex6p-reforged", "hex6p-legacy-129", "hex6p-both"),
        default="both",
    )
    parser.add_argument("--base", default=DEFAULT_BASE_MAP)
    parser.add_argument("--extract", default=DEFAULT_OUT_DIR)
    parser.add_argument("--fix-30-buttonpos", action="store_true", help="Normalize half-written Buttonpos entries in temp copy")
    parser.add_argument("--no-bypass-scrdy", action="store_true", help="Do not patch SCRDY sync wait gate in legacy-129 build")
    args = parser.parse_args()

    summary = {}
    if args.target in ("reforged", "both"):
        det = build_reforged(
            base_map=args.base,
            extract_dir=args.extract,
            out_path=REFORGED_OUT,
            fix_30_buttonpos=args.fix_30_buttonpos,
        )
        summary["reforged"] = {"path": REFORGED_OUT, "checksum": det["checksum"], "sha1": det["sha1"], "size": det["size"]}

    if args.target in ("legacy-129", "legacy", "both"):
        det = build_legacy_129(
            base_map=args.base,
            extract_dir=args.extract,
            out_path=LEGACY_OUT,
            bypass_scrdy=not args.no_bypass_scrdy,
            fix_30_buttonpos=args.fix_30_buttonpos,
        )
        summary["legacy-129"] = {
            "path": LEGACY_OUT,
            "checksum": det["checksum"],
            "sha1": det["sha1"],
            "size": det["size"],
            "scrdy_status": det["scrdy_status"],
            "runtime_stats": det.get("runtime_stats"),
            "downport_warning_count": det["downport_warning_count"],
        }

    if args.target in ("hex6p-reforged", "hex6p-both"):
        det = build_hex6p_reforged(
            base_map=args.base,
            extract_dir=args.extract,
            out_path=HEX6P_REFORGED_OUT,
            fix_30_buttonpos=args.fix_30_buttonpos,
            generate_assets=True,
        )
        summary["hex6p-reforged"] = {
            "path": HEX6P_REFORGED_OUT,
            "checksum": det["checksum"],
            "sha1": det["sha1"],
            "size": det["size"],
            "hex6p_meta": det["hex6p_meta"],
        }

    if args.target in ("hex6p-legacy-129", "hex6p-both"):
        det = build_hex6p_legacy_129(
            base_map=args.base,
            extract_dir=args.extract,
            out_path=HEX6P_LEGACY_OUT,
            bypass_scrdy=not args.no_bypass_scrdy,
            fix_30_buttonpos=args.fix_30_buttonpos,
        )
        summary["hex6p-legacy-129"] = {
            "path": HEX6P_LEGACY_OUT,
            "checksum": det["checksum"],
            "sha1": det["sha1"],
            "size": det["size"],
            "hex6p_meta": det["hex6p_meta"],
            "scrdy_status": det["scrdy_status"],
            "runtime_stats": det.get("runtime_stats"),
            "downport_warning_count": det["downport_warning_count"],
        }

    print("\n=== BUILD SUMMARY ===")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
