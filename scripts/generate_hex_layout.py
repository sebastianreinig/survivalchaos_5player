#!/usr/bin/env python3
"""Generates the 6-player hexagon terrain from the original 4-player map.

Outputs (per target directory):
  war3map.w3e   v12 (Reforged, 8 B/vertex) or v11 (Legacy 1.29/1.30, 7 B/vertex), 161x161
  war3map.wpm   640x640 pathing (walkable inside the playable hexagon, boundary outside)
  war3map.shd   640x640 (no baked shadows)
  war3map.doo   trees + decorative plants (Reforged layout with skin id / classic 50-byte layout)
Plus docs/hex_6p_layout.json (geometry) and docs/hex_6p_preview.png (overview).

Terrain: flat (one cliff level, no water). Ground textures and their variations are sampled
from the 4P original: every 6P base sector samples the CCW half of the 4P top base sector
(mirrored for the CW half), so all 6 sectors are identical and seamless at the corners.
Trees: rows behind the lane ring (like the 4P map border) and a ring around every sector
interior directly inside the flyer fences (like the 4P quadrant rings), with gaps at the
neutral bonus buildings and shrines. Plants are copied from the 4P template sector.
Uses only the Python standard library (PIL optional for the preview).
"""

import argparse
import math
import os
import random
import struct
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import hex6p_geometry as geo  # noqa: E402

DEFAULT_BASE_W3E = os.path.join(REPO_ROOT, "map", "extract", "war3map.w3e")
DEFAULT_BASE_DOO = os.path.join(REPO_ROOT, "map", "extract", "war3map.doo")
DEFAULT_OUT_DIR = os.path.join(REPO_ROOT, "map", "work", "hex6p")
PREVIEW_PNG = os.path.join(REPO_ROOT, "docs", "hex_6p_preview.png")

N = geo.GRID_CELLS + 1
ORIGIN = -geo.HALF_WORLD
TREE_IDS = ("LTlt",)
PLANT_IDS = ("ZPsh", "ZPfw")


# ------------------------------------------------------------------ 4P input
def read_w3e(path):
    d = open(path, "rb").read()
    sig, ver, main_ts, cust = struct.unpack_from("<4sIcI", d, 0)
    if sig != b"W3E!" or ver != 12:
        raise ValueError("expected the 4P Reforged war3map.w3e (v12)")
    pos = 13
    n = struct.unpack_from("<I", d, pos)[0]
    pos += 4 + 4 * n
    n = struct.unpack_from("<I", d, pos)[0]
    pos += 4 + 4 * n
    header = d[:pos]
    w, h, ox, oy = struct.unpack_from("<IIff", d, pos)
    pos += 16
    verts = []
    for i in range(w * h):
        gh, wf, tf, var, cl = struct.unpack_from("<HHHBB", d, pos + 8 * i)
        verts.append((gh, wf, tf, var, cl))
    return {"header": header, "w": w, "h": h, "ox": ox, "oy": oy, "v": verts, "main_ts": main_ts}


def read_doo(path):
    d = open(path, "rb").read()
    sig, ver, sub, n = struct.unpack_from("<4sIII", d, 0)
    pos = 16
    out = []
    for _ in range(n):
        rec = struct.unpack_from("<4sIfffffff4sBBiiI", d, pos)
        pos += 54
        out.append(rec)
    return out


# ------------------------------------------------------------------ helpers
def template_vertex(t, x4, y4):
    cx = int(round((x4 - t["ox"]) / 128.0))
    cy = int(round((y4 - t["oy"]) / 128.0))
    cx = max(0, min(t["w"] - 1, cx))
    cy = max(0, min(t["h"] - 1, cy))
    return t["v"][cy * t["w"] + cx]


def forward_points(a4, y4):
    """4P template point (west half of the top sector, local coords rel. to (64,64)) -> 12 6P points."""
    yy = y4 + geo.WARP_D
    aa = abs(a4) * yy / (y4 * math.sqrt(3.0)) if y4 > 1 else 0.0
    pts = []
    for g in range(6):
        B, u, t = geo.frame(g)
        for sgn in (-1.0, 1.0):
            pts.append((sgn * aa * t[0] + yy * u[0], sgn * aa * t[1] + yy * u[1], g, sgn))
    return pts


def shrink_quad(q, d):
    cx = sum(p[0] for p in q) / 4.0
    cy = sum(p[1] for p in q) / 4.0
    out = []
    for p in q:
        vx, vy = cx - p[0], cy - p[1]
        L = math.hypot(vx, vy)
        out.append((p[0] + vx / L * d, p[1] + vy / L * d))
    return out


