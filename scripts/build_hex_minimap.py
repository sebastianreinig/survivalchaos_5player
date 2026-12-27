#!/usr/bin/env python3
"""256x256 minimap (war3mapMap.blp, BLP1 paletted) and lobby preview (war3mapPreview.tga)
for the 6-player hexagon map, drawn from scripts/hex6p_geometry.py. Pure standard library.
"""

import math
import os
import struct
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import hex6p_geometry as geo  # noqa: E402

SIZE = 256
TARGET_DIRS = [os.path.join(REPO_ROOT, "map", "work", "hex6p_reforged"),
               os.path.join(REPO_ROOT, "map", "work", "hex6p_legacy")]
DOC_TGA = os.path.join(REPO_ROOT, "docs", "hex_6p_minimap.tga")


def seg_dist(px, py, a, b):
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / L2))
    return math.hypot(px - ax - t * dx, py - ay - t * dy)


def hex_rgb(h):
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def render_rgb(layout):
    pos = layout["positions"]
    sec = layout["sectors"]
    segs = []
    for p in pos:
        g = p["g"]
        segs.append((p["base"], sec[g]["corner"]))
        segs.append((p["base"], sec[(g - 1) % 6]["corner"]))
        segs.append((p["base"], (0.0, 0.0)))
    quads = [[tuple(v) for v in s["fence_quad"]] for s in sec]

    def in_quad(x, y, q):
        sgn = None
        for i in range(4):
            ax, ay = q[i]
            bx, by = q[(i + 1) % 4]
            c = (bx - ax) * (y - ay) - (by - ay) * (x - ax) > 0
            if sgn is None:
                sgn = c
            elif c != sgn:
                return False
        return True

    x0, y0, x1, y1 = layout["map"]["playable_rect"]    # the minimap shows the playable area
    pk = geo.pockets(layout)
    rows = []
    for py in range(SIZE):
        wy = y1 - (py + 0.5) / SIZE * (y1 - y0)   # row 0 = top
        row = []
        for px in range(SIZE):
            wx = x0 + (px + 0.5) / SIZE * (x1 - x0)
            c = (8, 8, 10)
            if geo.inside_hex(wx, wy, geo.R_PLAYABLE):
                c = (52, 110, 44) if geo.walkable(wx, wy, pk) else (24, 60, 24)
                if min(seg_dist(wx, wy, a, b) for a, b in segs) < 330:
                    c = (176, 150, 100)
                if math.hypot(wx, wy) < 640:
                    c = (150, 140, 130)
                for s in sec:
                    if math.hypot(wx - s["shrine"][0], wy - s["shrine"][1]) < 260:
                        c = (230, 220, 120)
                for p in pos:
                    d = math.hypot(wx - p["base"][0], wy - p["base"][1])
                    if d < 760:
                        c = hex_rgb(geo.POS_COLORS[p["g"]]) if d < 600 else (240, 240, 240)
            row.append(c)
        rows.append(row)
    return rows


def tga_bytes(rows):
    header = struct.pack("<BBBHHBHHHHBB", 0, 0, 2, 0, 0, 0, 0, 0, SIZE, SIZE, 24, 0)
    out = bytearray()
    for row in reversed(rows):          # TGA bottom-left origin
        for r, g, b in row:
            out += bytes((b, g, r))
    return header + bytes(out)


def blp_bytes(rows):
    palette, index = [], {}
    data = bytearray()
    for row in rows:                    # BLP1 top-down
        for c in row:
            if c not in index:
                index[c] = len(palette)
                palette.append(c)
            data.append(index[c])
    if len(palette) > 256:
        raise ValueError("too many minimap colours")
    palette += [(0, 0, 0)] * (256 - len(palette))
    header = struct.pack("<4sIIIIII16I16I", b"BLP1", 1, 0, SIZE, SIZE, 5, 0,
                         156 + 1024, *([0] * 15), len(data), *([0] * 15))
    pal = b"".join(struct.pack("<BBBB", b, g, r, 0xFF) for (r, g, b) in palette)
    return header + pal + bytes(data)


def main():
    layout = geo.build_layout()
    rows = render_rgb(layout)
    tga, blp = tga_bytes(rows), blp_bytes(rows)
    for d in TARGET_DIRS:
        os.makedirs(d, exist_ok=True)
        open(os.path.join(d, "war3mapPreview.tga"), "wb").write(tga)
        open(os.path.join(d, "war3mapMap.blp"), "wb").write(blp)
    open(DOC_TGA, "wb").write(tga)
    print(f"[OK] minimap/preview written ({len(tga)} B TGA, {len(blp)} B BLP1) to {len(TARGET_DIRS)} targets + docs")


if __name__ == "__main__":
    main()
