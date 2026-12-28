#!/usr/bin/env python3
"""Single source of truth for the 6-player hexagon geometry (Survival Chaos Reborn 6P).

Layout (derived 1:1 from the 4-player original, see docs/HEX6P_DESIGN.md):
  * 4P original: square map, 4 bases in the middle of the 4 map edges, an outer lane
    ring through the 4 map corners and 4 spokes through the centre.
  * 6P: regular hexagon (centre (0,0)), 6 bases in the middle of the 6 hexagon edges,
    the outer lane ring runs along the edges and turns at the 6 hexagon corners,
    6 spokes meet in the centre. Every base keeps the exact local 4P base layout.

Conventions:
  * Position g = 0..5 == human player id. Angle alpha_g = 90 + 60*g degrees (CCW).
    g=0 top, 1 upper-left, 2 lower-left, 3 bottom, 4 lower-right, 5 upper-right.
  * CCW neighbour of g is g+1, CW neighbour g-1 (mod 6), opposite g+3.
  * Local base frame: u = outward unit vector, t = clockwise tangent
    (4P top base: u=(0,1), t=(1,0)).  local(a, b) = B_g + a*t + b*u.
  * Sector s (s = 0..5) lies between base s and base s+1 (the CCW side of base s);
    its outer corner C_s is at angle alpha_s + 30.

Uses only the Python standard library.
"""

import json
import math
import os

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
DEFAULT_LAYOUT_JSON = os.path.join(REPO_ROOT, "docs", "hex_6p_layout.json")

# ---------------------------------------------------------------- map grid
TILE = 128.0
GRID_CELLS = 160                     # 160x160 cells, 161x161 vertices
HALF_WORLD = GRID_CELLS * TILE / 2   # 10240

# ---------------------------------------------------------------- hexagon
R_BASE = 7424.0                       # apothem of the lane hexagon = base centre radius
EDGE_HALF = R_BASE * math.tan(math.radians(30))   # base -> corner along the edge (4286)
R_CORNER = R_BASE / math.cos(math.radians(30))     # centre -> lane corner (8572)
R_PLAYABLE = R_BASE + 832.0           # 4P: playable area ends 832 behind the base line
R_TERRAIN = R_BASE + 1088.0           # 4P: terrain ends 1088 behind the base line
NPOS = 6

# 4P reference values (relative to the 4P centre (64,64))
P4_BASE_R = 4992.0
P4_CENTER = (64.0, 64.0)
WARP_D = R_BASE - P4_BASE_R           # radial shift used for terrain/doodad sampling

# Lane waypoint distances (along the half-edge from the base centre / along the spoke)
EDGE_WP = [1424.0, 2380.0, 3336.0]    # 4P: wp1 at 1424 (752 behind the exit), then even spacing to the corner
SPOKE_WP = [1424.0, 2576.0, 3728.0, 4880.0, 6032.0]  # 4P spacing, spoke is 7424 long
N_SPOKE = len(SPOKE_WP)

# Rect sizes (squares, axis aligned)
WP_RECT = 640.0       # >= 64 gap between neighbouring rects on every (also slanted) lane
EXIT_RECT = 832.0   # barracks spawn exits (4P: 704 x 896); spawned units are pushed out of the barracks footprint
CORNER_RECT = 896.0
BASE_SMALL_RECT = 512.0
CENTER_RECT = 1152.0

# Gates (XX neutral bonus buildings) and their crossing lines
GATE_ALONG = 2232.0      # 4P ~2600 of 4992 along the half-edge
GATE_INWARD = 800.0      # 4P building ~800 inside the lane centre line
GATE_LINE = (-704.0, 544.0)   # 4P crossing line spans u in [-704, +544] around the lane line

# Shrines (corner camps SX)
SHRINE_FROM_CORNER = 1026.0   # distance from lane corner along the sector bisector (888 to both lanes)
SHRINE_RECT = 2250.0          # 4P capture square, one vertex at the shrine, extends outward
SHRINE_CAPTURE_R = 900.0      # 6P: capture circle around the lane corner (1800 of lane inside, 4P ~1776)

