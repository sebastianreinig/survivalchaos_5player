#!/usr/bin/env python3
"""Generate the 160x160 Flat-Top 6-Player Hexagon geometry and WC3 terrain files.

Locked specification (Survival Chaos Reborn v1.59c -> 6P Hexagon prototype):
  - Grid:          160x160 cells (161x161 vertices, 20480x20480 world units, [-10240, +10240])
  - Orientation:   Flat-Top Regular Hexagon (corners East, NE, NW, West, SW, SE)
  - Radii:         R_hex = 7168 (56 tiles), R_base = 5888 (46 tiles), R_arena = 1152 (9 tiles)
  - Topology:      6 corner bases, 3 lanes per base (Left edge, Center spoke via (0,0), Right edge)
  - Slots:         24/24 (6 human: 0..5, left bot: 6..11, center bot: 12..17, right bot: 18..23)
  - Helper moves:  BsR -> PLAYER_NEUTRAL_EXTRA (26), Edm/c3A/QeT -> PLAYER_NEUTRAL_PASSIVE (27),
                   FogModifier -> human players (0..5), "FLO" -> false
  - Targets:       Reforged (w3e v12, 8 B/vertex) and Legacy 1.29/1.30 (w3e v11, 7 B/vertex)

Uses only the Python 3 standard library. Does NOT modify map/base/.
"""

import argparse
import json
import math
import os
import struct

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
DEFAULT_BASE_W3E = os.path.join(REPO_ROOT, "map", "extract", "war3map.w3e")
DEFAULT_OUT_DIR = os.path.join(REPO_ROOT, "map", "work", "hex6p")
DEFAULT_DOCS_DIR = os.path.join(REPO_ROOT, "docs")

TILE_SIZE = 128.0
PATH_CELL_SIZE = 32.0
GRID_CELLS = 160
GRID_VERTS = GRID_CELLS + 1  # 161
HALF_WORLD = GRID_CELLS * TILE_SIZE / 2.0  # 10240.0

R_HEX = 7168.0
R_BASE = 5888.0
R_ARENA = 1152.0
LANE_HALF_WIDTH = 512.0
BASE_RADIUS = 1024.0
SPAWN_OFFSET = 896.0
RECT_HALF = 320.0

CORNER_META = [
    (0, "East (Right)", 0, "#e03c31", "Red"),
    (1, "NE (Top-Right)", 60, "#2563eb", "Blue"),
    (2, "NW (Top-Left)", 120, "#14b8a6", "Teal"),
    (3, "West (Left)", 180, "#9333ea", "Purple"),
    (4, "SW (Bottom-Left)", 240, "#eab308", "Yellow"),
    (5, "SE (Bottom-Right)", 300, "#f97316", "Orange"),
]


def snap32(val):
    return int(round(val / 32.0) * 32)


def dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def point_to_segment_dist(px, py, ax, ay, bx, by):
    abx, aby = bx - ax, by - ay
    denom = abx * abx + aby * aby
    if denom == 0.0:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * abx + (py - ay) * aby) / denom))
    cx, cy = ax + t * abx, ay + t * aby
    return math.hypot(px - cx, py - cy)


def inside_regular_flat_top_hex(px, py, radius):
    """Exact point-in-regular-flat-top-hexagon test."""
    ax, ay = abs(px), abs(py)
    if ay > radius * math.sqrt(3.0) / 2.0:
        return False
    return (ax * math.sqrt(3.0) + ay) <= radius * math.sqrt(3.0)


def make_rect(cx, cy, hw=RECT_HALF, hh=RECT_HALF):
    return {
        "center": [round(cx, 1), round(cy, 1)],
        "min_x": float(snap32(cx - hw)),
        "min_y": float(snap32(cy - hh)),
        "max_x": float(snap32(cx + hw)),
        "max_y": float(snap32(cy + hh)),
    }


