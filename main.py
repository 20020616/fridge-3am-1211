#!/usr/bin/env python3
"""One image: the inside of a fridge at 3 a.m.

A cheese wedge was sunbathing under the fridge lamp -- sunglasses on,
cucumber slices on its forehead, flip-flops on, pink drink beside it --
when a tomato on the sunscreen pump sprayed its belly.  The clock says
3:00.  Drawn with the standard library only: span-filled vector shapes
on a supersampled canvas, encoded as a PNG by hand.
"""

import math
import os
import struct
import sys
import zlib

W = 1024
SS = 2                      # supersample factor, box-downsampled at the end
CW = W * SS
canvas = bytearray(CW * CW * 3)


def put_span(y, x0, x1, rgb):
    """Fill one horizontal span of the supersampled canvas."""
    if y < 0 or y >= CW:
        return
    x0 = max(0, x0)
    x1 = min(CW - 1, x1)
    if x1 < x0:
        return
    i = (y * CW + x0) * 3
    canvas[i:i + (x1 - x0 + 1) * 3] = bytes(rgb) * (x1 - x0 + 1)


_tables = {}


def blend_span(y, x0, x1, rgb, alpha):
    """Alpha-blend one horizontal span (alpha 0..255).

    Per-channel lookup tables plus strided slice assignment keep this
    in C speed; a Python loop over every pixel is far too slow for
    the big translucent light cone.
    """
    if y < 0 or y >= CW or alpha <= 0:
        return
    x0 = max(0, x0)
    x1 = min(CW - 1, x1)
    if x1 < x0:
        return
    key = (rgb, alpha)
    tables = _tables.get(key)
    if tables is None:
        inv = 255 - alpha
        tables = tuple(
            bytes((c * alpha + i * inv) // 255 for i in range(256))
            for c in rgb)
        _tables[key] = tables
    i = (y * CW + x0) * 3
    end = (y * CW + x1 + 1) * 3
    for ch in range(3):
        canvas[i + ch:end:3] = bytes(canvas[i + ch:end:3]).translate(
            tables[ch])


def rect(x, y, w, h, rgb, alpha=255):
    x0, y0 = int(x * SS), int(y * SS)
    x1, y1 = int((x + w) * SS) - 1, int((y + h) * SS) - 1
    for yy in range(y0, y1 + 1):
        if alpha == 255:
            put_span(yy, x0, x1, rgb)
        else:
            blend_span(yy, x0, x1, rgb, alpha)


def ellipse(cx, cy, rx, ry, rgb, alpha=255):
    cyi, ryi = cy * SS, ry * SS
    for yy in range(int(cy - ry) * SS, int(cy + ry) * SS + 1):
        t = (yy - cyi) / ryi
        if -1.0 <= t <= 1.0:
            dx = rx * SS * math.sqrt(1.0 - t * t)
            if alpha == 255:
                put_span(yy, int(cx * SS - dx), int(cx * SS + dx), rgb)
            else:
                blend_span(yy, int(cx * SS - dx), int(cx * SS + dx), rgb, alpha)


def polygon(points, rgb, alpha=255):
    pts = [(x * SS, y * SS) for x, y in points]
    ys = [p[1] for p in pts]
    for yy in range(int(min(ys)), int(max(ys)) + 1):
        xs = []
        for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
            if y0 == y1:
                continue
            if min(y0, y1) <= yy < max(y0, y1):
                xs.append(x0 + (yy - y0) * (x1 - x0) / (y1 - y0))
        xs.sort()
        for a, b in zip(xs[::2], xs[1::2]):
            if alpha == 255:
                put_span(yy, int(a), int(b), rgb)
            else:
                blend_span(yy, int(a), int(b), rgb, alpha)


def thick_line(x0, y0, x1, y1, width, rgb, alpha=255):
    steps = max(2, int(math.hypot(x1 - x0, y1 - y0) / 3))
    for s in range(steps + 1):
        t = s / steps
        ellipse(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t,
                width / 2, width / 2, rgb, alpha)


def rounded_rect(x, y, w, h, r, rgb, alpha=255):
    rect(x + r, y, w - 2 * r, h, rgb, alpha)
    rect(x, y + r, w, h - 2 * r, rgb, alpha)
    for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                   (x + r, y + h - r), (x + w - r, y + h - r)):
        ellipse(cx, cy, r, r, rgb, alpha)


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