# Lane corridors are closed by tree walls (4P: cliffs/trees, corridor +-336..464)
CORRIDOR_IN = 440.0           # walkable corridor towards the sector interior (edge lanes and spokes)
CORRIDOR_OUT = 576.0          # walkable corridor behind the lane ring (towers end at +512)
WALL_INSET = (500.0, 620.0)   # two tree rows inside the sector interior, measured from the lane lines
BORDER_ROWS = (640.0, 760.0)  # tree rows behind the lane ring
BASE_CLEAR = 1250.0           # open base area (4P: big base rect)
CENTER_CLEAR = 1200.0         # open centre plaza
GATE_POCKET = 470.0           # walkable pocket around each neutral bonus building
SHRINE_POCKET = 480.0         # walkable pocket around each shrine
MARKER_POCKET = 700.0         # clearing for the two bonus-picker buildings EYT + L3T side by side
                              # (r 160 was too small: WC3 pushed EYT into the base; r 460 only fitted two
                              # 8x8 Foundations: an upgraded bonus building with a 16x16 footprint pushed
                              # the second one out of the clearing into the lane, playtest 6)
MARKER_LOCAL = (-1472.0, -1984.0)  # centre of the bonus-picker clearing in the local base frame (4P EYT: -1152, -1088)
MARKER_HALF = 256.0           # EYT stands in the clearing centre; L3T is put next to it by WC3 (4P), expected 256 along the edge
MARKER_MAX_FOOTPRINT = 512.0  # largest bonus building footprint (16x16 pathing cells)
# Lane units spawn at 96/128/160 along the barracks facing (4P); that point lies inside the 12x12
# barracks footprint and WC3 pushes the unit to the nearest free cell, which on the 60 degree bases is
# a side of the barracks (into the base). 6P spawns them in front of the footprint instead.
SPAWN_OFFSETS = (288.0, 320.0, 352.0)
INTERIOR_TREE_STEP = 330.0

# Inner fence ring (flyers that try to cut through the sector interior)
FENCE_EDGE_INSET = 850.0      # 4P kTR/luT strips ~830-880 inside the edge lanes
FENCE_SPOKE_INSET = 1100.0    # 4P SHT/Jm strips ~1100 beside the spokes
FENCE_CELL = 192.0
FENCE_STEP = 128.0

POS_NAMES = ["Top", "Top-Left", "Bottom-Left", "Bottom", "Bottom-Right", "Top-Right"]
POS_COLORS = ["#e03c31", "#2563eb", "#14b8a6", "#9333ea", "#eab308", "#f97316"]
FORCE_NAMES = ["Red", "Blue", "Teal", "Purple", "Yellow", "Orange"]


def deg(g):
    return 90.0 + 60.0 * g


def unit(angle_deg):
    a = math.radians(angle_deg)
    return (math.cos(a), math.sin(a))


def frame(g):
    """Returns (B, u, t) for position g."""
    u = unit(deg(g))
    t = (u[1], -u[0])          # clockwise tangent: (sin a, -cos a)
    b = (R_BASE * u[0], R_BASE * u[1])
    return b, u, t


def local(g, a, b):
    B, u, t = frame(g)
    return (B[0] + a * t[0] + b * u[0], B[1] + a * t[1] + b * u[1])


def corner(s):
    u = unit(deg(s) + 30.0)
    return (R_CORNER * u[0], R_CORNER * u[1])


def r1(v):
    return round(float(v), 1)


def sq(cx, cy, size):
    h = size / 2.0
    return [r1(cx - h), r1(cy - h), r1(cx + h), r1(cy + h)]


def snap32(v):
    return float(int(round(v / 32.0)) * 32)


def snap64_sym(v):
    """Nearest multiple of 64; exact halves round towards zero so that mirrored bases stay mirrored."""
    q = v / 64.0
    n = math.floor(abs(q) + 0.5 - 1e-9)
    return float(math.copysign(n * 64, q)) if n else 0.0