def unit_vec(ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    length = math.hypot(dx, dy)
    return (dx / length, dy / length) if length > 0 else (0.0, 0.0)


def build_layout():
    hex_corners = []
    base_centers = []
    for idx, label, deg, color, cname in CORNER_META:
        rad = math.radians(deg)
        hx, hy = snap32(R_HEX * math.cos(rad)), snap32(R_HEX * math.sin(rad))
        bx, by = snap32(R_BASE * math.cos(rad)), snap32(R_BASE * math.sin(rad))
        hex_corners.append([hx, hy])
        base_centers.append([bx, by])

    players = []
    edge_segments = []
    spoke_segments = []
    for i in range(6):
        left_i = (i + 1) % 6
        opp_i = (i + 3) % 6
        right_i = (i - 1) % 6
        bx, by = base_centers[i]
        lx, ly = base_centers[left_i]
        rx, ry = base_centers[right_i]

        edge_segments.append([base_centers[i], base_centers[left_i]])
        spoke_segments.append([base_centers[i], [0, 0]])

        ul = unit_vec(bx, by, lx, ly)
        uc = unit_vec(bx, by, 0.0, 0.0)
        ur = unit_vec(bx, by, rx, ry)

        spawns = {
            "left": make_rect(bx + ul[0] * SPAWN_OFFSET, by + ul[1] * SPAWN_OFFSET),
            "center": make_rect(bx + uc[0] * SPAWN_OFFSET, by + uc[1] * SPAWN_OFFSET),
            "right": make_rect(bx + ur[0] * SPAWN_OFFSET, by + ur[1] * SPAWN_OFFSET),
        }

        def lane_waypoints(tx, ty):
            pts = []
            for frac in (0.28, 0.50, 0.72):
                pts.append(make_rect(bx + (tx - bx) * frac, by + (ty - by) * frac, 256.0, 256.0))
            return pts

        _, label, deg, color, cname = CORNER_META[i]
        players.append({
            "player_id": i,
            "corner": label,
            "angle_deg": deg,
            "color_name": cname,
            "color_hex": color,
            "slots": {
                "human": i,
                "bot_left": i + 6,
                "bot_center": i + 12,
                "bot_right": i + 18,
            },
            "targets": {
                "left": left_i,
                "center_opposite": opp_i,
                "right": right_i,
            },
            "hex_corner": hex_corners[i],
            "base_center": [bx, by],
            "base_rect": make_rect(bx, by, 448.0, 448.0),
            "spawns": spawns,
            "waypoints": {
                "left": lane_waypoints(lx, ly),
                "center_to_arena": lane_waypoints(0.0, 0.0),
                "right": lane_waypoints(rx, ry),
            },
        })

    edge_lengths = [round(dist(a, b), 2) for a, b in edge_segments]
    spoke_lengths = [round(dist(a, b), 2) for a, b in spoke_segments]

    return {
        "schema": "survivalchaos-6p-hex-v1",
        "map_grid": {
            "cells": [GRID_CELLS, GRID_CELLS],
            "vertices": [GRID_VERTS, GRID_VERTS],
            "tile_size": TILE_SIZE,
            "world_min": [-HALF_WORLD, -HALF_WORLD],
            "world_max": [HALF_WORLD, HALF_WORLD],
            "camera_bounds": [-7680.0, -7040.0, 7680.0, 7040.0],
        },
        "hexagon": {
            "orientation": "flat-top",
            "r_hex": R_HEX,
            "r_base": R_BASE,
            "r_arena": R_ARENA,
            "lane_half_width": LANE_HALF_WIDTH,
            "base_radius": BASE_RADIUS,
            "corners": hex_corners,
            "arena_center": [0, 0],
            "arena_rect": make_rect(0.0, 0.0, R_ARENA * 0.65, R_ARENA * 0.65),
        },
        "slot_model": {
            "name": "24-of-24-stride-6",
            "total_slots": 24,
            "human": [0, 1, 2, 3, 4, 5],
            "bot_left": [6, 7, 8, 9, 10, 11],
            "bot_center": [12, 13, 14, 15, 16, 17],
            "bot_right": [18, 19, 20, 21, 22, 23],
            "observer_slots_free": 0,
            "refactored_helpers": {
                "BsR_neutral_enemy": "PLAYER_NEUTRAL_EXTRA (26) [verify non-leash & hostile alliance]",
                "Edm_preload": "PLAYER_NEUTRAL_PASSIVE (27)",
                "c3A_preload": "PLAYER_NEUTRAL_PASSIVE (27)",
                "QeT_dummy_udum": "PLAYER_NEUTRAL_PASSIVE (27)",
                "FogModifier_16_19": "Player(0..5) or PLAYER_NEUTRAL_PASSIVE (27)",
                "FLO_check_Player23": "false",
            },
        },
        "symmetry_check": {
            "edge_lengths": edge_lengths,
            "spoke_lengths": spoke_lengths,
            "max_edge_delta": round(max(edge_lengths) - min(edge_lengths), 2),
            "max_spoke_delta": round(max(spoke_lengths) - min(spoke_lengths), 2),
        },
        "players": players,
        "segments": {
            "edges": edge_segments,
            "spokes": spoke_segments,
        },
    }


def classify_point(px, py, layout):
    """Returns zone string: 'outside', 'arena', 'base', 'lane', or 'sector'."""
    if not inside_regular_flat_top_hex(px, py, R_HEX):
        return "outside"
    if math.hypot(px, py) <= R_ARENA:
        return "arena"
    for p in layout["players"]:
        bx, by = p["base_center"]
        if math.hypot(px - bx, py - by) <= BASE_RADIUS:
            return "base"
    for a, b in layout["segments"]["edges"]:
        if point_to_segment_dist(px, py, a[0], a[1], b[0], b[1]) <= LANE_HALF_WIDTH:
            return "lane"
    for a, b in layout["segments"]["spokes"]:
        if point_to_segment_dist(px, py, a[0], a[1], b[0], b[1]) <= LANE_HALF_WIDTH:
            return "lane"
    return "sector"


def read_w3e_tileset_header(base_w3e_path):
    """Copies tileset IDs verbatim from pristine extracted war3map.w3e."""
    with open(base_w3e_path, "rb") as f:
        data = f.read()
    sig, _ver, main_ts, cust_ts = struct.unpack_from("<4sIcI", data, 0)
    if sig != b"W3E!":
        raise ValueError(f"Invalid war3map.w3e signature: {sig!r}")
    pos = 13
    n_ground = struct.unpack_from("<I", data, pos)[0]
    ground_ids = data[pos : pos + 4 + 4 * n_ground]
    pos += 4 + 4 * n_ground
    n_cliff = struct.unpack_from("<I", data, pos)[0]
    cliff_ids = data[pos : pos + 4 + 4 * n_cliff]
    return main_ts, cust_ts, ground_ids, cliff_ids


def write_w3e(out_path, base_w3e_path, layout, version=12):
    """Writes a valid war3map.w3e (v12 = 8 B/vertex for Reforged, v11 = 7 B/vertex for Legacy)."""
    main_ts, cust_ts, ground_ids, cliff_ids = read_w3e_tileset_header(base_w3e_path)
    chunks = [
        struct.pack("<4sIcI", b"W3E!", version, main_ts, cust_ts),
        ground_ids,
        cliff_ids,
        struct.pack("<IIff", GRID_VERTS, GRID_VERTS, -HALF_WORLD, -HALF_WORLD),
    ]
    # Verified empirically against SurvivalChaosReborn_v1.59c war3map.w3e v12:
    # ground indices: 0=Ldrt, 1=Ldro, 2=Ldrg, 3=Lrok, 4=Lgrs, 5=Lgrd
    for vy in range(GRID_VERTS):
        wy = -HALF_WORLD + vy * TILE_SIZE
        for vx in range(GRID_VERTS):
            wx = -HALF_WORLD + vx * TILE_SIZE
            zone = classify_point(wx, wy, layout)
            if zone == "outside":
                gh, wf, tex, ext, var, cl = 0x2000, 0x6200, 0x04, 0x00, 0x00, 0x15
            elif zone == "arena":
                gh, wf, tex, ext, var, cl = 0x2000, 0x2200, 0x03, 0x00, 0x00, 0xF3
            elif zone == "base":
                gh, wf, tex, ext, var, cl = 0x2000, 0x2200, 0x02, 0x00, 0x00, 0xF3
            elif zone == "lane":
                gh, wf, tex, ext, var, cl = 0x2000, 0x2200, 0x00, 0x00, 0x00, 0xF3
            else:  # sector divider
                gh, wf, tex, ext, var, cl = 0x2000, 0x2200, 0x05, 0x00, 0x00, 0x14
            if version >= 12:
                chunks.append(struct.pack("<HHBBBB", gh, wf, tex, ext, var, cl))
            else:
                chunks.append(struct.pack("<HHBBB", gh, wf, tex, var, cl))

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "wb") as f:
        f.write(b"".join(chunks))