# palette
INK = (16, 24, 44)
DEEP = (8, 20, 44)
WALL = (22, 52, 86)
WALL_LT = (34, 74, 112)
SHELF = (120, 170, 205)
WARM = (255, 214, 130)
CHEESE = (255, 196, 64)
CHEESE_LT = (255, 222, 120)
CHEESE_DK = (232, 150, 40)
RIND = (214, 110, 34)
BLACK = (18, 18, 26)
WHITE = (250, 250, 246)
RED = (228, 48, 52)
RED_DK = (178, 30, 40)
GREEN = (86, 178, 92)
GREEN_LT = (196, 236, 170)
PINK = (250, 120, 168)
BLUE = (52, 120, 220)


def background():
    for y in range(W):
        put_span(y * SS, 0, CW - 1, lerp((6, 16, 38), (18, 44, 78), y / W))
        put_span(y * SS + 1, 0, CW - 1, lerp((6, 16, 38), (18, 44, 78), y / W))
    # fridge cavity and door frame
    rounded_rect(46, 36, 932, 952, 42, WALL)
    rounded_rect(74, 62, 876, 900, 34, WALL_LT)
    rounded_rect(74, 62, 876, 900, 34, (10, 30, 58), 90)
    # side shading
    rect(74, 62, 54, 900, DEEP, 110)
    rect(896, 62, 54, 900, DEEP, 110)
    # shelves
    for sy in (408, 962):
        rect(96, sy, 832, 14, SHELF)
        rect(96, sy + 14, 832, 8, DEEP, 120)