def building_pos(g, a, b):
    """Base building at local offset (a, b): the main building is snapped to the 64 grid and every
    other building keeps a 64-grid offset from it, so each base is exactly point-symmetric around its
    main building (WC3 snaps structures to the build grid anyway; 4P used 64-grid positions only)."""
    B, u, t = frame(g)
    mx, my = snap64_sym(B[0]), snap64_sym(B[1])
    ox, oy = a * t[0] + b * u[0], a * t[1] + b * u[1]
    return (mx + snap64_sym(ox), my + snap64_sym(oy))


def inside_hex(px, py, apothem):
    """Point inside the regular hexagon with flat top/bottom edges (edge midpoints at 90+60g)."""
    for g in range(NPOS):
        u = unit(deg(g))
        if px * u[0] + py * u[1] > apothem:
            return False
    return True


def seg_cells(p0, p1, half_width, cell=FENCE_CELL, step=FENCE_STEP):
    """Axis-aligned square cells covering the thick segment p0->p1 (for JASS regions)."""
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    length = math.hypot(dx, dy)
    n = max(1, int(math.ceil(length / step)))
    nx, ny = (-dy / length, dx / length) if length > 0 else (0.0, 0.0)
    cells = []
    k = max(0, int(math.floor(half_width / step)))
    for i in range(n + 1):
        f = i / n
        cx, cy = p0[0] + dx * f, p0[1] + dy * f
        for j in range(-k, k + 1):
            ox, oy = cx + nx * j * step, cy + ny * j * step
            cells.append(sq(ox, oy, cell))
    return cells


def line_intersect(p, d, q, e):
    """Intersection of p + s*d and q + r*e."""
    den = d[0] * e[1] - d[1] * e[0]
    s = ((q[0] - p[0]) * e[1] - (q[1] - p[1]) * e[0]) / den
    return (p[0] + s * d[0], p[1] + s * d[1])


