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
import struct  # noqa: E402
from collections import Counter  # noqa: E402


HEX6P_JASS_MARKERS = (
    "function sc6_InitGeometry",
    "function sc6_Next",
    "function sc6_OnWp",
    "function sc6_CreateGates",
    "function sc6_CreateShrineCopies",
    "set BsR=Player(bj_PLAYER_NEUTRAL_EXTRA)",
    "return Player(RCu+6*GetRandomInt(1,3))",
    "set EQ[xis]=CreateUnit(Cis,cis,sc6_bldX[xis*10],sc6_bldY[xis*10],Gis*1.+180.)",
    "function sc6_Diag",
)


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
        self.assertEqual(doo_bytes[:4], b"W3do")
        self.assertGreater(struct.unpack_from("<I", doo_bytes, 12)[0], 1000, "6P map must contain trees")
        self.assertEqual(w3i["playable_size"], [150, 130])
        self.assertEqual(blp_bytes[:4], b"BLP1")
        self.assertTrue(tga_bytes)

        jass_text = jass_bytes.decode("latin1")
        self.assertEqual(len(re.findall(r"^\s*globals\b", jass_text, re.M)), 1)
        self.assertEqual(len(re.findall(r"^\s*endglobals\b", jass_text, re.M)), 1)
        fn_names = re.findall(r"^\s*(?:constant\s+)?function\s+(\w+)\s+takes\b", jass_text, re.M)
        self.assertEqual(len(fn_names), len(re.findall(r"^\s*endfunction\b", jass_text, re.M)))
        self.assertEqual([n for n, c in Counter(fn_names).items() if c > 1], [])

        for marker in HEX6P_JASS_MARKERS:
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
        self.assertEqual(doo_bytes[:4], b"W3do")
        self.assertGreater(struct.unpack_from("<I", doo_bytes, 12)[0], 1000, "6P map must contain trees")
        self.assertEqual(blp_bytes[:4], b"BLP1")

        jass_text = jass_bytes.decode("latin1")
        self.assertEqual(len(re.findall(r"^\s*globals\b", jass_text, re.M)), 1)
        self.assertEqual(len(re.findall(r"^\s*endglobals\b", jass_text, re.M)), 1)
        fn_names = re.findall(r"^\s*(?:constant\s+)?function\s+(\w+)\s+takes\b", jass_text, re.M)
        self.assertEqual(len(fn_names), len(re.findall(r"^\s*endfunction\b", jass_text, re.M)))
        self.assertEqual([n for n, c in Counter(fn_names).items() if c > 1], [])

        for marker in HEX6P_JASS_MARKERS + (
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

    def test_hex6p_geometry_router_and_pathing(self):
        """Static checks of the 6P layout: every lane unit reaches its target base, every routed point is
        walkable, base buildings stand on walkable ground and the six sectors are exact rotations."""
        import math
        sys.path.insert(0, os.path.join(REPO_ROOT, "scripts"))
        import hex6p_geometry as geo
        import hex6p_jass_lib as lib
        layout = geo.build_layout()
        hop, dist = lib.route_tables(layout)
        for t in range(6):
            goal = lib.WP_BASE + 16 * t + 14
            for (tt, node), _ in dist.items():
                if tt != t:
                    continue
                cur, steps = node, 0
                while cur != goal:
                    cur = hop[(t, cur)]
                    steps += 1
                    self.assertLess(steps, 40, f"routing loop towards base {t} from node {node}")
        pk = geo.pockets(layout)
        for p in layout["positions"]:
            pts = [p["base"]] + p["ccw_wps"] + p["cw_wps"] + p["spoke_wps"] + list(p["exit_points"].values())
            for x, y in pts:
                self.assertTrue(geo.walkable(x, y, pk), f"waypoint ({x},{y}) not walkable")
            for key in ("main", "cw_barracks", "ccw_barracks", "center_barracks"):
                x, y = p["buildings"][key][:2]
                for dx in (-192, 192):
                    for dy in (-192, 192):
                        self.assertTrue(geo.walkable(x + dx, y + dy, pk), f"P{p['g']} {key} footprint blocked")
        for s in layout["sectors"]:
            self.assertTrue(geo.walkable(*s["corner"], pk))
        # bonus-picker building EYT (8x8 pathing = 256) must fit into its clearing with tree clearance,
        # otherwise WC3 pushes it into the base (playtest 2); its clearing stays separate from the base
        self.assertGreaterEqual(geo.MARKER_POCKET, 128 * math.sqrt(2) + 96)
        for p in layout["positions"]:
            cx, cy = p["buildings"]["marker_center"][:2]
            self.assertGreater(math.hypot(cx - p["base"][0], cy - p["base"][1]) - geo.MARKER_POCKET, geo.BASE_CLEAR)
            # EYT and its double-bonus copy L3T side by side; both must keep their spot even after
            # upgrading into a bonus building with a 16x16 footprint (playtest 6: the second one was
            # pushed out of the clearing into the lane)
            h = geo.MARKER_MAX_FOOTPRINT / 2
            m1, m2 = p["buildings"]["marker"][:2], p["buildings"]["marker2"][:2]
            self.assertGreaterEqual(math.hypot(m1[0] - m2[0], m1[1] - m2[1]), geo.MARKER_MAX_FOOTPRINT + 64 - 1)
            self.assertLessEqual(math.hypot(m1[0] - m2[0], m1[1] - m2[1]), geo.MARKER_MAX_FOOTPRINT + 128)
            for key in ("marker", "marker2"):
                mx, my = p["buildings"][key][:2]
                for dx in (-h, 0, h):
                    for dy in (-h, 0, h):
                        self.assertTrue(geo.walkable(mx + dx, my + dy, pk), f"P{p['g']} {key} footprint blocked")
                        self.assertLess(math.hypot(mx + dx - cx, my + dy - cy), geo.MARKER_POCKET - 40)
            # the clearing stays closed: no lane, gate or base pocket reaches it
            for q in pk:
                if (q[0], q[1]) == (cx, cy):
                    continue
                self.assertGreater(math.hypot(q[0] - cx, q[1] - cy) - q[2] - geo.MARKER_POCKET, 150,
                                   f"P{p['g']} bonus clearing touches pocket {q}")
        # base buildings: 64 grid, exactly point-symmetric around the main building (playtest: barracks
        # looked off-centre on the slanted bases)
        for p in layout["positions"]:
            b = p["buildings"]
            m = b["main"]
            pts = [b["cw_barracks"], b["ccw_barracks"], b["center_barracks"]] + b["towers"]
            for q in [m] + pts:
                self.assertEqual(q[0] % 64, 0, f"P{p['g']} building x not on the 64 grid: {q}")
                self.assertEqual(q[1] % 64, 0, f"P{p['g']} building y not on the 64 grid: {q}")
            self.assertEqual(b["cw_barracks"][0] - m[0], m[0] - b["ccw_barracks"][0])
            self.assertEqual(b["cw_barracks"][1] - m[1], m[1] - b["ccw_barracks"][1])
            self.assertEqual(b["towers"][0][0] - m[0], m[0] - b["towers"][2][0])
            self.assertEqual(b["towers"][1][1] - m[1], m[1] - b["towers"][3][1])
            # barracks spawn points (6P offsets along the facing) lie inside their exit rects, in front of
            # every building footprint (12x12 barracks, 16x16 main, 8x8 towers + unit radius) and on walkable
            # ground, so WC3 does not push fresh units into the base on the 60 degree positions
            boxes = [(m, 256 + 24)] + [(b[k], 192 + 24) for k in ("cw_barracks", "ccw_barracks", "center_barracks")] \
                + [(t, 128 + 24) for t in b["towers"]]
            for key, ex in (("cw_barracks", "cw"), ("ccw_barracks", "ccw"), ("center_barracks", "center")):
                x, y, f = b[key]
                for d in geo.SPAWN_OFFSETS:
                    sx, sy = x + d * math.cos(math.radians(f)), y + d * math.sin(math.radians(f))
                    r = p["exits"][ex]
                    self.assertTrue(r[0] <= sx <= r[2] and r[1] <= sy <= r[3], f"P{p['g']} {key} spawn outside exit")
                    self.assertTrue(geo.walkable(sx, sy, pk), f"P{p['g']} {key} spawn not walkable")
                    for (bx, by, *_), hh in boxes:
                        self.assertFalse(abs(sx - bx) < hh and abs(sy - by) < hh, f"P{p['g']} {key} spawn inside a building")
        # 6-fold symmetry of the bases
        b0 = layout["positions"][0]["base"]
        for g, p in enumerate(layout["positions"]):
            a = math.radians(60 * g)
            exp = (b0[0] * math.cos(a) - b0[1] * math.sin(a), b0[0] * math.sin(a) + b0[1] * math.cos(a))
            self.assertAlmostEqual(p["base"][0], exp[0], delta=1.0)
            self.assertAlmostEqual(p["base"][1], exp[1], delta=1.0)

    def test_hex6p_converted_jass_semantics(self):
        """Regression checks for the 4P->6P root causes (missing main building, 4-player chains)."""
        sys.path.insert(0, os.path.join(REPO_ROOT, "scripts"))
        import convert_6p_jass as conv
        import hex6p_geometry as geo
        with open(os.path.join(REPO_ROOT, "map", "extract", "war3map.j"), encoding="latin1") as f:
            src = f.read()
        S = conv.convert_jass(src, geo.build_layout())
        self.assertEqual(conv.structural_check(S.text), [])
        lis = S.fn_text("Lis")
        builder = lis[lis.index("generic base builder"):]
        # main building type must be assigned before the main building is created (4P bug cause)
        self.assertLess(builder.index("set cis=QmT[xis]"), builder.index("set EQ[xis]=CreateUnit("))
        self.assertLess(builder.index("set cis=NwT[xis]"), builder.index("set vAR[xis]=CreateUnit("))
        for fn in ("SVs", "SNs", "JNA", "ehu", "b7A", "Mws", "aRm", "jfA", "cjA", "obm", "ptu", "ykd",
                   "FlA", "Opd", "tMm", "IOm", "rcm", "sVd", "xYA", "pfm", "L5d", "Ktd", "Jid", "w9s"):
            body = S.fn_text(fn)
            self.assertIsNone(re.search(r"(?<![A-Za-z0-9_$])(mU|IRT|N1T|c8T|d0T|kaT|Gj|gM)(?![A-Za-z0-9_])", body),
                              f"{fn} still contains 4-position code")
        # playtest 4: with every opponent defeated (empty slots) the router returned no target and the
        # units stopped at their first waypoint; lanes must keep walking like the fixed 4P waypoints
        self.assertIn("sc6_AnyEnemyAlive(", S.fn_text("sc6_Next"))
        self.assertIn("return ModuloInteger(", S.fn_text("sc6_PickTarget").split("// no living enemy")[-1])
        # no sc6_* parameter or local may carry the name of a global (obfuscated 1-3 letter globals)
        gm = re.search(r"(?ms)^globals\s*$(.*?)^endglobals", S.text)
        gnames = set(re.findall(r"(?m)^\s*(?:constant\s+)?\w+\s+(?:array\s+)?(\w+)", gm.group(1)))
        for m in re.finditer(r"(?ms)^function (sc6_\w+) takes (.*?) returns \w+\n(.*?)^endfunction", S.text):
            names = [p.split()[-1] for p in m.group(2).split(",") if p.strip() != "nothing"]
            names += re.findall(r"(?m)^local\s+\w+\s+(?:array\s+)?(\w+)", m.group(3))
            self.assertEqual([v for v in names if v in gnames], [], f"{m.group(1)} shadows globals")
        # playtest 5: WC3 parses the integer part of real literals as int32; 999999999999. became
        # negative and sc6_NearestNode never found a node (position router + idle reroute failed)
        for m in re.finditer(r"(?ms)^function (sc6_\w+) takes .*?^endfunction", S.text):
            code = re.sub(r'"(?:[^"\\]|\\.)*"|//[^\n]*', "", m.group(0))
            for lit in re.findall(r"(?<![\w$.])(\d+)(?:\.\d*)?", code):
                self.assertLess(int(lit), 2 ** 31, f"{m.group(1)}: literal {lit} >= 2^31")
        main = S.fn_text("main")
        # router triggers must be registered before the package inits (a failing Wurst package init
        # kills the main thread via WKm -> 1/0); AI/gate hooks run from a 0 s timer
        self.assertLess(main.index('call ExecuteFunc("sc6_InitTriggers")'), main.index("TriggerEvaluate("))
        self.assertIn("call TimerStart(CreateTimer(),0.,false,function sc6_LateInit)", main)
        self.assertNotIn('call ExecuteFunc("sc6_InitAi")', main)
        self.assertTrue(main.rstrip().endswith("set sc6_mainDone=true\nendfunction"))
        self.assertIn("call SetPlayers(24)", S.fn_text("config"))

    def test_no_license_file_present(self):
        self.assertFalse(os.path.exists(os.path.join(REPO_ROOT, "LICENSE")))
        self.assertFalse(os.path.exists(os.path.join(REPO_ROOT, "LICENSE.md")))


if __name__ == "__main__":
    unittest.main()