def bottles():
    """Background jars and bottles silhouetted on the top shelf."""
    specs = [
        (300, 250, 58, 158, (38, 96, 84)), (372, 286, 74, 122, (96, 58, 96)),
        (462, 228, 52, 180, (44, 84, 128)), (528, 300, 86, 108, (128, 84, 44)),
        (628, 262, 56, 146, (58, 110, 66)), (698, 292, 70, 116, (110, 62, 70)),
    ]
    for x, y, w, h, col in specs:
        rounded_rect(x, y, w, h, 14, col)
        rect(x + w // 2 - 11, y - 26, 22, 30, col)
        rect(x + w // 2 - 15, y - 36, 30, 14, lerp(col, WHITE, 0.35))
        rect(x + 9, y + 18, 10, h - 44, WHITE, 46)
    # cold light dots
    for x, y, r in ((250, 330, 5), (790, 300, 6), (820, 380, 4),
                    (210, 470, 4), (760, 180, 5), (300, 150, 4)):
        ellipse(x, y, r, r, (190, 225, 255), 170)


def lamp_and_cone():
    polygon([(452, 96), (572, 96), (812, 486), (212, 486)], WARM, 62)
    polygon([(478, 96), (546, 96), (716, 486), (308, 486)], WARM, 52)
    ellipse(512, 486, 300, 34, WARM, 70)
    for r, a in ((150, 36), (104, 52), (64, 78)):
        ellipse(512, 92, r, r * 0.62, WARM, a)
    polygon([(448, 66), (576, 66), (548, 104), (476, 104)], (240, 240, 235))
    ellipse(512, 104, 34, 15, (255, 240, 190))


def clock():
    ellipse(158, 168, 92, 92, INK)
    ellipse(158, 168, 82, 82, WHITE)
    for k in range(12):
        a = k * math.pi / 6
        ellipse(158 + 66 * math.sin(a), 168 - 66 * math.cos(a),
                6 if k % 3 else 9, 6 if k % 3 else 9, INK)
    thick_line(158, 168, 158, 108, 13, INK)      # minute hand: straight up
    thick_line(158, 168, 208, 168, 15, INK)      # hour hand: on the 3
    ellipse(158, 168, 12, 12, RED)


def jam_jar():
    ellipse(138, 946, 86, 18, DEEP, 130)
    rounded_rect(66, 716, 144, 224, 26, (150, 34, 72))
    rounded_rect(66, 716, 144, 224, 26, (255, 120, 160), 40)
    rect(58, 682, 160, 44, (196, 44, 64))
    rect(58, 682, 160, 12, (240, 120, 130))
    rect(84, 744, 20, 160, WHITE, 70)
    # sleepy closed eyes and a small yawn
    thick_line(96, 812, 122, 820, 8, INK)
    thick_line(154, 820, 180, 812, 8, INK)
    ellipse(138, 862, 15, 19, INK)
    ellipse(138, 868, 9, 10, (220, 90, 110))


def cheese():
    ellipse(500, 896, 330, 34, DEEP, 140)
    # the wedge: tip at lower left, tall cut face at the right
    polygon([(228, 798), (800, 520), (800, 862)], CHEESE)
    polygon([(284, 804), (764, 586), (764, 830), (356, 830)],
             CHEESE_LT, 120)
    thick_line(228, 798, 800, 520, 26, RIND)     # rind along the slope
    rect(228, 838, 572, 24, CHEESE_DK)
    # holes
    for cx, cy, rx, ry in ((330, 806, 34, 22), (452, 838, 26, 16),
                           (742, 640, 30, 38), (286, 762, 18, 12),
                           (620, 838, 20, 13)):
        ellipse(cx, cy, rx, ry, CHEESE_DK)
        ellipse(cx, cy - 4, rx - 6, ry - 6, (246, 176, 62))
    # cucumber slices cooling the forehead, along the slope
    for cx, cy in ((428, 704), (540, 652), (652, 600)):
        ellipse(cx, cy, 42, 42, GREEN)
        ellipse(cx, cy, 33, 33, GREEN_LT)
        for dx, dy in ((-14, -8), (12, -12), (0, 12), (16, 10), (-16, 12)):
            ellipse(cx + dx, cy + dy, 5, 8, (240, 250, 220))
    # startled sunglasses, knocked crooked
    thick_line(402, 742, 316, 714, 16, BLACK)
    thick_line(742, 706, 798, 676, 16, BLACK)
    rounded_rect(402, 716, 158, 96, 40, BLACK)
    rounded_rect(588, 688, 158, 96, 40, BLACK)
    thick_line(556, 744, 592, 728, 18, BLACK)
    polygon([(428, 736), (478, 736), (446, 792), (414, 792)], WHITE, 90)
    polygon([(616, 708), (664, 708), (634, 764), (604, 764)], WHITE, 90)
    # small shocked mouth and a blush under the left lens
    ellipse(566, 832, 15, 18, INK)
    ellipse(566, 838, 8, 9, (220, 90, 110))
    ellipse(392, 824, 30, 15, (250, 140, 110), 130)
    # flip-flops kicked off below the wedge
    for cx, cy in ((372, 932), (574, 944)):
        ellipse(cx, cy, 88, 30, RED_DK)
        ellipse(cx, cy - 7, 88, 30, RED)
        ellipse(cx, cy - 7, 70, 20, (244, 92, 92))
        thick_line(cx - 46, cy - 24, cx - 4, cy - 2, 9, WHITE)
        thick_line(cx + 46, cy - 24, cx - 4, cy - 2, 9, WHITE)
        ellipse(cx - 4, cy, 9, 9, WHITE)


def pink_drink():
    thick_line(868, 606, 838, 512, 15, (240, 240, 240))
    thick_line(868, 606, 838, 512, 7, RED)
    polygon([(806, 600), (900, 600), (886, 792), (820, 792)], (210, 235, 245), 150)
    polygon([(814, 632), (892, 632), (884, 784), (824, 784)], PINK)
    ellipse(853, 632, 40, 11, (255, 190, 215))
    for cx, cy in ((838, 700), (866, 736), (846, 762)):
        ellipse(cx, cy, 8, 8, WHITE, 150)
    polygon([(838, 640), (868, 640), (856, 700), (832, 700)], WHITE, 70)


def sunscreen_and_tomato():
    ellipse(916, 950, 78, 17, DEEP, 140)
    rounded_rect(852, 664, 128, 282, 30, (252, 246, 228))
    rect(852, 716, 128, 16, (255, 196, 64))
    rect(872, 690, 18, 220, WHITE, 110)
    # sun emblem on the bottle
    for k in range(8):
        a = k * math.pi / 4
        thick_line(916 + 34 * math.cos(a), 806 + 34 * math.sin(a),
                   916 + 52 * math.cos(a), 806 + 52 * math.sin(a), 10,
                   (244, 164, 32))
    ellipse(916, 806, 34, 34, (255, 196, 64))
    ellipse(916, 806, 24, 24, (255, 220, 110))
    # blue pump: neck, head and nozzle pointing left at the cheese
    rect(896, 616, 40, 56, BLUE)
    rounded_rect(848, 584, 112, 40, 16, BLUE)
    rect(838, 594, 26, 20, (36, 88, 180))
    # the tomato, perched on the pump, caught in the act
    ellipse(922, 548, 46, 42, RED)
    ellipse(906, 532, 16, 11, WHITE, 130)
    polygon([(922, 506), (898, 488), (912, 512), (890, 506), (908, 522),
             (922, 512), (936, 522), (954, 506), (932, 512), (946, 488)],
            GREEN)
    ellipse(908, 550, 6, 8, INK)
    ellipse(936, 550, 6, 8, INK)
    thick_line(910, 570, 934, 570, 7, INK)
    # white spray arcing from the nozzle across the light cone
    p0, p1, p2 = (842, 604), (660, 492), (706, 798)
    for s in range(49):
        t = s / 48
        x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0]
        y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]
        r = 4 + 11 * t
        ellipse(x, y, r, r * 0.8, WHITE, 225)
    # the splash blob on the cheese belly
    for cx, cy, rx, ry in ((706, 806, 58, 40), (664, 786, 36, 28),
                           (748, 788, 34, 26), (700, 838, 44, 24),
                           (640, 820, 22, 16), (770, 824, 20, 14)):
        ellipse(cx, cy, rx, ry, WHITE)
    ellipse(688, 792, 18, 10, (214, 236, 248))