def build_layout():
    positions = []
    for g in range(NPOS):
        B, u, t = frame(g)
        a = deg(g)
        p = {
            "g": g,
            "name": POS_NAMES[g],
            "angle": a,
            "u": [r1(u[0] * 1e6) / 1e6, r1(u[1] * 1e6) / 1e6],
            "t": [r1(t[0] * 1e6) / 1e6, r1(t[1] * 1e6) / 1e6],
            "base": [r1(B[0]), r1(B[1])],
            "slots": {"human": g, "bot_left": g + 6, "bot_center": g + 12, "bot_right": g + 18},
            "ccw": (g + 1) % NPOS,
            "cw": (g - 1) % NPOS,
            "opp": (g + 3) % NPOS,
        }
        # 4P Lis() layout (relative to the base centre in the local frame)
        # (64-grid, point-symmetric around the main building, see building_pos)
        p["buildings"] = {
            "main": [*map(r1, building_pos(g, 0, 0)), r1(a + 180.0)],
            "cw_barracks": [*map(r1, building_pos(g, 576, 0)), r1(a - 90.0)],     # vAR
            "ccw_barracks": [*map(r1, building_pos(g, -576, 0)), r1(a + 90.0)],   # XxR
            "center_barracks": [*map(r1, building_pos(g, 0, -576)), r1(a + 180.0)],  # o4T
            "towers": [
                [*map(r1, building_pos(g, -384, -384)), r1(225.0 + a - 90.0)],
                [*map(r1, building_pos(g, -384, 384)), r1(135.0 + a - 90.0)],
                [*map(r1, building_pos(g, 384, 384)), r1(45.0 + a - 90.0)],
                [*map(r1, building_pos(g, 384, -384)), r1(315.0 + a - 90.0)],
            ],
            "marker": [*map(r1, local(g, MARKER_LOCAL[0], MARKER_LOCAL[1])), 270.0],  # EYT in the clearing centre (exact rotation like the trees)
            "marker2": [*map(r1, local(g, MARKER_LOCAL[0] - MARKER_HALF, MARKER_LOCAL[1])), 270.0],  # L3T expected spot (WC3 places it next to EYT)
            "marker_center": [*map(r1, local(g, MARKER_LOCAL[0], MARKER_LOCAL[1]))],
        }
        # Dragon Keep summon points (4P i7/AZT top table): (a,b) in the local frame
        p["dragon_points"] = [list(map(r1, local(g, a_, b_))) for a_, b_ in (
            (-594, 244), (-594, -256), (-254, -831), (316, -831), (466, -256), (466, 244))]
        exits = {
            "center": local(g, 0, -672),
            "ccw": local(g, -672, 32),
            "cw": local(g, 672, 32),
        }
        p["exits"] = {k: sq(v[0], v[1], EXIT_RECT) for k, v in exits.items()}
        p["exit_points"] = {k: [r1(v[0]), r1(v[1])] for k, v in exits.items()}
        p["ccw_wps"] = [list(map(r1, local(g, -d, 0))) for d in EDGE_WP]
        p["cw_wps"] = [list(map(r1, local(g, d, 0))) for d in EDGE_WP]
        p["spoke_wps"] = [list(map(r1, local(g, 0, -d))) for d in SPOKE_WP]
        p["base_small"] = sq(B[0], B[1], BASE_SMALL_RECT)
        # 4P big base rect: t in [-1376,1440], u in [-1312,768] -> rotated -> use a centred square
        c_big = local(g, 32, -272)
        p["base_big"] = sq(c_big[0], c_big[1], 2816.0)
        # Gates on this base's two half-edges (building + crossing line)
        gates = {}
        for side, sgn in (("ccw", -1.0), ("cw", 1.0)):
            bx, by = local(g, sgn * GATE_ALONG, -GATE_INWARD)
            l0 = local(g, sgn * GATE_ALONG, GATE_LINE[0])
            l1 = local(g, sgn * GATE_ALONG, GATE_LINE[1])
            gates[side] = {
                "building": [r1(bx), r1(by)],
                "line": [list(map(r1, l0)), list(map(r1, l1))],
                "line_center": list(map(r1, local(g, sgn * GATE_ALONG, 0))),
                "line_cells": seg_cells(l0, l1, 0.0, cell=192.0, step=96.0),
            }
        p["gates"] = gates
        positions.append(p)

    sectors = []
    for s in range(NPOS):
        a = deg(s) + 30.0
        u = unit(a)
        C = corner(s)
        shrine = (C[0] - SHRINE_FROM_CORNER * u[0], C[1] - SHRINE_FROM_CORNER * u[1])
        d = SHRINE_RECT / math.sqrt(2.0)
        rc = (shrine[0] + d * u[0], shrine[1] + d * u[1])
        # Hidden per-player shrine copies (parking): a short row further inside the sector
        tdir = (-u[1], u[0])
        park = []
        for pid in range(NPOS):
            off = (pid - 2.5) * 160.0
            off = (pid - 2.5) * 50.0
            park.append([r1(shrine[0] - 150 * u[0] + off * tdir[0]),
                         r1(shrine[1] - 150 * u[1] + off * tdir[1])])
        # Inner fence quad of the sector: base s CCW edge, base s+1 CW edge, spoke s, spoke s+1
        Bs, us, ts = frame(s)
        Bn, un, tn = frame((s + 1) % NPOS)
        e1_p = (Bs[0] - FENCE_EDGE_INSET * us[0], Bs[1] - FENCE_EDGE_INSET * us[1])
        e1_d = (-ts[0], -ts[1])
        e2_p = (Bn[0] - FENCE_EDGE_INSET * un[0], Bn[1] - FENCE_EDGE_INSET * un[1])
        e2_d = tn
        s1_p = (-FENCE_SPOKE_INSET * ts[0], -FENCE_SPOKE_INSET * ts[1])   # spoke s shifted to the CCW side
        s1_d = us
        s2_p = (FENCE_SPOKE_INSET * tn[0], FENCE_SPOKE_INSET * tn[1])     # spoke s+1 shifted to its CW side
        s2_d = un
        q_e1s1 = line_intersect(e1_p, e1_d, s1_p, s1_d)
        q_e1e2 = line_intersect(e1_p, e1_d, e2_p, e2_d)
        q_e2s2 = line_intersect(e2_p, e2_d, s2_p, s2_d)
        q_s1s2 = line_intersect(s1_p, s1_d, s2_p, s2_d)

        def shorten(p0, p1, k=0.0):
            return ((p0[0] + (p1[0] - p0[0]) * k, p0[1] + (p1[1] - p0[1]) * k),
                    (p1[0] - (p1[0] - p0[0]) * k, p1[1] - (p1[1] - p0[1]) * k))

        fences = []
        for name, (p0, p1), lane in (
            ("edge_s", shorten(q_e1s1, q_e1e2), {"g": s, "lane": "ccw", "wp": 1}),
            ("edge_n", shorten(q_e1e2, q_e2s2), {"g": (s + 1) % NPOS, "lane": "cw", "wp": 1}),
            ("spoke_s", shorten(q_s1s2, q_e1s1), {"g": s, "lane": "spoke", "wp": 2}),
            ("spoke_n", shorten(q_s1s2, q_e2s2), {"g": (s + 1) % NPOS, "lane": "spoke", "wp": 2}),
        ):
            fences.append({
                "name": name,
                "segment": [list(map(r1, p0)), list(map(r1, p1))],
                "target": lane,
                "cells": seg_cells(p0, p1, 0.0),
            })
        sectors.append({
            "s": s,
            "angle": a,
            "between": [s, (s + 1) % NPOS],
            "corner": list(map(r1, C)),
            "corner_rect": sq(C[0], C[1], CORNER_RECT),
            "shrine": list(map(r1, shrine)),
            "shrine_rect": sq(rc[0], rc[1], SHRINE_RECT),
            "shrine_capture": [r1(C[0]), r1(C[1]), SHRINE_CAPTURE_R],
            "shrine_park": park,
            "fence_quad": [list(map(r1, q)) for q in (q_e1s1, q_e1e2, q_e2s2, q_s1s2)],
            "fences": fences,
        })

    # playable rect = bounding box of the playable hexagon (150 x 130 cells); camera bounds = playable
    # rect minus the engine camera margins (512 left/right, 256 bottom/top), exactly like the 4P map
    play_x, play_y = 9600.0, 8320.0
    cam_x, cam_y = play_x - 512.0, play_y - 256.0
    layout = {
        "schema": "survivalchaos-6p-hex-v2",
        "map": {
            "cells": [GRID_CELLS, GRID_CELLS],
            "half_world": HALF_WORLD,
            "r_base": R_BASE,
            "edge_half": r1(EDGE_HALF),
            "r_corner": r1(R_CORNER),
            "r_playable": R_PLAYABLE,
            "r_terrain": R_TERRAIN,
            "playable_rect": [-play_x, -play_y, play_x, play_y],
            "camera_bounds": [-cam_x, -cam_y, cam_x, cam_y],
            "playable_cells": [150, 130],
            "camera_complement": [5, 5, 15, 15],
        },
        "center": {
            "point": [0.0, 0.0],
            "rect": sq(0, 0, CENTER_RECT),
            "rift_rect": [-640.0, -608.0, 640.0, 608.0],
            "midboss": [0.0, 0.0],
            "ward": [0.0, 0.0],
        },
        "positions": positions,
        "sectors": sectors,
        "edge_wp": EDGE_WP,
        "spoke_wp": SPOKE_WP,
    }
    return layout