def write_wpm_and_shd(out_dir, layout):
    """Writes matching 640x640 war3map.wpm and war3map.shd."""
    pw = GRID_CELLS * 4  # 640
    ph = GRID_CELLS * 4  # 640
    wpm = bytearray(pw * ph)
    shd = bytearray(pw * ph)
    for py in range(ph):
        wy = -HALF_WORLD + (py + 0.5) * PATH_CELL_SIZE
        row_off = py * pw
        for px in range(pw):
            wx = -HALF_WORLD + (px + 0.5) * PATH_CELL_SIZE
            zone = classify_point(wx, wy, layout)
            if zone == "outside":
                wpm[row_off + px] = 0x0E  # unwalkable | unflyable | unbuildable
                shd[row_off + px] = 0xFF
            elif zone == "sector":
                wpm[row_off + px] = 0x0A  # unwalkable | unbuildable (air can cross)
                shd[row_off + px] = 0x80
            elif zone == "lane":
                wpm[row_off + px] = 0x08  # walkable | flyable | unbuildable
                shd[row_off + px] = 0x00
            else:  # base or arena
                wpm[row_off + px] = 0x00  # walkable | flyable | buildable
                shd[row_off + px] = 0x00

    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "war3map.wpm"), "wb") as f:
        f.write(struct.pack("<4sIII", b"MP3W", 0, pw, ph))
        f.write(wpm)
    with open(os.path.join(out_dir, "war3map.shd"), "wb") as f:
        f.write(shd)


