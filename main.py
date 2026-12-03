#!/usr/bin/env python3
"""news-image-20261203 — "The World in One Day": Thursday 3 December 2026.

Draws a one-page newspaper front page summing up 3 December 2026 world
news, with the PYTHON STANDARD LIBRARY ONLY (math, os, struct, zlib).
No Pillow, no numpy, no network, no external files.

Technique: an RGB bytearray framebuffer, span-based rect/ellipse/polygon
fills, a hand-made 5x7 bitmap font, and a hand-written PNG encoder
(zlib + struct, RGB, filter 0). Output is deterministic: the same code
always writes the same bytes. Size 1024x1024, well under 1 MiB.

Stories are real events reported on 3 December 2026 (verified against
Reuters, AP, BBC, NPR, The Hindu and AAP reporting of that day):
Kyiv drone strikes, the Epstein files bill, Xi hosting Kim in Beijing,
Estonia's border closure, the UN Lebanon findings, India's delimitation
bill, Gukesh's Game 7 draw, Victoria's election, Tasmania's bushfire,
the California storm, the Mauritania boat tragedy, Gaia's star map,
Shenzhou-23's return, and more across 11 regions and 15 fields.
Run: python3 main.py  (writes /output/entry.png, deterministic bytes)
v1: submitted early on 3 December; iterate with fresher stories
before the 5 December deadline if the day's news develops further.
"""
import math
import os
import struct
import zlib

W = H = 1024

# ---------------------------------------------------------------- palette
PAPER = (246, 241, 227)
PAPER_DARK = (238, 231, 210)
INK = (24, 24, 24)
NAVY = (22, 35, 63)
NAVY_LIGHT = (38, 58, 96)
RED = (193, 39, 45)
RED_DARK = (150, 24, 30)
GOLD = (232, 163, 23)
GOLD_LIGHT = (248, 205, 92)
TEAL = (31, 122, 107)
BLUE = (46, 95, 163)
SKY = (135, 178, 214)
SKY_DARK = (18, 28, 52)
WHITE = (255, 255, 255)
GREY = (110, 110, 104)
GREY_LIGHT = (200, 196, 182)
ORANGE = (238, 110, 32)
YELLOW = (250, 204, 60)
GREEN = (74, 140, 74)
BROWN = (96, 64, 40)

# ---------------------------------------------------------------- framebuffer
PIX = bytearray(W * H * 3)


def rect(x0, y0, x1, y1, c):
    """Filled rectangle, clipped, inclusive coordinates."""
    x0 = max(0, int(x0))
    y0 = max(0, int(y0))
    x1 = min(W - 1, int(x1))
    y1 = min(H - 1, int(y1))
    if x1 < x0 or y1 < y0:
        return
    row = bytes(c) * (x1 - x0 + 1)
    for y in range(y0, y1 + 1):
        o = (y * W + x0) * 3
        PIX[o:o + len(row)] = row


def hline(x0, x1, y, c):
    rect(x0, y, x1, y, c)


def vline(x, y0, y1, c):
    rect(x, y0, x, y1, c)


def ellipse(cx, cy, rx, ry, c):
    cx = int(cx)
    cy = int(cy)
    rx = max(1, int(rx))
    ry = max(1, int(ry))
    for y in range(max(0, cy - ry), min(H - 1, cy + ry) + 1):
        dy = (y - cy) / ry
        dx = rx * math.sqrt(max(0.0, 1.0 - dy * dy))
        rect(cx - dx, y, cx + dx, y, c)


def circle(cx, cy, r, c):
    ellipse(cx, cy, r, r, c)


def polygon(points, c):
    """Scanline polygon fill."""
    if len(points) < 3:
        return
    ys = [p[1] for p in points]
    y0 = max(0, int(min(ys)))
    y1 = min(H - 1, int(max(ys)))
    n = len(points)
    for y in range(y0, y1 + 1):
        xs = []
        for i in range(n):
            x1, y1p = points[i]
            x2, y2p = points[(i + 1) % n]
            if (y1p <= y < y2p) or (y2p <= y < y1p):
                xs.append(x1 + (y - y1p) * (x2 - x1) / (y2p - y1p))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            rect(math.ceil(xs[i]), y, math.floor(xs[i + 1]), y, c)


def disc(cx, cy, r, c):
    ellipse(cx, cy, r, r, c)