def point_in_quad(px, py, q):
    sign = None
    for i in range(4):
        ax, ay = q[i]
        bx, by = q[(i + 1) % 4]
        c = (bx - ax) * (py - ay) - (by - ay) * (px - ax)
        s = c > 0
        if sign is None:
            sign = s
        elif s != sign:
            return False
    return True


# ------------------------------------------------------------------ terrain
def build_vertices(t, layout):
    rng = random.Random(6)
    out = []
    for vy in range(N):
        y = ORIGIN + vy * 128.0
        for vx in range(N):
            x = ORIGIN + vx * 128.0
            if not geo.inside_hex(x, y, geo.R_TERRAIN + 64.0):
                out.append(("boundary", 0x2000, 0, 3, 0))
                continue
            x4, y4, kind = geo.to_template(x, y)
            if kind == "center":
                # centre plaza: rigid copy of the 4P centre
                x4, y4 = geo.P4_CENTER[0] + x * 0.9, geo.P4_CENTER[1] + y * 0.9
            gh, wf, tf, var, cl = template_vertex(t, x4, y4)
            tex = tf & 0x3F
            gh = 0x2000 + max(-96, min(96, gh - 0x2000))
            out.append(("ground", gh, tex, var, rng.random()))
    return out


def write_w3e(path, t, verts, version):
    hdr = bytearray(t["header"])
    struct.pack_into("<I", hdr, 4, version)
    chunks = [bytes(hdr), struct.pack("<IIff", N, N, ORIGIN, ORIGIN)]
    water_lvl = 0x2000 - 0x100
    for kind, gh, tex, var, _ in verts:
        layer = 2
        cliff = 1
        if kind == "boundary":
            wf = water_lvl | 0x4000
            flags = 0x8
        else:
            wf = water_lvl
            flags = 0
        cl = (cliff << 4) | layer
        if version >= 12:
            chunks.append(struct.pack("<HHHBB", gh, wf, tex | (flags << 6), var, cl))
        else:
            chunks.append(struct.pack("<HHBBB", gh, wf, (tex & 0x0F) | (flags << 4), var, cl))
    with open(path, "wb") as f:
        f.write(b"".join(chunks))


def write_wpm_shd(out_dir, layout):
    """Pathing: walkable lane corridors, base areas, centre plaza and pockets; sector interiors and the
    rim are unwalkable/unbuildable (4P: cliffs + trees), flyable inside the playable hexagon."""
    pk = geo.pockets(layout)
    pw = ph = geo.GRID_CELLS * 4
    wpm = bytearray(pw * ph)
    for py in range(ph):
        y = ORIGIN + (py + 0.5) * 32.0
        for px in range(pw):
            x = ORIGIN + (px + 0.5) * 32.0
            if not geo.inside_hex(x, y, geo.R_PLAYABLE):
                v = 0xCE
            elif geo.walkable(x, y, pk):
                v = 0x40
            else:
                v = 0x4A          # land, not walkable, not buildable, flyable
            wpm[py * pw + px] = v
    with open(os.path.join(out_dir, "war3map.wpm"), "wb") as f:
        f.write(struct.pack("<4sIII", b"MP3W", 0, pw, ph))
        f.write(wpm)
    with open(os.path.join(out_dir, "war3map.shd"), "wb") as f:
        f.write(bytes(pw * ph))