# --------------------------------------------------------- walkability
def sector_interior(px, py, inset):
    """Sector index s if the point lies inside the interior of sector s (at least `inset` away from
    the two edge lanes and the two spokes bounding it), else -1."""
    for s in range(NPOS):
        _, us, ts = frame(s)
        _, un, tn = frame((s + 1) % NPOS)
        if (px * us[0] + py * us[1] <= R_BASE - inset and px * un[0] + py * un[1] <= R_BASE - inset
                and px * ts[0] + py * ts[1] <= -inset and px * tn[0] + py * tn[1] >= inset):
            return s
    return -1


def pockets(layout):
    out = []
    for p in layout["positions"]:
        out.append((p["base"][0], p["base"][1], BASE_CLEAR))
        out.append((p["buildings"]["marker_center"][0], p["buildings"]["marker_center"][1], MARKER_POCKET))
        for side in ("ccw", "cw"):
            b = p["gates"][side]["building"]
            out.append((b[0], b[1], GATE_POCKET))
    for sct in layout["sectors"]:
        out.append((sct["shrine"][0], sct["shrine"][1], SHRINE_POCKET))
    out.append((0.0, 0.0, CENTER_CLEAR))
    return out


def walkable(px, py, pk):
    if not inside_hex(px, py, R_BASE + CORRIDOR_OUT):
        return False
    if sector_interior(px, py, CORRIDOR_IN) < 0:
        return True
    for x, y, r in pk:
        if (px - x) ** 2 + (py - y) ** 2 <= r * r:
            return True
    return False


