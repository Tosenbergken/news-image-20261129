#!/usr/bin/env python3
"""Render a 1024x1024 editorial front page for Sunday 29 November 2026.

Pure standard library: a hand-built 5x7 bitmap font, a tiny RGB canvas and a
minimal PNG encoder (zlib + struct). No PIL, no system fonts, no network.
"""

import os
import struct
import zlib

W = H = 1024
M = 56                      # page margin
RIGHT = W - M
CONTENT_W = RIGHT - M

PAPER = (246, 242, 232)
INK = (28, 30, 34)
ACCENT = (170, 40, 36)
MUTED = (140, 134, 124)

# 5 wide by 7 tall glyphs, rows separated by "/".
FONT = {
    "A": "01110/10001/10001/11111/10001/10001/10001",
    "B": "11110/10001/10001/11110/10001/10001/11110",
    "C": "01111/10000/10000/10000/10000/10000/01111",
    "D": "11110/10001/10001/10001/10001/10001/11110",
    "E": "11111/10000/10000/11110/10000/10000/11111",
    "F": "11111/10000/10000/11110/10000/10000/10000",
    "G": "01111/10000/10000/10111/10001/10001/01110",
    "H": "10001/10001/10001/11111/10001/10001/10001",
    "I": "11111/00100/00100/00100/00100/00100/11111",
    "J": "00111/00010/00010/00010/00010/10010/01100",
    "K": "10001/10010/10100/11000/10100/10010/10001",
    "L": "10000/10000/10000/10000/10000/10000/11111",
    "M": "10001/11011/10101/10101/10001/10001/10001",
    "N": "10001/11001/10101/10011/10001/10001/10001",
    "O": "01110/10001/10001/10001/10001/10001/01110",
    "P": "11110/10001/10001/11110/10000/10000/10000",
    "Q": "01110/10001/10001/10001/10101/10010/01101",
    "R": "11110/10001/10001/11110/10100/10010/10001",
    "S": "01111/10000/10000/01110/00001/00001/11110",
    "T": "11111/00100/00100/00100/00100/00100/00100",
    "U": "10001/10001/10001/10001/10001/10001/01110",
    "V": "10001/10001/10001/10001/10001/01010/00100",
    "W": "10001/10001/10001/10101/10101/11011/10001",
    "X": "10001/10001/01010/00100/01010/10001/10001",
    "Y": "10001/10001/01010/00100/00100/00100/00100",
    "Z": "11111/00001/00010/00100/01000/10000/11111",
    "0": "01110/10011/10011/10101/11001/11001/01110",
    "1": "00100/01100/00100/00100/00100/00100/01110",
    "2": "01110/10001/00001/00010/00100/01000/11111",
    "3": "11111/00010/00100/00010/00001/10001/01110",
    "4": "00010/00110/01010/10010/11111/00010/00010",
    "5": "11111/10000/11110/00001/00001/10001/01110",
    "6": "00110/01000/10000/11110/10001/10001/01110",
    "7": "11111/00001/00010/00100/01000/01000/01000",
    "8": "01110/10001/10001/01110/10001/10001/01110",
    "9": "01110/10001/10001/01111/00001/00010/01100",
    " ": "00000/00000/00000/00000/00000/00000/00000",
    ".": "00000/00000/00000/00000/00000/01100/01100",
    ",": "00000/00000/00000/00000/00110/00100/01000",
    ":": "00000/01100/01100/00000/01100/01100/00000",
    "-": "00000/00000/00000/11111/00000/00000/00000",
    "/": "00001/00010/00010/00100/01000/01000/10000",
    "'": "00100/00100/01000/00000/00000/00000/00000",
    "!": "00100/00100/00100/00100/00100/00000/00100",
    "?": "01110/10001/00001/00010/00100/00000/00100",
}


