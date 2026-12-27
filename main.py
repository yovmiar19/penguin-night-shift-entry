#!/usr/bin/env python3
"""Penguin Night Shift -- one funny, warm picture, drawn with the stdlib only.

A huge, sleepy penguin in a nightcap and scarf squeezes onto the balcony of a
tiny lighthouse, cranking the lamp with one flipper and clutching a mug of
cocoa with the other, so the beam can guide a yawning little boat home.

The picture is rasterised by hand (scanline polygons / ellipses / thick
lines, 2x supersampling) and encoded as a PNG with zlib + struct.
No third-party packages.  Writes /output/entry.png (fallback ./entry.png).
"""

import math
import os
import struct
import zlib

W = H = 1024
S = 2                      # supersampling factor
CW, CH = W * S, H * S

INK = (17, 21, 38)
CREAM = (255, 243, 212)
RED = (231, 70, 60)
RED_D = (188, 48, 48)
GOLD = (255, 205, 84)
ORANGE = (246, 150, 44)
TEAL = (36, 182, 166)
PENG = (33, 41, 66)
PINK = (248, 168, 160)


class Canvas:
    def __init__(self):
        self.px = bytearray(CW * CH * 3)

    def span(self, y, x0, x1, col):
        if y < 0 or y >= CH:
            return
        x0 = max(0, x0)
        x1 = min(CW - 1, x1)
        if x1 < x0:
            return
        i = (y * CW + x0) * 3
        n = x1 - x0 + 1
        self.px[i:i + n * 3] = bytes(col) * n

    def span_alpha(self, y, x0, x1, col, a):
        if y < 0 or y >= CH:
            return
        x0 = max(0, x0)
        x1 = min(CW - 1, x1)
        if x1 < x0:
            return
        px = self.px
        ia = 255 - a
        r, g, b = col[0] * a, col[1] * a, col[2] * a
        i = (y * CW + x0) * 3
        end = (y * CW + x1) * 3
        while i <= end:
            px[i] = (r + px[i] * ia) // 255
            px[i + 1] = (g + px[i + 1] * ia) // 255
            px[i + 2] = (b + px[i + 2] * ia) // 255
            i += 3

    def rect(self, x0, y0, x1, y1, col):
        for y in range(int(y0 * S), int(y1 * S) + 1):
            self.span(y, int(x0 * S), int(x1 * S), col)

    def ellipse(self, cx, cy, rx, ry, col, alpha=None):
        y0, y1 = int((cy - ry) * S), int((cy + ry) * S)
        for y in range(y0, y1 + 1):
            t = ((y / S) - cy) / ry
            if abs(t) >= 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            if alpha is None:
                self.span(y, int((cx - dx) * S), int((cx + dx) * S), col)
            else:
                self.span_alpha(y, int((cx - dx) * S), int((cx + dx) * S),
                                col, alpha)

    def ellipse_o(self, cx, cy, rx, ry, col, w=6, ink=INK):
        self.ellipse(cx, cy, rx, ry, ink)
        self.ellipse(cx, cy, rx - w, ry - w, col)

    def poly(self, pts, col, alpha=None):
        ys = [p[1] for p in pts]
        y0, y1 = int(min(ys) * S), int(max(ys) * S)
        n = len(pts)
        for y in range(y0, y1 + 1):
            fy = y / S
            xs = []
            for i in range(n):
                x1, y1p = pts[i]
                x2, y2p = pts[(i + 1) % n]
                if (y1p <= fy < y2p) or (y2p <= fy < y1p):
                    xs.append(x1 + (fy - y1p) * (x2 - x1) / (y2p - y1p))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                if alpha is None:
                    self.span(y, int(xs[i] * S), int(xs[i + 1] * S), col)
                else:
                    self.span_alpha(y, int(xs[i] * S),
                                    int(xs[i + 1] * S), col, alpha)

    def poly_o(self, pts, col, w=6, ink=INK):
        self.poly(pts, col)
        for i in range(len(pts)):
            self.line(pts[i], pts[(i + 1) % len(pts)], w, ink)

    def line(self, p1, p2, w, col):
        x1, y1 = p1
        x2, y2 = p2
        dist = math.hypot(x2 - x1, y2 - y1)
        steps = max(1, int(dist * S))
        r = w / 2
        for i in range(steps + 1):
            t = i / steps
            self.ellipse(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, r, r, col)

    def line_o(self, p1, p2, w, col, ow=5, ink=INK):
        self.line(p1, p2, w + ow * 2, ink)
        self.line(p1, p2, w, col)

    def arc(self, cx, cy, rx, ry, a0, a1, w, col):
        steps = max(8, int(abs(a1 - a0) * max(rx, ry) * S / 3))
        prev = None
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            p = (cx + rx * math.cos(a), cy + ry * math.sin(a))
            if prev is not None:
                self.line(prev, p, w, col)
            prev = p

    def curve(self, pts, w, col):
        """Smooth thick polyline through pts (Catmull-Rom)."""
        ext = [pts[0]] + list(pts) + [pts[-1]]
        prev = None
        for i in range(1, len(ext) - 2):
            p0, p1, p2, p3 = ext[i - 1], ext[i], ext[i + 1], ext[i + 2]
            for j in range(16):
                t = j / 16
                t2, t3 = t * t, t * t * t
                x = 0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t +
                           (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2 +
                           (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3)
                y = 0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t +
                           (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2 +
                           (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3)
                if prev is not None:
                    self.line(prev, (x, y), w, col)
                prev = (x, y)
        self.line(prev, pts[-1], w, col)


def lerp(c1, c2, t):
    return tuple(int(c1[i] + (c2[i] - c1[i]) * t) for i in range(3))


def draw(c):
    # ---- sky -------------------------------------------------------------
    for y in range(0, 760):
        t = y / 760
        col = lerp((13, 20, 58), (52, 96, 128), t ** 1.3)
        c.rect(0, y, W, y, col)
    # stars (deterministic)
    seed = 1234567
    for _ in range(150):
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        x = seed % 1024
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        y = seed % 640
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        r = 1.6 + (seed % 3)
        c.ellipse(x, y, r, r, (255, 250, 220))
    for (x, y) in [(330, 120), (880, 90), (520, 70), (90, 420), (950, 300)]:
        c.line((x - 13, y), (x + 13, y), 4, (255, 244, 190))
        c.line((x, y - 13), (x, y + 13), 4, (255, 244, 190))
        c.ellipse(x, y, 5, 5, (255, 250, 225))

    # sleepy crescent moon, top left (outer arc + inner arc polygon)
    pts = []
    for i in range(37):
        a = math.radians(-60 - 240 * i / 36)
        pts.append((150 + 76 * math.cos(a), 155 + 76 * math.sin(a)))
    for i in range(37):
        a = math.radians(87 + 186 * i / 36)
        pts.append((185 + 66 * math.cos(a), 155 + 66 * math.sin(a)))
    c.poly_o(pts, (255, 226, 140), 6)
    c.arc(104, 142, 15, 11, math.radians(15), math.radians(165), 6, INK)
    c.ellipse(100, 180, 14, 10, PINK)

    # ---- sea -------------------------------------------------------------
    for y in range(735, 1024):
        t = (y - 735) / 289
        c.rect(0, y, W, y, lerp((24, 96, 118), (9, 46, 74), t))
    c.rect(0, 733, W, 737, (90, 160, 175))

    # ---- light beam + glow (behind everything solid) ---------------------
    c.poly([(805, 346), (-30, 578), (-30, 908), (805, 464)], (255, 188, 66),
           alpha=138)
    c.poly([(805, 368), (-30, 656), (-30, 834), (805, 444)], (255, 222, 132),
           alpha=88)
    c.poly([(805, 388), (-30, 716), (-30, 782), (805, 426)], (255, 242, 188),
           alpha=62)
    for r, a in [(86, 18), (62, 30), (42, 46)]:
        c.ellipse(802, 405, r, r * 0.92, GOLD, alpha=a)
    # dust sparkles inside the beam
    for (x, y) in [(300, 640), (430, 600), (210, 740), (540, 560),
                   (360, 760), (620, 500)]:
        c.ellipse(x, y, 6, 6, (255, 246, 200))

    # ---- far sleepy boat --------------------------------------------------
    c.poly_o([(452, 742), (578, 742), (548, 772), (478, 772)], (120, 70, 58), 5)
    c.line((512, 742), (500, 668), 7, INK)
    c.poly_o([(500, 672), (556, 736), (508, 736)], (240, 226, 196), 5)
    c.arc(500, 752, 13, 9, math.radians(15), math.radians(165), 5, CREAM)

    # ---- main sleepy boat -------------------------------------------------
    # drooping sail like a blanket, mast nodding
    c.line_o((282, 822), (248, 606), 11, (110, 70, 44), 4)
    sail = [(248, 612), (330, 668), (402, 756), (300, 788), (262, 730)]
    c.poly_o(sail, CREAM, 6)
    c.poly_o([(318, 690), (362, 700), (352, 742), (312, 732)], TEAL, 4)
    jib = [(244, 626), (168, 716), (140, 790), (252, 786)]
    c.poly_o(jib, (248, 214, 170), 6)
    # hull
    hull = [(98, 806), (452, 806), (408, 896), (150, 896)]
    c.poly_o(hull, (178, 82, 52), 7)
    c.rect(98, 806, 452, 832, RED_D)
    c.line((98, 806), (452, 806), 7, INK)
    c.line((104, 832), (446, 832), 5, INK)
    # sleepy face on the hull
    c.arc(205, 852, 26, 18, math.radians(10), math.radians(170), 8, CREAM)
    c.arc(330, 852, 26, 18, math.radians(10), math.radians(170), 8, CREAM)
    c.arc(268, 872, 16, 12, math.radians(200), math.radians(340), 6, CREAM)
    c.ellipse(158, 874, 17, 11, PINK)
    c.ellipse(378, 874, 17, 11, PINK)
    # bow lantern, lit by the beam
    c.ellipse(446, 782, 30, 30, GOLD, alpha=90)
    c.ellipse_o(446, 782, 15, 18, GOLD, 5)
    c.line((446, 764), (452, 806), 6, INK)
    # sleep bubbles drifting up
    for (x, y, r) in [(150, 748, 13), (118, 700, 19), (80, 642, 26)]:
        c.ellipse(x, y, r, r, (210, 235, 245), alpha=70)
        c.arc(x, y, r, r, math.radians(-60), math.radians(200), 4,
              (220, 242, 250))

    # waves behind island
    for (x, y, r) in [(90, 930, 46), (250, 962, 56), (430, 930, 44),
                      (560, 975, 52), (150, 1000, 60), (380, 1005, 58)]:
        c.arc(x, y, r, r * 0.34, math.radians(180), math.radians(360), 7,
              (86, 168, 184))

    # ---- rock island ------------------------------------------------------
    rock = [(505, 1024), (540, 930), (620, 878), (760, 852), (905, 868),
            (985, 930), (1024, 975), (1024, 1024)]
    c.poly_o(rock, (62, 78, 102), 7)
    c.poly([(620, 878), (760, 852), (730, 950), (600, 985), (560, 930)],
           (80, 98, 124))
    c.poly([(905, 868), (985, 930), (940, 1010), (830, 960), (800, 900)],
           (48, 62, 86))
    for (x, y, r) in [(560, 985, 40), (980, 1000, 46), (760, 1012, 52)]:
        c.arc(x, y, r, r * 0.3, math.radians(180), math.radians(360), 7,
              (190, 228, 235))

    # ---- lighthouse tower (red / cream stripes) ---------------------------
    top_y, bot_y = 492, 918
    bands = 5
    for i in range(bands):
        y0 = top_y + (bot_y - top_y) * i / bands
        y1 = top_y + (bot_y - top_y) * (i + 1) / bands
        def tx(y):
            t = (y - top_y) / (bot_y - top_y)
            return 692 - 48 * t, 878 + 48 * t
        (a0, b0), (a1, b1) = tx(y0), tx(y1)
        c.poly([(a0, y0), (b0, y0), (b1, y1), (a1, y1)],
               RED if i % 2 == 0 else CREAM)
    c.line((692, top_y), (644, bot_y), 8, INK)
    c.line((878, top_y), (926, bot_y), 8, INK)
    c.line((644, bot_y), (926, bot_y), 8, INK)
    for i in range(1, bands):
        y = top_y + (bot_y - top_y) * i / bands
        t = (y - top_y) / (bot_y - top_y)
        c.line((692 - 48 * t, y), (878 + 48 * t, y), 5, INK)
    # warm window + door
    c.poly_o([(758, 700), (758, 632), (785, 606), (812, 632), (812, 700)],
             GOLD, 6)
    c.line((785, 612), (785, 700), 5, INK)
    c.line((758, 656), (812, 656), 5, INK)
    c.poly_o([(740, 918), (740, 826), (785, 792), (830, 826), (830, 918)],
             (22, 92, 96), 7)
    c.ellipse(812, 868, 7, 7, GOLD)

    # ---- balcony platform --------------------------------------------------
    c.poly_o([(468, 478), (952, 478), (952, 514), (468, 514)], (122, 78, 50), 7)
    c.line((468, 496), (952, 496), 4, INK)
    for x in (540, 700, 860):
        c.poly_o([(x, 514), (x + 44, 514), (x + 22, 556)], (96, 60, 40), 5)

    # ---- lamp room ---------------------------------------------------------
    c.poly_o([(728, 478), (728, 348), (876, 348), (876, 478)],
             (255, 214, 110), 8)
    c.ellipse(802, 412, 42, 52, (255, 240, 180))
    c.ellipse_o(802, 412, 20, 30, (255, 252, 230), 4, ink=(214, 150, 50))
    for x in (765, 839):
        c.line((x, 348), (x, 478), 7, INK)
    c.rect(716, 462, 888, 480, RED_D)
    c.line((716, 462), (888, 462), 6, INK)
    # roof
    c.poly_o([(700, 352), (802, 238), (904, 352)], RED, 8)
    c.line((700, 352), (904, 352), 8, INK)
    c.ellipse_o(802, 232, 17, 17, GOLD, 5)
    # ---- the penguin (huge, squeezed on the tiny balcony) ------------------
    # body
    c.ellipse_o(592, 338, 120, 160, PENG, 8)
    # belly
    c.ellipse(582, 408, 80, 102, CREAM)
    # face patch
    c.ellipse(580, 252, 74, 62, CREAM)
    # one eye shut, one eye bravely peeking -- the night-shift gag
    c.arc(546, 240, 19, 14, math.radians(8), math.radians(172), 7, INK)
    c.line((530, 252), (522, 260), 6, INK)
    c.ellipse(614, 248, 15, 16, INK)
    c.ellipse(609, 242, 5, 6, (255, 255, 255))
    c.poly([(592, 226), (636, 226), (636, 244), (592, 244)], CREAM)
    c.arc(614, 240, 21, 13, math.radians(0), math.radians(180), 6, INK)
    # (no brows -- the shut eye, the peek and the yawn say it all)
    # big yawn
    c.ellipse_o(580, 292, 33, 27, (122, 38, 46), 5)
    c.ellipse(580, 306, 20, 12, (240, 120, 130))
    c.poly_o([(546, 272), (614, 272), (580, 252)], ORANGE, 5)
    c.poly_o([(556, 316), (604, 316), (580, 332)], ORANGE, 5)
    c.ellipse(508, 288, 18, 12, PINK)
    c.ellipse(652, 288, 18, 12, PINK)
    # nightcap flopping to the left
    cap = [(656, 214), (638, 156), (562, 118), (472, 116), (420, 140),
           (402, 176), (468, 194), (562, 206)]
    c.poly_o(cap, RED, 7)
    c.poly([(474, 144), (442, 134), (456, 178), (490, 186)], TEAL)
    c.ellipse_o(406, 170, 27, 27, CREAM, 6)
    c.poly_o([(508, 210), (656, 196), (662, 228), (514, 242)], TEAL, 6)
    # scarf
    c.poly_o([(498, 332), (686, 324), (690, 356), (502, 364)], TEAL, 6)
    for x in (545, 600, 650):
        c.line((x, 328), (x + 12, 360), 9, (255, 214, 110))
    tail = [(512, 362), (462, 392), (452, 478), (500, 492), (522, 420)]
    c.poly_o(tail, TEAL, 6)
    c.line((466, 440), (508, 448), 9, (255, 214, 110))
    for x in (462, 482, 500):
        c.line((x, 488), (x - 2, 512), 6, TEAL)
    # left flipper + mug of cocoa
    c.line_o((500, 398), (448, 452), 48, PENG, 6)
    c.arc(478, 472, 26, 30, math.radians(-80), math.radians(90), 10, RED_D)
    c.poly_o([(392, 438), (472, 438), (464, 516), (400, 516)], RED, 7)
    c.ellipse_o(432, 438, 40, 13, (122, 72, 40), 5)
    c.ellipse(432, 436, 16, 6, (255, 240, 220))
    c.ellipse(432, 480, 15, 15, CREAM)
    c.curve([(414, 414), (402, 388), (418, 364), (406, 340)], 7,
            (225, 240, 248))
    c.curve([(448, 414), (460, 388), (444, 364), (456, 342)], 7,
            (225, 240, 248))
    # right flipper reaching out to the crank (drawn over the body)
    c.line_o((660, 384), (714, 406), 44, PENG, 6)
    # crank wheel the penguin turns to keep the lamp lit
    c.arc(716, 408, 27, 27, 0, math.radians(360), 9, (150, 96, 52))
    for a in (0, 60, 120):
        r = math.radians(a)
        c.line((716 - 24 * math.cos(r), 408 - 24 * math.sin(r)),
               (716 + 24 * math.cos(r), 408 + 24 * math.sin(r)), 7,
               (150, 96, 52))
    c.ellipse_o(716, 408, 10, 10, GOLD, 4)

    # feet on the balcony
    c.ellipse_o(532, 492, 40, 17, ORANGE, 6)
    c.ellipse_o(652, 492, 40, 17, ORANGE, 6)

    # foreground wave sparkles
    for (x, y) in [(120, 958), (330, 922), (480, 968), (660, 1000)]:
        c.line((x - 26, y), (x + 26, y), 6, (150, 210, 220))


def downscale(px):
    out = bytearray(W * H * 3)
    stride = CW * 3
    for y in range(H):
        r0 = (2 * y) * stride
        r1 = r0 + stride
        o = y * W * 3
        for x in range(W):
            i0 = r0 + x * 6
            i1 = r1 + x * 6
            out[o] = (px[i0] + px[i0 + 3] + px[i1] + px[i1 + 3]) >> 2
            out[o + 1] = (px[i0 + 1] + px[i0 + 4] + px[i1 + 1] +
                          px[i1 + 4]) >> 2
            out[o + 2] = (px[i0 + 2] + px[i0 + 5] + px[i1 + 2] +
                          px[i1 + 5]) >> 2
            o += 3
    return out


def write_png(path, rgb):
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        raw += rgb[y * W * 3:(y + 1) * W * 3]

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n" +
           chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)) +
           chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
           chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)


def main():
    c = Canvas()
    draw(c)
    rgb = downscale(c.px)
    try:
        os.makedirs("/output", exist_ok=True)
        write_png("/output/entry.png", rgb)
    except OSError:
        write_png("entry.png", rgb)


if __name__ == "__main__":
    main()