def line(x0, y0, x1, y1, c, w=1):
    """Thick line drawn as stamped discs along the segment."""
    dx = x1 - x0
    dy = y1 - y0
    steps = int(max(abs(dx), abs(dy))) + 1
    r = max(1, w // 2)
    for i in range(steps + 1):
        t = i / steps
        disc(int(round(x0 + dx * t)), int(round(y0 + dy * t)), r, c)


def star(cx, cy, r_out, r_in, c, points=5, rot=-math.pi / 2):
    pts = []
    for i in range(points * 2):
        r = r_out if i % 2 == 0 else r_in
        a = rot + i * math.pi / points
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    polygon(pts, c)


# ---------------------------------------------------------------- 5x7 font
# Each glyph: 7 rows of 5 pixels, '#' = on.
FONT = {
    'A': (".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"),
    'B': ("####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."),
    'C': (".####", "#....", "#....", "#....", "#....", "#...#", ".###."),
    'D': ("####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."),
    'E': ("#####", "#....", "#....", "####.", "#....", "#....", "#####"),
    'F': ("#####", "#....", "#....", "####.", "#....", "#....", "#...."),
    'G': (".####", "#....", "#....", "#.###", "#...#", "#...#", ".###."),
    'H': ("#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"),
    'I': (".###.", "..#..", "..#..", "..#..", "..#..", "..#..", ".###."),
    'J': ("..###", "...#.", "...#.", "...#.", "...#.", "#..#.", ".##.."),
    'K': ("#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"),
    'L': ("#....", "#....", "#....", "#....", "#....", "#....", "#####"),
    'M': ("#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"),
    'N': ("#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#", "#...#"),
    'O': (".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."),
    'P': ("####.", "#...#", "#...#", "####.", "#....", "#....", "#...."),
    'Q': (".###.", "#...#", "#...#", "#...#", "#.#.#", "#..#.", ".##.#"),
    'R': ("####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"),
    'S': (".####", "#....", "#....", ".###.", "....#", "....#", "####."),
    'T': ("#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."),
    'U': ("#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."),
    'V': ("#...#", "#...#", "#...#", "#...#", "#...#", ".#.#.", "..#.."),
    'W': ("#...#", "#...#", "#...#", "#.#.#", "#.#.#", "#.#.#", ".#.#."),
    'X': ("#...#", "#...#", ".#.#.", "..#..", ".#.#.", "#...#", "#...#"),
    'Y': ("#...#", "#...#", ".#.#.", "..#..", "..#..", "..#..", "..#.."),
    'Z': ("#####", "....#", "...#.", "..#..", ".#...", "#....", "#####"),
    '0': (".###.", "#...#", "#..##", "#.#.#", "##..#", "#...#", ".###."),
    '1': ("..#..", ".##..", "..#..", "..#..", "..#..", "..#..", ".###."),
    '2': (".###.", "#...#", "....#", "...#.", "..#..", ".#...", "#####"),
    '3': ("#####", "...#.", "..#..", "...#.", "....#", "#...#", ".###."),
    '4': ("...#.", "..##.", ".#.#.", "#..#.", "#####", "...#.", "...#."),
    '5': ("#####", "#....", "####.", "....#", "....#", "#...#", ".###."),
    '6': ("..##.", ".#...", "#....", "####.", "#...#", "#...#", ".###."),
    '7': ("#####", "....#", "...#.", "..#..", ".#...", ".#...", ".#..."),
    '8': (".###.", "#...#", "#...#", ".###.", "#...#", "#...#", ".###."),
    '9': (".###.", "#...#", "#...#", ".####", "....#", "...#.", ".##.."),
    ' ': (".....", ".....", ".....", ".....", ".....", ".....", "....."),
    '.': (".....", ".....", ".....", ".....", ".....", ".##..", ".##.."),
    ',': (".....", ".....", ".....", ".....", ".##..", "..#..", ".#..."),
    ':': (".....", ".##..", ".##..", ".....", ".##..", ".##..", "....."),
    ';': (".....", ".##..", ".##..", ".....", ".##..", "..#..", ".#..."),
    '!': ("..#..", "..#..", "..#..", "..#..", "..#..", ".....", "..#.."),
    '?': (".###.", "#...#", "....#", "...#.", "..#..", ".....", "..#.."),
    '-': (".....", ".....", ".....", ".###.", ".....", ".....", "....."),
    '(': ("...#.", "..#..", ".#...", ".#...", ".#...", "..#..", "...#."),
    ')': (".#...", "..#..", "...#.", "...#.", "...#.", "..#..", ".#..."),
    '/': ("....#", "...#.", "...#.", "..#..", ".#...", ".#...", "#...."),
    '&': (".##..", "#..#.", "#.#..", ".#...", "#.#.#", "#..#.", ".##.#"),
    '%': ("##..#", "##.#.", "...#.", "..#..", ".#...", "#.##.", "#..##"),
    '+': (".....", "..#..", "..#..", "#####", "..#..", "..#..", "....."),
    '=': (".....", ".....", "#####", ".....", "#####", ".....", "....."),
    '$': ("..#..", ".####", "#.#..", ".###.", "..#.#", "####.", "..#.."),
    '#': (".#.#.", ".#.#.", "#####", ".#.#.", "#####", ".#.#.", ".#.#."),
    "'": ("..#..", "..#..", ".#...", ".....", ".....", ".....", "....."),
    '"': (".#.#.", ".#.#.", ".....", ".....", ".....", ".....", "....."),
    '*': (".....", "#.#.#", ".###.", "#####", ".###.", "#.#.#", "....."),
    '@': (".###.", "#...#", "#.###", "#.#.#", "#.##.", "#....", ".###."),
    '_': (".....", ".....", ".....", ".....", ".....", ".....", "#####"),
    '<': ("...#.", "..#..", ".#...", "#....", ".#...", "..#..", "...#."),
    '>': (".#...", "..#..", "...#.", "....#", "...#.", "..#..", ".#..."),
    '•': (".....", ".....", ".##..", ".##..", ".##..", ".....", "....."),
    '×': (".....", "#...#", ".#.#.", "..#..", ".#.#.", "#...#", "....."),
}
# Aliases for characters that appear in story text.
FONT['—'] = FONT['-']
FONT['–'] = FONT['-']
FONT['’'] = FONT["'"]
FONT['‘'] = FONT["'"]
FONT['“'] = FONT['"']
FONT['”'] = FONT['"']


def text_width(s, scale):
    return len(s) * 6 * scale - scale


def text(x, y, s, scale, color):
    """Draw text at (x, y); returns the x just past the last glyph."""
    s = s.upper()
    cx = int(x)
    y = int(y)
    for ch in s:
        g = FONT.get(ch)
        if g is None:
            g = FONT[' ']
        for r in range(7):
            row = g[r]
            for col in range(5):
                if row[col] == '#':
                    rect(cx + col * scale, y + r * scale,
                         cx + col * scale + scale - 1,
                         y + r * scale + scale - 1, color)
        cx += 6 * scale
    return cx


def center_text(y, s, scale, color, x0=0, x1=W):
    w = text_width(s, scale)
    text((x0 + x1 - w) // 2, y, s, scale, color)


def wrap_text(s, max_w_px, scale):
    """Greedy word wrap; returns a list of lines fitting max_w_px."""
    max_chars = max(1, max_w_px // (6 * scale))
    words = s.split(' ')
    lines = []
    cur = ''
    for w in words:
        if not cur:
            cur = w
        elif len(cur) + 1 + len(w) <= max_chars:
            cur += ' ' + w
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    # Split any single over-long word.
    out = []
    for ln in lines:
        while len(ln) > max_chars:
            out.append(ln[:max_chars])
            ln = ln[max_chars:]
        out.append(ln)
    return out


def text_block(x, y, s, scale, color, max_w_px, line_gap=4):
    lines = wrap_text(s, max_w_px, scale)
    for i, ln in enumerate(lines):
        text(x, y + i * (7 * scale + line_gap), ln, scale, color)
    return y + len(lines) * (7 * scale + line_gap)

# ---------------------------------------------------------------- icons
# Small pictograms drawn inside a square chip (x, y, size). Each takes the
# chip's top-left corner and side length; colours are fixed per icon.

def icon_flame(x, y, s):
    u = s / 34.0
    polygon([(x + 17 * u, y + 2 * u), (x + 26 * u, y + 14 * u),
             (x + 30 * u, y + 24 * u), (x + 22 * u, y + 32 * u),
             (x + 12 * u, y + 32 * u), (x + 4 * u, y + 24 * u),
             (x + 8 * u, y + 14 * u)], ORANGE)
    polygon([(x + 17 * u, y + 14 * u), (x + 22 * u, y + 20 * u),
             (x + 22 * u, y + 27 * u), (x + 12 * u, y + 27 * u),
             (x + 12 * u, y + 20 * u)], YELLOW)


def icon_dome(x, y, s):
    u = s / 34.0
    rect(x + 4 * u, y + 26 * u, x + 30 * u, y + 32 * u, WHITE)
    rect(x + 7 * u, y + 18 * u, x + 27 * u, y + 25 * u, WHITE)
    for cx in (9, 14, 20, 25):
        rect(x + cx * u, y + 19 * u, x + (cx + 2) * u, y + 25 * u, NAVY)
    ellipse(x + 17 * u, y + 18 * u, 10 * u, 8 * u, WHITE)
    rect(x + 16 * u, y + 6 * u, x + 18 * u, y + 11 * u, GOLD)
    disc(x + 17 * u, y + 5 * u, 2 * u, GOLD)


def icon_flags(x, y, s):
    u = s / 34.0
    rect(x + 6 * u, y + 4 * u, x + 8 * u, y + 32 * u, INK)
    rect(x + 26 * u, y + 4 * u, x + 28 * u, y + 32 * u, INK)
    polygon([(x + 8 * u, y + 5 * u), (x + 24 * u, y + 8 * u),
             (x + 8 * u, y + 13 * u)], RED)
    polygon([(x + 28 * u, y + 5 * u), (x + 12 * u, y + 8 * u),
             (x + 28 * u, y + 13 * u)], BLUE)
    rect(x + 2 * u, y + 30 * u, x + 32 * u, y + 32 * u, GREEN)


def icon_barrier(x, y, s):
    u = s / 34.0
    rect(x + 3 * u, y + 26 * u, x + 31 * u, y + 32 * u, GREY)
    for cx in (6, 22):
        rect(x + cx * u, y + 12 * u, x + (cx + 3) * u, y + 26 * u, INK)
    polygon([(x + 3 * u, y + 12 * u), (x + 31 * u, y + 12 * u),
             (x + 31 * u, y + 18 * u), (x + 3 * u, y + 18 * u)], WHITE)
    for i in range(5):
        polygon([(x + (4 + i * 6) * u, y + 12 * u), (x + (8 + i * 6) * u, y + 12 * u),
                 (x + (5 + i * 6) * u, y + 18 * u), (x + (1 + i * 6) * u, y + 18 * u)], RED)


def icon_scales(x, y, s):
    u = s / 34.0
    rect(x + 16 * u, y + 4 * u, x + 18 * u, y + 28 * u, GOLD)
    rect(x + 6 * u, y + 6 * u, x + 28 * u, y + 8 * u, GOLD)
    line(x + 7 * u, y + 7 * u, x + 4 * u, y + 16 * u, GOLD, 2)
    line(x + 7 * u, y + 7 * u, x + 10 * u, y + 16 * u, GOLD, 2)
    line(x + 27 * u, y + 7 * u, x + 24 * u, y + 16 * u, GOLD, 2)
    line(x + 27 * u, y + 7 * u, x + 30 * u, y + 16 * u, GOLD, 2)
    ellipse(x + 7 * u, y + 17 * u, 5 * u, 2 * u, GOLD)
    ellipse(x + 27 * u, y + 17 * u, 5 * u, 2 * u, GOLD)
    rect(x + 11 * u, y + 28 * u, x + 23 * u, y + 32 * u, GOLD)


def icon_ballot(x, y, s):
    u = s / 34.0
    rect(x + 6 * u, y + 14 * u, x + 28 * u, y + 32 * u, BLUE)
    rect(x + 12 * u, y + 15 * u, x + 22 * u, y + 17 * u, PAPER)
    polygon([(x + 14 * u, y + 4 * u), (x + 24 * u, y + 4 * u),
             (x + 24 * u, y + 15 * u), (x + 14 * u, y + 15 * u)], WHITE)
    line(x + 16 * u, y + 12 * u, x + 22 * u, y + 6 * u, RED, 2)


def icon_pawn(x, y, s):
    u = s / 34.0
    disc(x + 17 * u, y + 9 * u, 5 * u, INK)
    polygon([(x + 13 * u, y + 13 * u), (x + 21 * u, y + 13 * u),
             (x + 25 * u, y + 27 * u), (x + 9 * u, y + 27 * u)], INK)
    rect(x + 7 * u, y + 27 * u, x + 27 * u, y + 31 * u, INK)


def icon_sun(x, y, s):
    u = s / 34.0
    disc(x + 17 * u, y + 17 * u, 8 * u, GOLD)
    for a in range(8):
        ang = a * math.pi / 4
        line(x + 17 * u + 11 * u * math.cos(ang), y + 17 * u + 11 * u * math.sin(ang),
             x + 17 * u + 15 * u * math.cos(ang), y + 17 * u + 15 * u * math.sin(ang),
             GOLD, 2)


def icon_rain(x, y, s):
    u = s / 34.0
    ellipse(x + 13 * u, y + 13 * u, 9 * u, 6 * u, BLUE)
    ellipse(x + 21 * u, y + 13 * u, 8 * u, 6 * u, BLUE)
    rect(x + 6 * u, y + 13 * u, x + 27 * u, y + 17 * u, BLUE)
    for cx in (10, 17, 24):
        line(x + cx * u, y + 21 * u, x + (cx - 2) * u, y + 29 * u, BLUE, 2)


def icon_boat(x, y, s):
    u = s / 34.0
    polygon([(x + 5 * u, y + 16 * u), (x + 29 * u, y + 16 * u),
             (x + 24 * u, y + 26 * u), (x + 10 * u, y + 26 * u)], BROWN)
    rect(x + 16 * u, y + 6 * u, x + 18 * u, y + 16 * u, INK)
    polygon([(x + 18 * u, y + 7 * u), (x + 28 * u, y + 15 * u),
             (x + 18 * u, y + 15 * u)], WHITE)
    for cx in (4, 12, 20, 28):
        ellipse(x + cx * u, y + 29 * u, 5 * u, 2 * u, BLUE)


def icon_star(x, y, s):
    star(x + s / 2, y + s / 2, s * 0.48, s * 0.2, GOLD)


def icon_rocket(x, y, s):
    u = s / 34.0
    polygon([(x + 17 * u, y + 2 * u), (x + 23 * u, y + 12 * u),
             (x + 23 * u, y + 24 * u), (x + 11 * u, y + 24 * u),
             (x + 11 * u, y + 12 * u)], WHITE)
    disc(x + 17 * u, y + 12 * u, 3 * u, BLUE)
    polygon([(x + 11 * u, y + 20 * u), (x + 5 * u, y + 28 * u),
             (x + 11 * u, y + 26 * u)], RED)
    polygon([(x + 23 * u, y + 20 * u), (x + 29 * u, y + 28 * u),
             (x + 23 * u, y + 26 * u)], RED)
    polygon([(x + 14 * u, y + 24 * u), (x + 20 * u, y + 24 * u),
             (x + 17 * u, y + 32 * u)], ORANGE)


def icon_leaf(x, y, s):
    u = s / 34.0
    polygon([(x + 17 * u, y + 3 * u), (x + 29 * u, y + 15 * u),
             (x + 17 * u, y + 29 * u), (x + 5 * u, y + 15 * u)], GREEN)
    line(x + 17 * u, y + 5 * u, x + 17 * u, y + 27 * u, (46, 100, 46), 2)


def icon_chip(x, y, s):
    u = s / 34.0
    for i in range(3):
        rect(x + (5 + i * 9) * u, y + 2 * u, x + (7 + i * 9) * u, y + 6 * u, INK)
        rect(x + (5 + i * 9) * u, y + 28 * u, x + (7 + i * 9) * u, y + 32 * u, INK)
        rect(x + 2 * u, y + (5 + i * 9) * u, x + 6 * u, y + (7 + i * 9) * u, INK)
        rect(x + 28 * u, y + (5 + i * 9) * u, x + 32 * u, y + (7 + i * 9) * u, INK)
    rect(x + 8 * u, y + 8 * u, x + 26 * u, y + 26 * u, INK)
    rect(x + 13 * u, y + 13 * u, x + 21 * u, y + 21 * u, TEAL)


def icon_shield(x, y, s):
    u = s / 34.0
    polygon([(x + 5 * u, y + 4 * u), (x + 29 * u, y + 4 * u),
             (x + 29 * u, y + 18 * u), (x + 17 * u, y + 32 * u),
             (x + 5 * u, y + 18 * u)], BLUE)
    line(x + 12 * u, y + 16 * u, x + 16 * u, y + 22 * u, WHITE, 3)
    line(x + 16 * u, y + 22 * u, x + 24 * u, y + 9 * u, WHITE, 3)


def icon_ball(x, y, s):
    u = s / 34.0
    disc(x + 17 * u, y + 17 * u, 13 * u, RED_DARK)
    line(x + 8 * u, y + 8 * u, x + 26 * u, y + 26 * u, WHITE, 1)
    line(x + 26 * u, y + 8 * u, x + 8 * u, y + 26 * u, WHITE, 1)


def icon_chart(x, y, s):
    u = s / 34.0
    rect(x + 5 * u, y + 5 * u, x + 7 * u, y + 29 * u, INK)
    rect(x + 5 * u, y + 27 * u, x + 29 * u, y + 29 * u, INK)
    rect(x + 10 * u, y + 20 * u, x + 14 * u, y + 27 * u, TEAL)
    rect(x + 16 * u, y + 14 * u, x + 20 * u, y + 27 * u, TEAL)
    rect(x + 22 * u, y + 8 * u, x + 26 * u, y + 27 * u, RED)


def icon_ship(x, y, s):
    u = s / 34.0
    polygon([(x + 3 * u, y + 20 * u), (x + 31 * u, y + 20 * u),
             (x + 27 * u, y + 28 * u), (x + 7 * u, y + 28 * u)], BROWN)
    rect(x + 7 * u, y + 12 * u, x + 13 * u, y + 20 * u, RED)
    rect(x + 14 * u, y + 12 * u, x + 20 * u, y + 20 * u, GOLD)
    rect(x + 21 * u, y + 12 * u, x + 27 * u, y + 20 * u, BLUE)
    rect(x + 24 * u, y + 5 * u, x + 26 * u, y + 12 * u, INK)
    for cx in (4, 12, 20, 28):
        ellipse(x + cx * u, y + 30 * u, 5 * u, 2 * u, BLUE)


def icon_gem(x, y, s):
    u = s / 34.0
    polygon([(x + 9 * u, y + 6 * u), (x + 25 * u, y + 6 * u),
             (x + 30 * u, y + 14 * u), (x + 17 * u, y + 31 * u),
             (x + 4 * u, y + 14 * u)], TEAL)
    line(x + 9 * u, y + 6 * u, x + 17 * u, y + 31 * u, WHITE, 1)
    line(x + 25 * u, y + 6 * u, x + 17 * u, y + 31 * u, WHITE, 1)
    line(x + 4 * u, y + 14 * u, x + 30 * u, y + 14 * u, WHITE, 1)


def icon_globe(x, y, s):
    u = s / 34.0
    disc(x + 17 * u, y + 17 * u, 14 * u, BLUE)
    ellipse(x + 17 * u, y + 17 * u, 6 * u, 14 * u, TEAL)
    rect(x + 3 * u, y + 15 * u, x + 31 * u, y + 19 * u, TEAL)


ICONS = {
    'flame': icon_flame, 'dome': icon_dome, 'flags': icon_flags,
    'barrier': icon_barrier, 'scales': icon_scales, 'ballot': icon_ballot,
    'pawn': icon_pawn, 'sun': icon_sun, 'rain': icon_rain, 'boat': icon_boat,
    'star': icon_star, 'rocket': icon_rocket, 'leaf': icon_leaf,
    'chip': icon_chip, 'shield': icon_shield, 'ball': icon_ball,
    'chart': icon_chart, 'ship': icon_ship, 'gem': icon_gem,
    'globe': icon_globe,
}

# ---------------------------------------------------------------- lead scene
def draw_kyiv(x, y, w, h):
    """Night Kyiv under drone attack: skyline, gold-domed church, a drone,
    an explosion by the embassy, burning cars. Drawn in a w x h box."""
    rect(x, y, x + w - 1, y + h - 1, SKY_DARK)
    # stars (fixed positions, deterministic)
    for sx, sy in [(0.06, 0.08), (0.18, 0.05), (0.33, 0.10), (0.47, 0.06),
                   (0.58, 0.12), (0.71, 0.05), (0.84, 0.09), (0.93, 0.06),
                   (0.26, 0.16), (0.66, 0.15), (0.78, 0.18), (0.12, 0.18)]:
        rect(x + int(sx * w), y + int(sy * h),
             x + int(sx * w) + 2, y + int(sy * h) + 2, WHITE)
    # distant skyline
    base = y + h - 46
    buildings = [(0.00, 0.10, 0.42), (0.11, 0.13, 0.55), (0.25, 0.09, 0.38),
                 (0.35, 0.14, 0.62), (0.50, 0.11, 0.45), (0.62, 0.15, 0.58),
                 (0.78, 0.10, 0.40), (0.89, 0.12, 0.50)]
    for bx, bw, bh in buildings:
        rect(x + int(bx * w), base - int(bh * h * 0.55),
             x + int((bx + bw) * w), base, (28, 44, 76))
    # lit windows on the skyline
    for wx, wy in [(0.03, 0.55), (0.07, 0.62), (0.14, 0.48), (0.20, 0.58),
                   (0.28, 0.52), (0.38, 0.45), (0.44, 0.60), (0.53, 0.50),
                   (0.65, 0.44), (0.70, 0.58), (0.81, 0.52), (0.92, 0.46)]:
        rect(x + int(wx * w), y + int(wy * h),
             x + int(wx * w) + 3, y + int(wy * h) + 4, GOLD_LIGHT)
    # gold-domed church (St Sophia style), left of centre
    cx0 = x + int(0.30 * w)
    rect(cx0, base - 78, cx0 + 46, base, (52, 64, 104))
    ellipse(cx0 + 23, base - 78, 24, 20, GOLD)
    rect(cx0 + 21, base - 104, cx0 + 25, base - 84, GOLD)
    disc(cx0 + 23, base - 106, 3, GOLD)
    rect(cx0 + 8, base - 58, cx0 + 14, base - 40, (20, 30, 56))
    rect(cx0 + 32, base - 58, cx0 + 38, base - 40, (20, 30, 56))
    # embassy building with German colours, right of centre
    ex0 = x + int(0.62 * w)
    rect(ex0, base - 62, ex0 + 96, base, (214, 206, 188))
    rect(ex0 + 6, base - 56, ex0 + 90, base - 50, (0, 0, 0))
    rect(ex0 + 6, base - 49, ex0 + 90, base - 43, RED)
    rect(ex0 + 6, base - 42, ex0 + 90, base - 36, GOLD)
    for wx in range(6):
        rect(ex0 + 10 + wx * 14, base - 30, ex0 + 18 + wx * 14, base - 12,
             (40, 52, 84))
    # explosion burst beside the embassy
    bx, by = x + int(0.60 * w), base - 70
    star(bx, by, 46, 18, ORANGE, 8)
    star(bx, by, 28, 11, YELLOW, 8)
    disc(bx, by, 9, WHITE)
    ellipse(bx - 52, by + 26, 22, 12, (90, 90, 96))
    ellipse(bx + 44, by + 30, 26, 13, (90, 90, 96))
    ellipse(bx + 8, by + 44, 30, 12, (70, 70, 76))
    # drone, top right
    dx, dy = x + int(0.86 * w), y + int(0.16 * h)
    line(dx - 16, dy - 8, dx + 16, dy + 8, (200, 200, 200), 3)
    line(dx - 16, dy + 8, dx + 16, dy - 8, (200, 200, 200), 3)
    disc(dx, dy, 5, (230, 230, 230))
    disc(dx + 20, dy - 2, 3, RED)
    disc(dx - 20, dy + 10, 2, RED)
    # street + burning cars at the bottom
    rect(x, base, x + w - 1, y + h - 1, (16, 18, 26))
    for carx in (0.08, 0.44):
        cxx = x + int(carx * w)
        rect(cxx, base + 12, cxx + 44, base + 30, (120, 30, 30))
        rect(cxx + 8, base + 2, cxx + 34, base + 13, (90, 24, 24))
        polygon([(cxx + 10, base + 2), (cxx + 16, base - 14),
                 (cxx + 22, base - 6), (cxx + 28, base - 16),
                 (cxx + 34, base + 2)], ORANGE)
        polygon([(cxx + 16, base + 2), (cxx + 20, base - 8),
                 (cxx + 24, base + 2)], YELLOW)


def draw_card_art(kind, x, y, w, h):
    """Illustrated strip at the top of a top-story card."""
    if kind == 'dome':
        rect(x, y, x + w - 1, y + h - 1, SKY)
        ellipse(x + w // 2, y + h - 26, w // 4, h // 2 + 10, WHITE)
        rect(x + w // 2 - 4, y + 6, x + w // 2 + 4, y + 18, GOLD)
        rect(x + 14, y + h - 34, x + w - 14, y + h - 1, WHITE)
        for cx in range(6):
            rect(x + 26 + cx * 44, y + h - 30, x + 34 + cx * 44, y + h - 12, NAVY)
        rect(x, y + h - 8, x + w - 1, y + h - 1, NAVY)
    elif kind == 'flags':
        rect(x, y, x + w - 1, y + h - 1, SKY)
        disc(x + w - 40, y + 18, 14, YELLOW)
        rect(x + 60, y + 14, x + 64, y + h - 12, INK)
        rect(x + w - 130, y + 14, x + w - 126, y + h - 12, INK)
        polygon([(x + 64, y + 16), (x + 150, y + 30), (x + 64, y + 48)], RED)
        star(x + 96, y + 32, 8, 3, YELLOW)
        polygon([(x + w - 126, y + 16), (x + w - 210, y + 30),
                 (x + w - 126, y + 48)], BLUE)
        rect(x, y + h - 12, x + w - 1, y + h - 1, GREEN)
    elif kind == 'barrier':
        rect(x, y, x + w - 1, y + h - 1, (226, 220, 204))
        rect(x, y + h - 26, x + w - 1, y + h - 1, GREY)
        for bx in (20, w // 2 - 10, w - 60):
            polygon([(x + bx, y + h - 52), (x + bx + 40, y + h - 52),
                     (x + bx + 34, y + h - 26), (x + bx - 6, y + h - 26)], (96, 96, 96))
        rect(x + 10, y + 22, x + w - 10, y + 44, WHITE)
        for i in range(7):
            polygon([(x + 14 + i * 42, y + 22), (x + 36 + i * 42, y + 22),
                     (x + 24 + i * 42, y + 44), (x + 2 + i * 42, y + 44)], RED)
        for px in (30, w - 34):
            rect(x + px, y + 44, x + px + 6, y + h - 26, INK)


# ---------------------------------------------------------------- stories
# (region tag, headline <= 44 chars, icon key) — all verified from
# reporting dated 3 December 2026.
GRID_STORIES = [
    ("LEBANON", "UN: ISRAEL MAY HAVE COMMITTED WAR CRIMES", "scales"),
    ("INDIA", "LOK SABHA PASSES DELIMITATION BILL", "ballot"),
    ("CHESS", "GUKESH DRAWS GAME 7, STILL TRAILS SINDAROV", "pawn"),
    ("AUSTRALIA", "LABOR ROUTED IN VICTORIA", "ballot"),
    ("AUSTRALIA", "BUSHFIRE RACES ACROSS FLINDERS", "flame"),
    ("AUSTRALIA", "HEATWAVE TO PUSH ALL STATES PAST 40C", "sun"),
    ("USA", "STORM THREATENS SOUTHERN CALIFORNIA", "rain"),
    ("AFRICA", "50 MIGRANTS DEAD AS BOAT CAPSIZES", "boat"),
    ("SPACE", "GAIA MAPS NEARLY 2 BILLION STARS", "star"),
    ("SPACE", "SHENZHOU-23 CREW RETURNS TO EARTH", "rocket"),
    ("SCIENCE", "NASA GROWS FRUIT IN SPACE-LIKE CHAMBERS", "leaf"),
    ("TECH", "NVIDIA CHIEF GRILLED OVER CHINA CHIPS", "chip"),
    ("TECH", "CANADA DETECTS SUSPECTED AI ATTACK", "shield"),
    ("SPORT", "SA BEAT BANGLADESH BY 6 WICKETS", "ball"),
    ("MIDEAST", "TRUMP: SYRIA ELIGIBLE FOR US AID", "globe"),
    ("MIDEAST", "SAUDI COALITION STOPS HOUTHI MISSILE", "rocket"),
    ("AFRICA", "DR CONGO HALTS COBALT EXPORTS", "gem"),
    ("EUROPE", "EU BOARDS RUSSIAN SHADOW-FLEET SHIP", "ship"),
]

TOP_STORIES = [
    ("USA", "EPSTEIN BILL PASSES SENATE",
     "Unanimous vote sends the bill to Trump",
     "dome", RED),
    ("CHINA", "XI HOSTS KIM IN BEIJING",
     "First state visit by a North Korean leader",
     "flags", RED),
    ("ESTONIA", "ESTONIA CLOSES RUSSIAN BORDER",
     "Gates shut over sabotage plots blamed on Moscow",
     "barrier", RED),
]

TAG_COLORS = {
    "LEBANON": RED, "INDIA": (176, 92, 12), "CHESS": INK, "AUSTRALIA": TEAL,
    "USA": NAVY, "AFRICA": (122, 74, 22), "SPACE": (88, 52, 140),
    "SCIENCE": TEAL, "TECH": BLUE, "SPORT": (28, 110, 44),
    "MARKETS": (122, 74, 22), "MIDEAST": (140, 60, 90), "EUROPE": NAVY,
}


def draw_section_header(y, label, x0=16, x1=1008):
    text(x0, y, label, 2, RED)
    hline(x0 + text_width(label, 2) + 12, x1, y + 7, RED)
    return y + 22


def draw_top_card(x, y, w, h, tag, headline, sub, art, accent):
    rect(x, y, x + w - 1, y + h - 1, WHITE)
    rect(x, y, x + w - 1, y + 3, accent)
    draw_card_art(art, x + 8, y + 8, w - 16, 60)
    text(x + 10, y + 76, tag, 2, accent)
    lines = wrap_text(headline, w - 20, 3)
    yy = y + 96
    for ln in lines:
        text(x + 10, yy, ln, 3, INK)
        yy += 25
    yy += 6
    sub_lines = wrap_text(sub, w - 20, 2)
    for ln in sub_lines[:2]:
        text(x + 10, yy, ln, 2, (70, 70, 66))
        yy += 17


def draw_grid_cell(x, y, w, h, tag, headline, icon_key):
    rect(x, y, x + w - 1, y + h - 1, WHITE)
    chip = 36
    rect(x + 6, y + 4, x + 6 + chip - 1, y + 4 + chip - 1, PAPER_DARK)
    ICONS[icon_key](x + 7, y + 5, chip - 2)
    tx = x + 6 + chip + 8
    color = TAG_COLORS.get(tag, INK)
    text(tx, y + 5, tag, 2, color)
    lines = wrap_text(headline, w - (tx - x) - 8, 2)
    yy = y + 21
    for ln in lines[:2]:
        text(tx, yy, ln, 2, INK)
        yy += 15


def draw_page():
    rect(0, 0, W - 1, H - 1, PAPER)
    # ---- masthead
    rect(0, 0, W - 1, 116, NAVY)
    rect(0, 0, W - 1, 5, RED)
    center_text(16, "THE WORLD IN ONE DAY", 2, GOLD_LIGHT)
    center_text(38, "THURSDAY 3 DECEMBER 2026", 5, WHITE)
    rect(180, 92, 844, 96, RED)
    center_text(100, "KYIV UNDER FIRE  •  EPSTEIN BILL TO TRUMP  •  XI HOSTS KIM", 2, (200, 208, 224))
    # ---- lead story
    ly = 128
    text(16, ly, "LEAD  •  UKRAINE", 2, RED)
    draw_kyiv(16, ly + 22, 500, 200)
    hx = 536
    lines = ["RUSSIAN DRONES", "HIT KYIV:", "EMBASSY DAMAGED"]
    yy = ly + 22
    for ln in lines:
        text(hx, yy, ln, 4, INK)
        yy += 32
    yy += 6
    body = ("A drone blast outside the German embassy set cars ablaze in "
            "central Kyiv. Strikes killed 24 across Ukraine.")
    text_block(hx, yy, body, 2, (48, 48, 44), 1008 - hx, line_gap=3)
    rect(hx, ly + 192, 1008, ly + 220, RED)
    center_text(ly + 199, "24 KILLED ACROSS UKRAINE",
                2, WHITE, hx, 1008)
    # ---- top stories
    sy = draw_section_header(362, "TOP STORIES")
    card_w = 320
    for i, (tag, head, sub, art, accent) in enumerate(TOP_STORIES):
        draw_top_card(16 + i * (card_w + 16), sy, card_w, 200,
                      tag, head, sub, art, accent)
    # ---- around the world grid
    gy = draw_section_header(608, "AROUND THE WORLD  —  18 MORE STORIES")
    cols = 3
    rows = 6
    cell_w = 320
    cell_h = 50
    for idx, (tag, head, icon_key) in enumerate(GRID_STORIES):
        r, c = divmod(idx, cols)
        draw_grid_cell(16 + c * (cell_w + 16), gy + r * (cell_h + 6),
                       cell_w, cell_h, tag, head, icon_key)
    # ---- footer
    fy = 962
    hline(16, 1008, fy, INK)
    center_text(fy + 8, "ALL STORIES REPORTED ON 3 DECEMBER 2026", 2, INK)
    center_text(fy + 27,
                "SOURCES: REUTERS  •  AP  •  BBC  •  NPR  •  THE HINDU  •  AAP",
                2, (90, 90, 86))
    center_text(fy + 46, "make.fun  —  NEWS-IMAGE-20261203", 2, (90, 90, 86))

# ---------------------------------------------------------------- PNG output
def _chunk(typ, data):
    out = struct.pack(">I", len(data)) + typ + data
    out += struct.pack(">I", zlib.crc32(typ + data) & 0xFFFFFFFF)
    return out


def encode_png():
    raw = bytearray()
    for y in range(H):
        raw.append(0)  # filter: none
        raw += PIX[y * W * 3:(y + 1) * W * 3]
    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n"
            + _chunk(b"IHDR", ihdr)
            + _chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + _chunk(b"IEND", b""))


def main():
    draw_page()
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    with open(path, "wb") as f:
        f.write(encode_png())
    print("wrote", path)


if __name__ == "__main__":
    main()
