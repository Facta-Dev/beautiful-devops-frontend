#!/usr/bin/env python3
"""Generate assets/icon.png - the plugin icon for Beautiful DevOps Frontend.

An original mark: a browser frame over a CDN edge, with a hashed-asset chip
on the frame's edge. The hash chip is the pack's whole idea in one shape:
immutable, content-addressed assets served from the edge.

Stdlib only (zlib + struct). Run from the repo root:

    python3 assets/icon.py
"""

from __future__ import annotations

import math
import struct
import zlib
from pathlib import Path
from typing import List, Tuple

SIZE = 512
BG = (13, 27, 42)        # deep blue-black field
INK = (214, 228, 240)    # glyph strokes
ACCENT = (86, 156, 214)  # accent fill
CHIP = (117, 200, 160)   # the hashed-asset chip


def image() -> List[List[Tuple[int, int, int]]]:
    px = [[BG for _ in range(SIZE)] for _ in range(SIZE)]

    def stroke(x: int, y: int, color=INK, width: int = 12) -> None:
        half = width // 2
        for dx in range(-half, half + 1):
            for dy in range(-half, half + 1):
                a, b = x + dx, y + dy
                if 0 <= a < SIZE and 0 <= b < SIZE:
                    px[b][a] = color

    def line(x0: int, y0: int, x1: int, y1: int, color=INK, width: int = 12) -> None:
        steps = max(abs(x1 - x0), abs(y1 - y0), 1)
        for i in range(steps + 1):
            x = round(x0 + (x1 - x0) * i / steps)
            y = round(y0 + (y1 - y0) * i / steps)
            stroke(x, y, color, width)

    def fill_rect(x0: int, y0: int, x1: int, y1: int, color) -> None:
        for y in range(max(0, y0), min(SIZE, y1 + 1)):
            for x in range(max(0, x0), min(SIZE, x1 + 1)):
                px[y][x] = color

    def fill_circle(cx: int, cy: int, radius: int, color) -> None:
        for y in range(max(0, cy - radius), min(SIZE, cy + radius + 1)):
            span = int(math.sqrt(max(0, radius * radius - (y - cy) ** 2)))
            for x in range(max(0, cx - span), min(SIZE, cx + span + 1)):
                px[y][x] = color

    def rounded_rect(x0: int, y0: int, x1: int, y1: int, radius: int, color, width: int = 14) -> None:
        # Straight edges between the corner radii.
        for x in range(x0 + radius, x1 - radius + 1):
            for y in (y0, y1):
                stroke(x, y, color, width)
        for y in range(y0 + radius, y1 - radius + 1):
            for x in (x0, x1):
                stroke(x, y, color, width)
        # Quarter-circle corners.
        corners = (
            (x0 + radius, y0 + radius, 180, 270),
            (x1 - radius, y0 + radius, 270, 360),
            (x1 - radius, y1 - radius, 0, 90),
            (x0 + radius, y1 - radius, 90, 180),
        )
        for cx, cy, start, end in corners:
            for angle in range(start, end + 1):
                rad = math.radians(angle)
                stroke(round(cx + radius * math.cos(rad)), round(cy + radius * math.sin(rad)), color, width)

    # The browser frame: a rounded rectangle with a title bar.
    frame_x0, frame_y0, frame_x1, frame_y1 = 76, 108, 436, 404
    rounded_rect(frame_x0, frame_y0, frame_x1, frame_y1, 28, INK, width=16)
    line(frame_x0, frame_y0 + 56, frame_x1, frame_y0 + 56, INK, width=12)

    # Three window dots in the title bar.
    for offset in range(3):
        fill_circle(frame_x0 + 40 + offset * 36, frame_y0 + 28, 9, ACCENT)

    # The edge: a line under the frame, with three nodes.
    edge_y = 456
    line(frame_x0 + 40, edge_y, frame_x1 - 40, edge_y, ACCENT, width=12)
    for offset in (0, 1, 2):
        cx = frame_x0 + 96 + offset * 112
        fill_circle(cx, edge_y, 20, INK)
        fill_circle(cx, edge_y, 12, ACCENT)

    # The hashed-asset chip: a small rounded square on the frame's edge.
    chip_x0, chip_y0, chip_x1, chip_y1 = 196, 236, 316, 316
    rounded_rect(chip_x0, chip_y0, chip_x1, chip_y1, 18, CHIP, width=12)
    fill_rect(chip_x0 + 30, chip_y0 + 34, chip_x1 - 30, chip_y0 + 44, CHIP)
    fill_rect(chip_x0 + 30, chip_y0 + 54, chip_x1 - 56, chip_y0 + 64, CHIP)

    return px


def write_png(path: Path, px) -> None:
    raw = bytearray()
    for row in px:
        raw.append(0)  # filter: none
        for r, g, b in row:
            raw.extend((r, g, b))

    def chunk(kind: bytes, data: bytes) -> bytes:
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

    ihdr = struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0)
    path.write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
        + chunk(b"IEND", b"")
    )


if __name__ == "__main__":
    out = Path(__file__).resolve().parent / "icon.png"
    write_png(out, image())
    print("wrote %s (%dx%d)" % (out, SIZE, SIZE))
