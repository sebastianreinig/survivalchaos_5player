#!/usr/bin/env python3
"""Generate a 256x256 uncompressed TGA minimap/preview matching docs/hex_6p_layout.json.

Pure Python 3 stdlib (zero Pillow/PIL dependency). Outputs:
  - map/work/hex6p_reforged/war3mapPreview.tga
  - map/work/hex6p_legacy/war3mapPreview.tga
  - docs/hex_6p_minimap.tga
"""

import json
import math
import os
import struct
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from generate_hex_layout import (  # noqa: E402
    BASE_RADIUS,
    HALF_WORLD,
    LANE_HALF_WIDTH,
    R_ARENA,
    R_HEX,
    inside_regular_flat_top_hex,
    point_to_segment_dist,
)

SIZE = 256


def hex_to_bgr(hex_str):
    h = hex_str.lstrip("#")
    return (int(h[4:6], 16), int(h[2:4], 16), int(h[0:2], 16))


def render_tga(layout):
    # Uncompressed 24-bit bottom-left-origin TGA (standard WC3 preview/minimap)
    header = struct.pack("<BBBHHBHHHHBB", 0, 0, 2, 0, 0, 0, 0, 0, SIZE, SIZE, 24, 0)
    pixels = bytearray(SIZE * SIZE * 3)

    edges = layout["segments"]["edges"]
    spokes = layout["segments"]["spokes"]
    bases = [(p["base_center"][0], p["base_center"][1], hex_to_bgr(p["color_hex"])) for p in layout["players"]]

    for py in range(SIZE):
        # Bottom-left origin in TGA matches WC3 world +Y up
        wy = -HALF_WORLD + (py + 0.5) / SIZE * (2.0 * HALF_WORLD)
        row_off = py * SIZE * 3
        for px in range(SIZE):
            wx = -HALF_WORLD + (px + 0.5) / SIZE * (2.0 * HALF_WORLD)
            bgr = (18, 18, 22)  # dark border outside hexagon
            if inside_regular_flat_top_hex(wx, wy, R_HEX):
                bgr = (34, 62, 34)  # dark forest sector divider
                if math.hypot(wx, wy) <= R_ARENA:
                    bgr = (115, 110, 105)  # center arena stone
                else:
                    on_lane = False
                    for a, b in edges:
                        if point_to_segment_dist(wx, wy, a[0], a[1], b[0], b[1]) <= LANE_HALF_WIDTH:
                            on_lane = True
                            break
                    if not on_lane:
                        for a, b in spokes:
                            if point_to_segment_dist(wx, wy, a[0], a[1], b[0], b[1]) <= LANE_HALF_WIDTH:
                                on_lane = True
                                break
                    if on_lane:
                        bgr = (132, 180, 210)  # sandy lane road
                    for bx, by, cbgr in bases:
                        d = math.hypot(wx - bx, wy - by)
                        if d <= BASE_RADIUS:
                            bgr = cbgr if d <= BASE_RADIUS * 0.78 else (235, 235, 235)
                            break
            o = row_off + px * 3
            pixels[o] = bgr[0]
            pixels[o + 1] = bgr[1]
            pixels[o + 2] = bgr[2]

    return header + bytes(pixels)


def render_blp1_paletted(layout):
    """Encodes a 256x256 BLP1 uncompressed paletted in-game minimap (pure stdlib).

    BLP1 uses top-down row order (row 0 = top / +Y). Supports WC3 1.29/1.30 & Reforged.
    """
    edges = layout["segments"]["edges"]
    spokes = layout["segments"]["spokes"]
    bases = [(p["base_center"][0], p["base_center"][1], hex_to_bgr(p["color_hex"])) for p in layout["players"]]

    palette = []
    color_to_idx = {}

    def get_idx(bgr):
        if bgr not in color_to_idx:
            if len(palette) >= 256:
                return 0
            color_to_idx[bgr] = len(palette)
            palette.append(bgr)
        return color_to_idx[bgr]

    indices = bytearray(SIZE * SIZE)
    for py in range(SIZE):
        # BLP1 top-down: row 0 = +HALF_WORLD
        wy = HALF_WORLD - (py + 0.5) / SIZE * (2.0 * HALF_WORLD)
        row_off = py * SIZE
        for px in range(SIZE):
            wx = -HALF_WORLD + (px + 0.5) / SIZE * (2.0 * HALF_WORLD)
            bgr = (18, 18, 22)
            if inside_regular_flat_top_hex(wx, wy, R_HEX):
                bgr = (34, 62, 34)
                if math.hypot(wx, wy) <= R_ARENA:
                    bgr = (115, 110, 105)
                else:
                    on_lane = False
                    for a, b in edges:
                        if point_to_segment_dist(wx, wy, a[0], a[1], b[0], b[1]) <= LANE_HALF_WIDTH:
                            on_lane = True
                            break
                    if not on_lane:
                        for a, b in spokes:
                            if point_to_segment_dist(wx, wy, a[0], a[1], b[0], b[1]) <= LANE_HALF_WIDTH:
                                on_lane = True
                                break
                    if on_lane:
                        bgr = (132, 180, 210)
                    for bx, by, cbgr in bases:
                        d = math.hypot(wx - bx, wy - by)
                        if d <= BASE_RADIUS:
                            bgr = cbgr if d <= BASE_RADIUS * 0.78 else (235, 235, 235)
                            break
            indices[row_off + px] = get_idx(bgr)

    while len(palette) < 256:
        palette.append((0, 0, 0))

    # BLP1 header (156 bytes): magic, content=1(paletted), flags=0(no alpha), w, h, pictureType=5(paletted, no alpha), hasMipmaps=0, mipOffsets[16], mipSizes[16]
    header_size = 156
    palette_size = 256 * 4
    data_offset = header_size + palette_size
    mip_offsets = [data_offset] + [0] * 15
    mip_sizes = [len(indices)] + [0] * 15
    header = struct.pack(
        "<4sIIIIII16I16I",
        b"BLP1",
        1,          # content: 1 = uncompressed paletted
        0,          # alpha bit depth: 0
        SIZE,
        SIZE,
        5,          # pictureType: 5 = paletted, no alpha
        0,          # hasMipmaps: 0
        *mip_offsets,
        *mip_sizes,
    )
    pal_bytes = b"".join(struct.pack("<BBBB", b, g, r, 0xFF) for (b, g, r) in palette)
    return header + pal_bytes + bytes(indices)


def main():
    layout_path = os.path.join(REPO_ROOT, "docs", "hex_6p_layout.json")
    with open(layout_path, "r", encoding="utf-8") as f:
        layout = json.load(f)
    tga = render_tga(layout)
    blp = render_blp1_paletted(layout)

    tga_targets = [
        os.path.join(REPO_ROOT, "docs", "hex_6p_minimap.tga"),
        os.path.join(REPO_ROOT, "map", "work", "hex6p_reforged", "war3mapPreview.tga"),
        os.path.join(REPO_ROOT, "map", "work", "hex6p_legacy", "war3mapPreview.tga"),
    ]
    for path in tga_targets:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(tga)
        print(f"[OK] Wrote {path} ({len(tga)} B, {SIZE}x{SIZE} TGA)")

    blp_targets = [
        os.path.join(REPO_ROOT, "map", "work", "hex6p_reforged", "war3mapMap.blp"),
        os.path.join(REPO_ROOT, "map", "work", "hex6p_legacy", "war3mapMap.blp"),
    ]
    for path in blp_targets:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(blp)
        print(f"[OK] Wrote {path} ({len(blp)} B, {SIZE}x{SIZE} BLP1 paletted)")


if __name__ == "__main__":
    main()
