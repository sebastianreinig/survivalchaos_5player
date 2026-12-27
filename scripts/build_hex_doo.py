#!/usr/bin/env python3
"""Generates a clean empty war3map.doo for the 6-player 160x160 Hexagon map.

Removes all 3,732 trees from the original 96x96 square layout so none block
the new Hexagon lanes, bases, or center arena.

Format (WC3 war3map.doo v8 subver 11):
  4B magic   : b"W3do"
  4B uint32  : format version (8)
  4B uint32  : subversion (11)
  4B uint32  : tree/doodad count (0)
  4B uint32  : special doodad format version (0)
  4B uint32  : special doodad count (0)
"""

import os
import struct

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))

OUT_TARGETS = [
    os.path.join(REPO_ROOT, "map", "work", "hex6p_reforged", "war3map.doo"),
    os.path.join(REPO_ROOT, "map", "work", "hex6p_legacy", "war3map.doo"),
]


def build_empty_doo():
    # Matches original war3map.doo header (W3do, ver=8, subver=11) with 0 trees & 0 special doodads
    return struct.pack("<4sIIIII", b"W3do", 8, 11, 0, 0, 0)


def main():
    data = build_empty_doo()
    for out_path in OUT_TARGETS:
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        with open(out_path, "wb") as f:
            f.write(data)
        print(f"Wrote clean empty war3map.doo ({len(data)} B) -> {out_path}")


if __name__ == "__main__":
    main()