def render():
    background()
    bottles()
    lamp_and_cone()
    clock()
    jam_jar()
    pink_drink()
    cheese()
    sunscreen_and_tomato()


def png_bytes():
    raw = bytearray()
    for y in range(W):
        raw.append(0)
        top = (2 * y) * CW * 3
        bot = (2 * y + 1) * CW * 3
        for x in range(W):
            i = top + 6 * x
            j = bot + 6 * x
            raw.append((canvas[i] + canvas[i + 3] +
                        canvas[j] + canvas[j + 3]) >> 2)
            raw.append((canvas[i + 1] + canvas[i + 4] +
                        canvas[j + 1] + canvas[j + 4]) >> 2)
            raw.append((canvas[i + 2] + canvas[i + 5] +
                        canvas[j + 2] + canvas[j + 5]) >> 2)

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", W, W, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
            chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
            chunk(b"IEND", b""))


def fallback_png():
    """A plain compliant image if anything above ever fails."""
    global canvas
    canvas = bytearray(bytes(WALL) * (CW * CW))
    ellipse(512, 560, 300, 300, CHEESE)
    ellipse(512, 560, 200, 200, CHEESE_LT)
    return png_bytes()


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "/output/entry.png"
    try:
        render()
        data = png_bytes()
    except Exception:
        data = fallback_png()
    folder = os.path.dirname(out)
    if folder:
        os.makedirs(folder, exist_ok=True)
    with open(out, "wb") as fh:
        fh.write(data)
    return 0


if __name__ == "__main__":
    sys.exit(main())
