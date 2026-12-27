import json
import os
import subprocess
import sys
import tempfile
import unittest

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SCRIPTS_DIR = os.path.join(REPO_ROOT, "scripts")
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

from analyze_map import analyze_map, parse_w3e, parse_w3i  # noqa: E402
from audit_mpq import audit_archive, read_mpq_file, _load_stormlib  # noqa: E402
from build_map import HEX6P_LEGACY_OUT, HEX6P_REFORGED_OUT, LEGACY_OUT, REFORGED_OUT  # noqa: E402
from extract_map import DEFAULT_BASE_MAP, DEFAULT_OUT_DIR, MANIFEST_NAME, hash_file, verify_extract  # noqa: E402
from jass_index import parse_fourcc_arg  # noqa: E402
from validate_map import run_pjass, validate_all  # noqa: E402
import ctypes  # noqa: E402
import re  # noqa: E402
from collections import Counter  # noqa: E402


class TestSurvivalChaosPipeline(unittest.TestCase):
    def test_pristine_base_archive_intact(self):
        manifest_path = os.path.join(DEFAULT_OUT_DIR, MANIFEST_NAME)
        self.assertTrue(os.path.isfile(manifest_path))
        with open(manifest_path, "r", encoding="utf-8") as f:
            manifest = json.load(f)
        with open(DEFAULT_BASE_MAP, "rb") as f:
            self.assertEqual(f.read(4), b"HM3W")
        info = hash_file(DEFAULT_BASE_MAP)
        self.assertEqual(info["size"], manifest["base_archive"]["size"])
        self.assertEqual(info["sha1"], manifest["base_archive"]["sha1"])
        self.assertEqual(info["crc32"], manifest["base_archive"]["crc32"])

    def test_extract_manifest_and_core_files(self):
        manifest_path = os.path.join(DEFAULT_OUT_DIR, MANIFEST_NAME)
        with open(manifest_path, "r", encoding="utf-8") as f:
            manifest = json.load(f)
        self.assertEqual(manifest["file_count"], 23)
        self.assertEqual(manifest["missing"], [])
        self.assertTrue(verify_extract(DEFAULT_BASE_MAP, DEFAULT_OUT_DIR))

    def test_analyze_parsers(self):
        with open(os.path.join(DEFAULT_OUT_DIR, "war3map.w3i"), "rb") as f:
            w3i = parse_w3i(f.read())
        self.assertEqual(w3i["format"], 33)
        self.assertEqual(w3i["game_version"], [2, 0, 4, 23745])
        self.assertEqual(len(w3i["players"]), 16)
        self.assertEqual(len(w3i["forces"]), 4)
        self.assertEqual(w3i["forces"][0]["slots"], [0, 4, 8, 12])

        with open(os.path.join(DEFAULT_OUT_DIR, "war3map.w3e"), "rb") as f:
            w3e = parse_w3e(f.read())
        self.assertEqual(w3e["version"], 12)
        self.assertEqual(w3e["grid"], [97, 97])
        self.assertEqual(w3e["bytes_per_vertex"], 8.0)

        num, whex, stdhex, cc = parse_fourcc_arg("udum")
        self.assertEqual(whex, "$7564756d")
        self.assertEqual(stdhex, "0x7564756d")
        self.assertEqual(cc, "udum")
        self.assertEqual(parse_fourcc_arg("$7564756d")[3], "udum")
        self.assertEqual(parse_fourcc_arg(str(num))[3], "udum")

    def test_validate_extracted_reforged(self):
        ok, results = validate_all(DEFAULT_BASE_MAP, DEFAULT_OUT_DIR, target="reforged", verbose=False)
        self.assertTrue(ok, f"Validation failed: {[r for r in results if not r[1]]}")

    def test_jass_index_commands(self):
        for cmd in (["summary"], ["fourcc", "$7564756d"], ["package", "AllPick"]):
            proc = subprocess.run(
                [sys.executable, os.path.join(SCRIPTS_DIR, "jass_index.py"), *cmd],
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 0, f"{cmd} failed: {proc.stderr}")
            self.assertTrue(proc.stdout.strip())

    def test_built_reforged_archive_audit(self):
        self.assertTrue(os.path.isfile(REFORGED_OUT), "Run build_map.py --target both first")
        ok, details = audit_archive(REFORGED_OUT, target="reforged", verbose=False)
        self.assertTrue(ok, f"Reforged audit failed: {details.get('errors')}")
        self.assertGreaterEqual(details["w3i_format"], 28)

    def test_built_legacy_129_archive_audit_and_pjass(self):
        self.assertTrue(os.path.isfile(LEGACY_OUT), "Run build_map.py --target both first")
        ok, details = audit_archive(LEGACY_OUT, target="legacy-129", verbose=False)
        self.assertTrue(ok, f"Legacy 1.29 audit failed: {details.get('errors')}")
        self.assertEqual(details["w3i_format"], 25)
        self.assertEqual(details["w3e_version"], 11)
        for ext, ver in details["object_versions"].items():
            self.assertLessEqual(ver, 2, f"{ext} version {ver} > 2")
        self.assertEqual(details["mdx_gt_800"], [])
        self.assertEqual(details["dds_present"], [])
        self.assertLessEqual(details["object_max_str_len"], 1000)
        self.assertEqual(details["ability_slk_cols"], 95)

        # Extract war3map.j from legacy archive and check pjass 1.29 + SCRDY bypass
        storm = _load_stormlib()
        h_mpq = ctypes.c_void_p()
        self.assertTrue(storm.SFileOpenArchive(LEGACY_OUT.encode("utf-8"), 0, 0x100, ctypes.byref(h_mpq)))
        try:
            jass_bytes = read_mpq_file(storm, h_mpq, "war3map.j")
        finally:
            storm.SFileCloseArchive(h_mpq)
        self.assertIsNotNone(jass_bytes)
        jass_text = jass_bytes.decode("latin1")
        # Structural integrity: balanced globals/functions, zero duplicates
        self.assertEqual(len(re.findall(r"^\s*globals\b", jass_text, re.M)), 1)
        self.assertEqual(len(re.findall(r"^\s*endglobals\b", jass_text, re.M)), 1)
        fn_names = re.findall(r"^\s*(?:constant\s+)?function\s+(\w+)\s+takes\b", jass_text, re.M)
        self.assertEqual(len(fn_names), len(re.findall(r"^\s*endfunction\b", jass_text, re.M)))
        self.assertEqual([n for n, c in Counter(fn_names).items() if c > 1], [])

        # Legacy 1.29/1.30 runtime engine hooks
        for marker in (
            "SCRDY startup gate bypassed",
            "call sc_l129_Init()",
            "call sc_l129_dmg_register(",
            "call sc_l129_UI_OnShow(",
            "function sc_l129_UnitDamageTarget",
            "function sc_l129_GetUnitAbilityCooldownRemaining",
            "function sc_l129_UI_RefreshPlayer",
            "function sc_l129_GetUnitZ",
            "function sc_l129_PlaySpecialEffect",
        ):
            self.assertIn(marker, jass_text, f"Missing legacy runtime marker: {marker}")

        # Must contain zero WC3 1.30.0.9655 colliding symbols
        for sym in ("ANIM_TYPE_DEATH", "ANIM_TYPE_DECAY", "BlzGetUnitZ", "BlzPlaySpecialEffect", "ConvertAnimType"):
            self.assertIsNone(re.search(rf"\b{sym}\b", jass_text), f"Colliding 1.30 symbol still present: {sym}")

        # No .w3x file left in repo root (moved cleanly into map/base/)
        root_w3x = [n for n in os.listdir(REPO_ROOT) if n.lower().endswith(".w3x")]
        self.assertEqual(root_w3x, [], f"Unexpected .w3x in repo root: {root_w3x}")

        with tempfile.NamedTemporaryFile("wb", suffix=".j", delete=False) as tf:
            tmp_path = tf.name
            tf.write(jass_bytes)
        try:
            pj_ok, pj_out = run_pjass(tmp_path, target="legacy-129")
            self.assertTrue(pj_ok, f"pjass 1.29 failed:\n{pj_out[:1500]}")
            pj130_ok, pj130_out = run_pjass(tmp_path, target="legacy-130")
            self.assertTrue(pj130_ok, f"pjass 1.30 failed:\n{pj130_out[:1500]}")
        finally:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)

    def test_hex6p_reforged_audit_and_pjass(self):
        self.assertTrue(os.path.isfile(HEX6P_REFORGED_OUT), "Run build_map.py --target hex6p-both first")
        ok, details = audit_archive(HEX6P_REFORGED_OUT, target="reforged", verbose=False)
        self.assertTrue(ok, f"6P Hex Reforged audit failed: {details.get('errors')}")
        self.assertEqual(details["w3i_format"], 33)
        self.assertEqual(details["w3e_version"], 12)

        storm = _load_stormlib()
        h_mpq = ctypes.c_void_p()
        self.assertTrue(storm.SFileOpenArchive(HEX6P_REFORGED_OUT.encode("utf-8"), 0, 0x100, ctypes.byref(h_mpq)))
        try:
            w3i_bytes = read_mpq_file(storm, h_mpq, "war3map.w3i")
            w3e_bytes = read_mpq_file(storm, h_mpq, "war3map.w3e")
            doo_bytes = read_mpq_file(storm, h_mpq, "war3map.doo")
            blp_bytes = read_mpq_file(storm, h_mpq, "war3mapMap.blp")
            tga_bytes = read_mpq_file(storm, h_mpq, "war3mapPreview.tga")
            jass_bytes = read_mpq_file(storm, h_mpq, "war3map.j")
        finally:
            storm.SFileCloseArchive(h_mpq)

        w3i = parse_w3i(w3i_bytes)
        w3e = parse_w3e(w3e_bytes)
        self.assertEqual(len(w3i["players"]), 24)
        self.assertEqual(len(w3i["forces"]), 6)
        self.assertEqual(w3e["version"], 12)
        self.assertEqual(w3e["grid"], [161, 161])
        self.assertEqual(len(doo_bytes), 24)
        self.assertEqual(doo_bytes[:4], b"W3do")
        self.assertEqual(blp_bytes[:4], b"BLP1")
        self.assertTrue(tga_bytes)

        jass_text = jass_bytes.decode("latin1")
        self.assertEqual(len(re.findall(r"^\s*globals\b", jass_text, re.M)), 1)
        self.assertEqual(len(re.findall(r"^\s*endglobals\b", jass_text, re.M)), 1)
        fn_names = re.findall(r"^\s*(?:constant\s+)?function\s+(\w+)\s+takes\b", jass_text, re.M)
        self.assertEqual(len(fn_names), len(re.findall(r"^\s*endfunction\b", jass_text, re.M)))
        self.assertEqual([n for n, c in Counter(fn_names).items() if c > 1], [])

        for marker in (
            "sc_h6_p4",
            "sc_h6_p5",
            "sc_h6_CornerOf",
            "sc_h6_OnArenaEnter",
            "return Player(RCu+6*GetRandomInt(1,3))",
        ):
            self.assertIn(marker, jass_text, f"Missing 6P marker: {marker}")

        with tempfile.NamedTemporaryFile("wb", suffix=".j", delete=False) as tf:
            tmp_path = tf.name
            tf.write(jass_bytes)
        try:
            pj_ok, pj_out = run_pjass(tmp_path, target="reforged")
            self.assertTrue(pj_ok, f"pjass 3.0 failed on 6P Hex:\n{pj_out[:1500]}")
        finally:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)

    def test_hex6p_legacy_129_audit_and_pjass(self):
        self.assertTrue(os.path.isfile(HEX6P_LEGACY_OUT), "Run build_map.py --target hex6p-both first")
        ok, details = audit_archive(HEX6P_LEGACY_OUT, target="legacy-129", verbose=False)
        self.assertTrue(ok, f"6P Hex Legacy 1.29 audit failed: {details.get('errors')}")
        self.assertEqual(details["w3i_format"], 25)
        self.assertEqual(details["w3e_version"], 11)
        for ext, ver in details["object_versions"].items():
            self.assertLessEqual(ver, 2, f"{ext} version {ver} > 2")
        self.assertEqual(details["mdx_gt_800"], [])
        self.assertEqual(details["dds_present"], [])
        self.assertLessEqual(details["object_max_str_len"], 1000)
        self.assertEqual(details["ability_slk_cols"], 95)

        storm = _load_stormlib()
        h_mpq = ctypes.c_void_p()
        self.assertTrue(storm.SFileOpenArchive(HEX6P_LEGACY_OUT.encode("utf-8"), 0, 0x100, ctypes.byref(h_mpq)))
        try:
            w3i_bytes = read_mpq_file(storm, h_mpq, "war3map.w3i")
            w3e_bytes = read_mpq_file(storm, h_mpq, "war3map.w3e")
            doo_bytes = read_mpq_file(storm, h_mpq, "war3map.doo")
            blp_bytes = read_mpq_file(storm, h_mpq, "war3mapMap.blp")
            jass_bytes = read_mpq_file(storm, h_mpq, "war3map.j")
        finally:
            storm.SFileCloseArchive(h_mpq)

        w3i = parse_w3i(w3i_bytes)
        w3e = parse_w3e(w3e_bytes)
        self.assertEqual(len(w3i["players"]), 24)
        self.assertEqual(len(w3i["forces"]), 6)
        self.assertEqual(w3e["version"], 11)
        self.assertEqual(w3e["grid"], [161, 161])
        self.assertEqual(len(doo_bytes), 24)
        self.assertEqual(blp_bytes[:4], b"BLP1")

        jass_text = jass_bytes.decode("latin1")
        self.assertEqual(len(re.findall(r"^\s*globals\b", jass_text, re.M)), 1)
        self.assertEqual(len(re.findall(r"^\s*endglobals\b", jass_text, re.M)), 1)
        fn_names = re.findall(r"^\s*(?:constant\s+)?function\s+(\w+)\s+takes\b", jass_text, re.M)
        self.assertEqual(len(fn_names), len(re.findall(r"^\s*endfunction\b", jass_text, re.M)))
        self.assertEqual([n for n, c in Counter(fn_names).items() if c > 1], [])

        for marker in (
            "sc_h6_p4",
            "sc_h6_p5",
            "sc_h6_CornerOf",
            "SCRDY startup gate bypassed",
            "call sc_l129_Init()",
            "function sc_l129_UI_RefreshPlayer",
            "function sc_l129_GetUnitZ",
            "function sc_l129_PlaySpecialEffect",
            "exitwhen i > 5",
            "if pid < 0 or pid > 5 then",
        ):
            self.assertIn(marker, jass_text, f"Missing 6P legacy runtime marker: {marker}")

        # Must contain zero WC3 1.30.0.9655 colliding symbols
        for sym in ("ANIM_TYPE_DEATH", "ANIM_TYPE_DECAY", "BlzGetUnitZ", "BlzPlaySpecialEffect", "ConvertAnimType"):
            self.assertIsNone(re.search(rf"\b{sym}\b", jass_text), f"Colliding 1.30 symbol still present in 6P: {sym}")

        with tempfile.NamedTemporaryFile("wb", suffix=".j", delete=False) as tf:
            tmp_path = tf.name
            tf.write(jass_bytes)
        try:
            pj_ok, pj_out = run_pjass(tmp_path, target="legacy-129")
            self.assertTrue(pj_ok, f"pjass 1.29 failed on 6P Hex:\n{pj_out[:1500]}")
            pj130_ok, pj130_out = run_pjass(tmp_path, target="legacy-130")
            self.assertTrue(pj130_ok, f"pjass 1.30 failed on 6P Hex:\n{pj130_out[:1500]}")
        finally:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)

    def test_no_license_file_present(self):
        self.assertFalse(os.path.exists(os.path.join(REPO_ROOT, "LICENSE")))
        self.assertFalse(os.path.exists(os.path.join(REPO_ROOT, "LICENSE.md")))


if __name__ == "__main__":
    unittest.main()