def rot_rect_rects(cx, cy, angle_deg, half_along, half_across, strip=64.0):
    """Axis-aligned rects whose union covers the rectangle centred at (cx,cy), long axis at angle_deg."""
    a = math.radians(angle_deg)
    d = (math.cos(a), math.sin(a))
    n = (-d[1], d[0])
    corners = [(cx + sa * half_along * d[0] + sb * half_across * n[0],
                cy + sa * half_along * d[1] + sb * half_across * n[1]) for sa, sb in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    if abs(math.sin(2 * a)) < 1e-6:   # axis aligned
        xs = [c[0] for c in corners]
        ys = [c[1] for c in corners]
        return [[r1(min(xs)), r1(min(ys)), r1(max(xs)), r1(max(ys))]]
    xs = [c[0] for c in corners]
    x0, x1 = min(xs), max(xs)
    out = []
    x = x0
    while x < x1 - 1e-6:
        xa, xb = x, min(x + strip, x1)
        lo, hi = None, None
        for k in range(4):
            p0, p1 = corners[k], corners[(k + 1) % 4]
            for xv in (xa, xb):
                if min(p0[0], p1[0]) - 1e-6 <= xv <= max(p0[0], p1[0]) + 1e-6 and abs(p1[0] - p0[0]) > 1e-9:
                    yv = p0[1] + (p1[1] - p0[1]) * (xv - p0[0]) / (p1[0] - p0[0])
                    lo = yv if lo is None else min(lo, yv)
                    hi = yv if hi is None else max(hi, yv)
            for c in (p0,):
                if xa <= c[0] <= xb:
                    lo = c[1] if lo is None else min(lo, c[1])
                    hi = c[1] if hi is None else max(hi, c[1])
        out.append([r1(xa), r1(lo), r1(xb), r1(hi)])
        x += strip
    return out


# --------------------------------------------------------- 4P -> 6P sampling
def to_template(px, py, mirror_side=-1.0):
    """Maps a 6P world point to a point of the 4P template (4P top base sector).

    Returns (x4, y4, kind) with kind in {'sector', 'center'}; the 4P point is in 4P
    world coordinates.  mirror_side=-1 samples the 4P top base's CCW (west) half for
    both halves of every 6P base sector (mirror symmetric, seamless at the corners).
    """
    ang = math.degrees(math.atan2(py, px)) % 360.0
    g = int(((ang - 60.0) % 360.0) // 60.0)   # sector of base g covers [alpha_g-30, alpha_g+30)
    B, u, t = frame(g)
    yy = px * u[0] + py * u[1]
    aa = px * t[0] + py * t[1]
    y4 = yy - WARP_D
    if y4 <= 64.0:
        return P4_CENTER[0], P4_CENTER[1], "center"
    a4 = abs(aa) * y4 * math.sqrt(3.0) / max(yy, 1.0)
    a4 = min(a4, y4)
    return P4_CENTER[0] + mirror_side * a4, P4_CENTER[1] + y4, "sector"


def write_layout(path=DEFAULT_LAYOUT_JSON):
    layout = build_layout()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    slim = json.loads(json.dumps(layout))
    for p in slim["positions"]:
        for gte in p["gates"].values():
            gte["line_cells"] = len(gte["line_cells"])
    for s in slim["sectors"]:
        for f in s["fences"]:
            f["cells"] = len(f["cells"])
    with open(path, "w", encoding="utf-8") as f:
        json.dump(slim, f, indent=1)
        f.write("\n")
    return layout


if __name__ == "__main__":
    lay = write_layout()
    p0 = lay["positions"][0]
    print("[OK] wrote", DEFAULT_LAYOUT_JSON)
    print("base0", p0["base"], "corner0", lay["sectors"][0]["corner"], "camera", lay["map"]["camera_bounds"])