class Canvas:
    def __init__(self, w, h, bg):
        self.w, self.h = w, h
        self.buf = bytearray(bytes(bg) * (w * h))

    def rect(self, x, y, w, h, color):
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(self.w, x + w), min(self.h, y + h)
        if x1 <= x0 or y1 <= y0:
            return
        row = bytes(color) * (x1 - x0)
        for yy in range(y0, y1):
            i = (yy * self.w + x0) * 3
            self.buf[i:i + len(row)] = row

    def hline(self, x0, x1, y, color, thickness=1):
        self.rect(x0, y, x1 - x0, thickness, color)

    def text_width(self, s, scale=1, bold=False):
        if not s:
            return 0
        return len(s) * 6 * scale - scale + (1 if bold else 0)

    def text(self, x, y, s, scale=1, color=INK, bold=False):
        step = 6 * scale
        for i, ch in enumerate(s.upper()):
            rows = FONT.get(ch)
            if rows is None:
                continue
            gx = x + i * step
            for ry, bits in enumerate(rows.split("/")):
                for rx, bit in enumerate(bits):
                    if bit == "1":
                        px = gx + rx * scale
                        self.rect(px, y + ry * scale, scale + (1 if bold else 0), scale, color)

    def text_right(self, x_end, y, s, scale=1, color=INK, bold=False):
        self.text(x_end - self.text_width(s, scale, bold), y, s, scale, color, bold)


def write_png(path, w, h, rgb):
    raw = bytearray()
    stride = w * 3
    for y in range(h):
        raw.append(0)                                # filter: none
        raw += rgb[y * stride:(y + 1) * stride]
    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))
    header = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) +
           chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


STORIES = [
    ("SPAIN", "SNAP ELECTION: CONSERVATIVES LEAD, FAR RIGHT GAINS"),
    ("TAIWAN", "KMT'S CHIANG WAN-AN WINS TAIPEI RE-ELECTION"),
    ("MYANMAR", "AIRSTRIKES ON RAKHINE TOWNS KILL DOZENS"),
    ("STRAIT OF HORMUZ", "TWO TANKERS EXPLODE AFTER HITTING NAVAL MINES"),
    ("PAKISTAN/SAUDI", "PAKISTAN TO SEND TROOPS TO SAUDI ARABIA"),
    ("SWITZERLAND", "REFERENDUM EASES ARMS EXPORT RESTRICTIONS"),
    ("IRAN", "'SILENT WAR': IRAN REELS AS US BLOCKADE BITES"),
]


def build():
    c = Canvas(W, H, PAPER)

    # Masthead strip and rule.
    c.text(M, 54, "WORLD NEWS BRIEF", 2, INK)
    c.text_right(RIGHT, 54, "SUNDAY EDITION", 2, MUTED)
    c.hline(M, RIGHT, 82, INK, 2)

    # Date block.
    c.text(M, 108, "SUNDAY", 3, ACCENT)
    c.text(M, 140, "29 NOVEMBER 2026", 9, INK)
    c.text(M, 226, "SEVEN STORIES FROM A DAY OF VOTES, STRIKES AND PRESSURE", 2, MUTED)
    c.hline(M, RIGHT, 262, MUTED, 1)

    # Story cards: region badge on the left, one-line headline on the right.
    headline_x = 300
    card_top = 288
    step = 96
    for i, (region, headline) in enumerate(STORIES):
        top = card_top + i * step
        c.hline(M, RIGHT, top, MUTED, 1)
        badge_w = c.text_width(region, 2) + 24
        c.rect(M, top + 30, badge_w, 28, ACCENT)
        c.text(M + 12, top + 37, region, 2, PAPER)
        c.text(headline_x, top + 37, headline, 2, INK, bold=True)

    c.hline(M, RIGHT, card_top + len(STORIES) * step, MUTED, 1)
    return c


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "out"
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    size = write_png(path, W, H, build().buf)
    print("wrote %s (%d bytes, %dx%d)" % (path, size, W, H))


if __name__ == "__main__":
    main()
