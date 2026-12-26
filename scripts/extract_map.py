#!/usr/bin/env python3
"""Read-only StormLib extractor for SurvivalChaosReborn_v1.59c.w3x.

Extracts all core editable/inspectable map files into map/extract/ and writes
map/extract/MANIFEST.json recording pristine archive metadata and per-file hashes.
Never modifies the base .w3x archive.
"""

import argparse
import ctypes
import hashlib
import json
import os
import sys
import zlib
from datetime import datetime, timezone

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
DEFAULT_BASE_MAP = os.path.join(REPO_ROOT, "map", "base", "SurvivalChaosReborn_v1.59c.w3x")
DEFAULT_OUT_DIR = os.path.join(REPO_ROOT, "map", "extract")
MANIFEST_NAME = "MANIFEST.json"
STORMLIB_PATH = "/opt/homebrew/lib/libStorm.dylib"

CORE_FILES = [
    "war3map.j",
    "war3map.w3i",
    "war3map.wts",
    "war3map.w3e",
    "war3map.wpm",
    "war3map.shd",
    "war3map.mmp",
    "war3map.doo",
    "war3map.w3u",
    "war3map.w3a",
    "war3map.w3t",
    "war3map.w3b",
    "war3map.w3d",
    "war3map.w3h",
    "war3map.w3q",
    "war3mapSkin.txt",
    "war3mapMisc.txt",
    "war3mapMap.blp",
    "war3mapPreview.tga",
    "TableLayout.toc",
    "TableLayout.fdf",
    "Units\\AbilityData.slk",
    "Units\\CampaignAbilityFunc.txt",
]


def load_stormlib(path=STORMLIB_PATH):
    if not os.path.exists(path):
        raise FileNotFoundError(f"StormLib not found at {path} (run: brew install stormlib)")
    storm = ctypes.CDLL(path)
    storm.SFileOpenArchive.argtypes = [
        ctypes.c_char_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.POINTER(ctypes.c_void_p)
    ]
    storm.SFileOpenArchive.restype = ctypes.c_bool
    storm.SFileCloseArchive.argtypes = [ctypes.c_void_p]
    storm.SFileCloseArchive.restype = ctypes.c_bool
    storm.SFileOpenFileEx.argtypes = [
        ctypes.c_void_p, ctypes.c_char_p, ctypes.c_uint32, ctypes.POINTER(ctypes.c_void_p)
    ]
    storm.SFileOpenFileEx.restype = ctypes.c_bool
    storm.SFileGetFileSize.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint32)]
    storm.SFileGetFileSize.restype = ctypes.c_uint32
    storm.SFileReadFile.argtypes = [
        ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint32, ctypes.POINTER(ctypes.c_uint32), ctypes.c_void_p
    ]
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
        raise IOError(f"Failed reading MPQ entry: {inner_name}")
    return buf.raw[: read_bytes.value]


def hash_bytes(data):
    return {
        "size": len(data),
        "crc32": f"{zlib.crc32(data) & 0xffffffff:08x}",
        "sha1": hashlib.sha1(data).hexdigest(),
    }


def hash_file(path):
    sha1 = hashlib.sha1()
    crc = 0
    size = 0
    with open(path, "rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            size += len(chunk)
            crc = zlib.crc32(chunk, crc)
            sha1.update(chunk)
    return {"size": size, "crc32": f"{crc & 0xffffffff:08x}", "sha1": sha1.hexdigest()}


def extract_core(base_map=DEFAULT_BASE_MAP, out_dir=DEFAULT_OUT_DIR):
    if not os.path.isfile(base_map):
        raise FileNotFoundError(f"Base map archive not found: {base_map}")

    os.makedirs(out_dir, exist_ok=True)
    base_info = hash_file(base_map)
    storm = load_stormlib()

    h_mpq = ctypes.c_void_p()
    # 0x100 = STREAM_FLAG_READ_ONLY
    if not storm.SFileOpenArchive(base_map.encode("utf-8"), 0, 0x100, ctypes.byref(h_mpq)):
        raise RuntimeError(f"StormLib failed to open {base_map}")

    manifest_files = {}
    missing = []
    try:
        for mpq_name in CORE_FILES:
            data = read_mpq_file(storm, h_mpq, mpq_name)
            if data is None:
                missing.append(mpq_name)
                continue
            rel_path = mpq_name.replace("\\", "/")
            dest_path = os.path.join(out_dir, rel_path)
            os.makedirs(os.path.dirname(dest_path), exist_ok=True)
            with open(dest_path, "wb") as f:
                f.write(data)
            info = hash_bytes(data)
            info["mpq_path"] = mpq_name
            manifest_files[rel_path] = info
    finally:
        storm.SFileCloseArchive(h_mpq)

    manifest = {
        "base_archive": {
            "filename": os.path.basename(base_map),
            **base_info,
        },
        "extracted_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "file_count": len(manifest_files),
        "missing": missing,
        "files": manifest_files,
    }
    manifest_path = os.path.join(out_dir, MANIFEST_NAME)
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
        f.write("\n")

    print(f"Extracted {len(manifest_files)}/{len(CORE_FILES)} core files to {out_dir}")
    if missing:
        print(f"[WARN] Missing from base archive: {missing}")
    print(f"Base archive: {base_info}")
    print(f"Manifest written: {manifest_path}")
    return manifest


def verify_extract(base_map=DEFAULT_BASE_MAP, out_dir=DEFAULT_OUT_DIR):
    manifest_path = os.path.join(out_dir, MANIFEST_NAME)
    if not os.path.isfile(manifest_path):
        print(f"[FAIL] Missing manifest: {manifest_path}")
        return False
    with open(manifest_path, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    errors = []
    if not os.path.isfile(base_map):
        errors.append(f"Base archive missing: {base_map}")
    else:
        cur = hash_file(base_map)
        exp = manifest["base_archive"]
        if cur["sha1"] != exp["sha1"] or cur["size"] != exp["size"]:
            errors.append(
                f"Base archive modified! expected sha1={exp['sha1']} size={exp['size']}, "
                f"got sha1={cur['sha1']} size={cur['size']}"
            )

    for rel_path, meta in manifest["files"].items():
        fp = os.path.join(out_dir, rel_path)
        if not os.path.isfile(fp):
            errors.append(f"Missing extracted file: {rel_path}")
            continue
        cur = hash_file(fp)
        if cur["sha1"] != meta["sha1"]:
            errors.append(f"Modified extracted file: {rel_path} (expected {meta['sha1'][:12]}, got {cur['sha1'][:12]})")

    if errors:
        for e in errors:
            print(f"[FAIL] {e}")
        return False
    print(f"[OK] Verified pristine base archive and {len(manifest['files'])} extracted files.")
    return True


def main():
    parser = argparse.ArgumentParser(description="Extract core editable files from SurvivalChaosReborn_v1.59c.w3x")
    parser.add_argument("--base", default=DEFAULT_BASE_MAP, help="Path to pristine .w3x archive")
    parser.add_argument("--out", default=DEFAULT_OUT_DIR, help="Output directory (default: map/extract)")
    parser.add_argument("--verify", action="store_true", help="Verify pristine archive and extracted hashes")
    args = parser.parse_args()

    if args.verify:
        ok = verify_extract(args.base, args.out)
        sys.exit(0 if ok else 1)

    manifest = extract_core(args.base, args.out)
    sys.exit(0 if not manifest["missing"] else 1)


if __name__ == "__main__":
    main()