def write_svg(out_path, layout):
    scale = 360.0 / HALF_WORLD  # 0.03515625
    cx0, cy0 = 400.0, 420.0

    def pt(x, y):
        return (round(cx0 + x * scale, 1), round(cy0 - y * scale, 1))

    hex_pts = " ".join(f"{pt(x, y)[0]},{pt(x, y)[1]}" for x, y in layout["hexagon"]["corners"])
    lines = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 980 840" width="980" height="840">',
        '  <rect width="980" height="840" fill="#0f172a"/>',
        '  <rect x="40" y="60" width="720" height="720" fill="#1e293b" stroke="#475569" stroke-width="2"/>',
        f'  <polygon points="{hex_pts}" fill="#14532d" stroke="#cbd5e1" stroke-width="3"/>',
    ]
    for a, b in layout["segments"]["edges"]:
        ax, ay = pt(*a)
        bx, by = pt(*b)
        lines.append(f'  <line x1="{ax}" y1="{ay}" x2="{bx}" y2="{by}" stroke="#d6b888" stroke-width="{LANE_HALF_WIDTH*2*scale:.1f}" stroke-linecap="round" opacity="0.85"/>')
    for a, b in layout["segments"]["spokes"]:
        ax, ay = pt(*a)
        bx, by = pt(*b)
        lines.append(f'  <line x1="{ax}" y1="{ay}" x2="{bx}" y2="{by}" stroke="#d6b888" stroke-width="{LANE_HALF_WIDTH*2*scale:.1f}" stroke-linecap="round" opacity="0.85"/>')
    lines.append(f'  <circle cx="{cx0}" cy="{cy0}" r="{R_ARENA*scale:.1f}" fill="#475569" stroke="#f8fafc" stroke-width="2"/>')
    lines.append(f'  <text x="{cx0}" y="{cy0+4}" text-anchor="middle" fill="#f8fafc" font-family="sans-serif" font-size="13" font-weight="bold">ARENA</text>')

    for p in layout["players"]:
        px, py = pt(*p["base_center"])
        s = p["slots"]
        lines.append(f'  <circle cx="{px}" cy="{py}" r="{BASE_RADIUS*scale:.1f}" fill="{p["color_hex"]}" stroke="#ffffff" stroke-width="2.5" opacity="0.95"/>')
        lines.append(f'  <text x="{px}" y="{py-3}" text-anchor="middle" fill="#ffffff" font-family="sans-serif" font-size="13" font-weight="bold">P{p["player_id"]}</text>')
        lines.append(f'  <text x="{px}" y="{py+12}" text-anchor="middle" fill="#f8fafc" font-family="sans-serif" font-size="9">[{s["bot_left"]},{s["bot_center"]},{s["bot_right"]}]</text>')

    lines.append('  <text x="400" y="34" text-anchor="middle" fill="#f8fafc" font-family="sans-serif" font-size="18" font-weight="bold">Survival Chaos Reborn — 6P Flat-Top Hexagon (160x160)</text>')
    lines.append('  <text x="782" y="90" fill="#f8fafc" font-family="sans-serif" font-size="14" font-weight="bold">Spezifikation</text>')
    for idx, txt in enumerate([
        "Grid: 160x160 ([-10240, +10240])",
        "R_hex: 7168  |  R_base: 5888",
        "R_arena: 1152 | Lane: 1024 wide",
        "Slots: 24/24 (stride 6)",
        "Human: 0..5",
        "Left-Bot: 6..11",
        "Center-Bot: 12..17",
        "Right-Bot: 18..23",
        "BsR -> NEUTRAL_EXTRA (26)",
        "Edm/c3A/QeT -> PASSIVE (27)",
    ]):
        lines.append(f'  <text x="782" y="{120 + idx*24}" fill="#cbd5e1" font-family="monospace" font-size="11">{txt}</text>')
    lines.append('</svg>')

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def main():
    parser = argparse.ArgumentParser(description="Generate 6P Flat-Top Hexagon layout & WC3 terrain files.")
    parser.add_argument("--base-w3e", default=DEFAULT_BASE_W3E, help="Path to extracted baseline war3map.w3e")
    parser.add_argument("--out-dir", default=DEFAULT_OUT_DIR, help="Output folder for generated binary terrain")
    parser.add_argument("--docs-dir", default=DEFAULT_DOCS_DIR, help="Output folder for JSON + SVG")
    parser.add_argument("--w3e-version", type=int, choices=[11, 12], default=12, help="war3map.w3e version (12=Reforged, 11=Legacy)")
    parser.add_argument("--no-terrain", action="store_true", help="Only emit JSON and SVG (skip w3e/wpm/shd)")
    args = parser.parse_args()

    layout = build_layout()
    os.makedirs(args.docs_dir, exist_ok=True)
    json_path = os.path.join(args.docs_dir, "hex_6p_layout.json")
    svg_path = os.path.join(args.docs_dir, "hex_6p_preview.svg")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(layout, f, indent=2)
    write_svg(svg_path, layout)
    print(f"[OK] Wrote {json_path}")
    print(f"[OK] Wrote {svg_path}")
    print(f"[INFO] Symmetry: edge={layout['symmetry_check']['edge_lengths']} (delta={layout['symmetry_check']['max_edge_delta']}), spoke={layout['symmetry_check']['spoke_lengths']} (delta={layout['symmetry_check']['max_spoke_delta']})")

    if not args.no_terrain:
        w3e_path = os.path.join(args.out_dir, "war3map.w3e")
        write_w3e(w3e_path, args.base_w3e, layout, version=args.w3e_version)
        write_wpm_and_shd(args.out_dir, layout)
        print(f"[OK] Wrote {w3e_path} (v{args.w3e_version})")
        print(f"[OK] Wrote war3map.wpm and war3map.shd in {args.out_dir}")


if __name__ == "__main__":
    main()