# ------------------------------------------------------------------ doodads
def place_doodads(layout, doo4):
    """Trees mark every unwalkable area next to the lanes (rows like the 4P cliff/tree walls) and fill
    the sector interiors; all positions are generated for sector 0 and rotated (exact 6-fold symmetry)."""
    rng = random.Random(1966)
    pk = geo.pockets(layout)

    def blocked_ok(x, y, margin=70.0):
        # tree footprint (128) must stay out of every walkable cell
        for dx in (-margin, 0.0, margin):
            for dy in (-margin, 0.0, margin):
                if geo.walkable(x + dx, y + dy, pk):
                    return False
        return geo.inside_hex(x, y, geo.R_PLAYABLE - 64.0)

    base = []   # sector-0 tree positions (between base 0 and base 1, plus base 0 rim and the CCW half rim)
    B0, u0, t0 = geo.frame(0)
    B1, u1, t1 = geo.frame(1)
    # 1) wall rows along the 4 lane lines of sector 0 + interior fill
    step = geo.INTERIOR_TREE_STEP
    span = 9000.0
    k = int(span // 110)
    cand = []
    for d in geo.WALL_INSET:
        for frm, dirv, sign in ((B0, (-t0[0], -t0[1]), -1), (B1, t1, -1)):
            # edge lanes: points at distance d inside (along -u)
            u = u0 if frm is B0 else u1
            for i in range(0, int(geo.EDGE_HALF // 100) + 3):
                a = i * 100.0
                cand.append((frm[0] + a * dirv[0] - d * u[0], frm[1] + a * dirv[1] - d * u[1]))
        for i in range(0, int(geo.R_BASE // 100) + 1):
            r = i * 100.0
            cand.append((r * u0[0] - d * t0[0], r * u0[1] - d * t0[1]))     # spoke 0, CCW side
            cand.append((r * u1[0] + d * t1[0], r * u1[1] + d * t1[1]))     # spoke 1, CW side
    # pocket rims
    for x0, y0, rad in pk:
        n = int(2 * math.pi * (rad + 70) / 105)
        for j in range(n):
            ang = 2 * math.pi * j / n
            cand.append((x0 + (rad + 70) * math.cos(ang), y0 + (rad + 70) * math.sin(ang)))
    # bonus-picker building (EYT) of base 0: two dense tree rings so it stands inside the forest (4P)
    mx, my = layout["positions"][0]["buildings"]["marker_center"][:2]
    for ring, rad in enumerate((geo.MARKER_POCKET + 80.0, geo.MARKER_POCKET + 180.0)):
        n = int(2 * math.pi * rad / 110.0)
        for j in range(n):
            ang = 2 * math.pi * (j + 0.5 * ring) / n
            cand.append((mx + rad * math.cos(ang), my + rad * math.sin(ang)))
    # interior fill (hex grid)
    k = int(span // step)
    for iy in range(-k, k + 1):
        for ix in range(-k, k + 1):
            x = ix * step + (iy % 2) * step / 2
            y = iy * step * 0.866
            if geo.sector_interior(x, y, geo.WALL_INSET[1] + 200) >= 0:
                cand.append((x + rng.uniform(-70, 70), y + rng.uniform(-70, 70)))
    for x, y in cand:
        if geo.sector_interior(x, y, geo.CORRIDOR_IN) == 0 and blocked_ok(x, y):
            base.append((x, y))
    # 2) rim rows behind base 0 (CW half) and its CCW half-edge; rotation covers the whole ring
    for o in geo.BORDER_ROWS:
        for i in range(0, int((geo.R_BASE + o) * math.tan(math.radians(30)) // 105) + 2):
            a = i * 105.0 + (52.0 if o == geo.BORDER_ROWS[1] else 0.0)
            x, y = B0[0] - a * t0[0] + o * u0[0], B0[1] - a * t0[1] + o * u0[1]
            if blocked_ok(x, y, 60.0) and math.atan2(y, x) <= math.radians(120.0) + 1e-9:
                base.append((x, y))
            x, y = B1[0] + a * t1[0] + o * u1[0], B1[1] + a * t1[1] + o * u1[1]
            if blocked_ok(x, y, 60.0) and math.atan2(y, x) > math.radians(120.0) + 1e-9:
                base.append((x, y))
    # de-duplicate (min spacing 90)
    keep = []
    grid = {}
    for x, y in base:
        key = (int(x // 90), int(y // 90))
        if any(math.hypot(x - qx, y - qy) < 90 for kx in (-1, 0, 1) for ky in (-1, 0, 1)
               for qx, qy in grid.get((key[0] + kx, key[1] + ky), [])):
            continue
        grid.setdefault(key, []).append((x, y))
        keep.append((x, y))
    trees = []
    for g in range(6):
        ang = math.radians(60.0 * g)
        c, sn = math.cos(ang), math.sin(ang)
        for x, y in keep:
            trees.append((x * c - y * sn, x * sn + y * c))
    # 3) decorative plants copied from the 4P template sector (no pathing)
    plants = []
    for rec in doo4:
        did = rec[0].decode("latin1")
        if did not in PLANT_IDS:
            continue
        x4, y4 = rec[2] - geo.P4_CENTER[0], rec[3] - geo.P4_CENTER[1]
        if not (y4 > 300 and -y4 <= x4 <= 0):
            continue
        for (x, y, g, sgn) in forward_points(x4, y4):
            if geo.inside_hex(x, y, geo.R_PLAYABLE - 64.0):
                plants.append((did, rec[1], x, y, rec[5], rec[6]))
    return trees, plants


def write_doo(path, trees, plants, doo4, classic):
    tpl_tree = next(r for r in doo4 if r[0] == b"LTlt" and r[10] == 2)
    rng = random.Random(77)
    recs = []
    eid = 0
    for x, y in trees:
        var = rng.randint(0, 9)
        sc = rng.uniform(0.85, 1.15)
        recs.append((b"LTlt", var, x, y, 0.0, 4.712389, sc, sc, sc, b"LTlt", 2, 100, eid))
        eid += 1
    for did, var, x, y, ang, scale in plants:
        b = did.encode("latin1")
        recs.append((b, var, x, y, 0.0, ang, scale, scale, scale, b, 2, 255, eid))
        eid += 1
    out = [struct.pack("<4sIII", b"W3do", 8, 11, len(recs))]
    for did, var, x, y, z, ang, sx, sy, sz, skin, fl, life, e in recs:
        if classic:
            out.append(struct.pack("<4sIfffffffBBiiI", did, var, x, y, z, ang, sx, sy, sz, fl, life, -1, 0, e))
        else:
            out.append(struct.pack("<4sIfffffff4sBBiiI", did, var, x, y, z, ang, sx, sy, sz, skin, fl, life, -1, 0, e))
    out.append(struct.pack("<II", 0, 0))
    with open(path, "wb") as f:
        f.write(b"".join(out))
    return len(recs)


# ------------------------------------------------------------------ preview
TEXC = [(150, 110, 70), (120, 100, 80), (110, 130, 70), (130, 130, 130), (60, 140, 50), (90, 120, 50)]


def write_preview(path, verts, trees, plants, layout):
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        return False
    s = 5
    img = Image.new("RGB", (N * s, N * s))
    d = ImageDraw.Draw(img)
    pk = geo.pockets(layout)
    for vy in range(N):
        for vx in range(N):
            kind, gh, tex, var, _ = verts[vy * N + vx]
            c = (0, 0, 0) if kind == "boundary" else TEXC[tex % 6]
            x, y = ORIGIN + vx * 128.0, ORIGIN + vy * 128.0
            if kind != "boundary" and not geo.walkable(x, y, pk):
                c = tuple(int(ch * 0.55) for ch in c)
            d.rectangle([vx * s, (N - 1 - vy) * s, vx * s + s - 1, (N - 1 - vy) * s + s - 1], fill=c)

    def w2p(x, y):
        return ((x - ORIGIN) / 128.0 * s, (N - 1 - (y - ORIGIN) / 128.0) * s)
    for x, y in trees:
        X, Y = w2p(x, y)
        d.ellipse([X - 1.5, Y - 1.5, X + 1.5, Y + 1.5], fill=(0, 30, 0))
    for _, _, x, y, _, _ in plants:
        X, Y = w2p(x, y)
        d.point((X, Y), fill=(255, 255, 255))
    for p in layout["positions"]:
        for key in ("ccw_wps", "cw_wps", "spoke_wps"):
            for c in p[key]:
                X, Y = w2p(*c)
                d.rectangle([X - 4, Y - 4, X + 4, Y + 4], outline=(255, 255, 0))
        X, Y = w2p(*p["base"])
        d.ellipse([X - 12, Y - 12, X + 12, Y + 12], fill=(220, 40, 40))
        d.text((X + 14, Y - 6), f"P{p['g']}", fill=(255, 255, 255))
        for side in ("ccw", "cw"):
            X, Y = w2p(*p["gates"][side]["building"])
            d.rectangle([X - 5, Y - 5, X + 5, Y + 5], fill=(0, 200, 255))
    for sct in layout["sectors"]:
        X, Y = w2p(*sct["shrine"])
        d.ellipse([X - 8, Y - 8, X + 8, Y + 8], fill=(255, 0, 255))
        X, Y = w2p(*sct["corner"])
        d.rectangle([X - 6, Y - 6, X + 6, Y + 6], outline=(255, 160, 0))
        q = [w2p(*v) for v in sct["fence_quad"]]
        d.polygon(q, outline=(255, 255, 255))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    img.save(path)
    return True


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base-w3e", default=DEFAULT_BASE_W3E)
    ap.add_argument("--base-doo", default=DEFAULT_BASE_DOO)
    ap.add_argument("--out-dir", default=DEFAULT_OUT_DIR)
    ap.add_argument("--w3e-version", type=int, choices=[11, 12], default=12)
    ap.add_argument("--preview", action="store_true")
    args = ap.parse_args()
    layout = geo.write_layout()
    t = read_w3e(args.base_w3e)
    doo4 = read_doo(args.base_doo)
    verts = build_vertices(t, layout)
    os.makedirs(args.out_dir, exist_ok=True)
    write_w3e(os.path.join(args.out_dir, "war3map.w3e"), t, verts, args.w3e_version)
    write_wpm_shd(args.out_dir, layout)
    trees, plants = place_doodads(layout, doo4)
    n = write_doo(os.path.join(args.out_dir, "war3map.doo"), trees, plants, doo4, classic=args.w3e_version < 12)
    print(f"[OK] {args.out_dir}: w3e v{args.w3e_version} {N}x{N}, wpm/shd 640x640, doo {n} doodads "
          f"({len(trees)} trees, {len(plants)} plants)")
    if args.preview and write_preview(PREVIEW_PNG, verts, trees, plants, layout):
        print(f"[OK] preview {PREVIEW_PNG}")


if __name__ == "__main__":
    main()
