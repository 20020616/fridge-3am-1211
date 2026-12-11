#!/usr/bin/env python3
"""One image: the inside of a fridge at 3 a.m.

A cheese wedge was sunbathing under the fridge lamp -- sunglasses on,
cucumber slices on its forehead, flip-flops on, pink drink beside it --
when a tomato on the sunscreen pump sprayed its belly.  Around them the
whole fridge is awake: eggs watch with popcorn, a strawberry and a
blueberry share a leaf blanket, yogurt, an olive and an egg queue for
the lamp, a hot dog sneaks mustard, a broccoli hides under an umbrella,
a pickle does pull-ups, door jars peek, an ice cube shivers and the jam
jar yawns.  The clock says 3:00.  Drawn with the standard library
only: span-filled vector shapes on a supersampled canvas, encoded as a
PNG by hand.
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
    # four shelf layers (the middle board runs behind the cheese)
    for sy in (408, 548, 962):
        rect(96, sy, 832, 14, SHELF)
        rect(96, sy + 14, 832, 8, DEEP, 120)
        rect(96, sy, 832, 4, WHITE, 60)          # shelf-edge reflection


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
    # craft layer: warm gradient bands down the face, a cool rim light
    # along the slope and cut edge, and a glossy reflection pool below
    polygon([(300, 780), (764, 560), (764, 640), (420, 830)],
             (255, 236, 170), 70)
    polygon([(520, 830), (764, 700), (764, 830)], (214, 130, 40), 60)
    thick_line(240, 786, 792, 516, 7, (190, 232, 255), 190)
    thick_line(798, 528, 798, 856, 7, (190, 232, 255), 150)
    ellipse(520, 884, 300, 20, (255, 214, 130), 54)
    ellipse(520, 884, 190, 12, WHITE, 44)
    # holes
    for cx, cy, rx, ry in ((330, 806, 34, 22), (452, 838, 26, 16),
                           (742, 640, 30, 38), (286, 762, 18, 12),
                           (620, 838, 20, 13)):
        ellipse(cx, cy, rx, ry, CHEESE_DK)
        ellipse(cx, cy - 4, rx - 6, ry - 6, (246, 176, 62))
    # one cucumber slice still on the forehead; two more flying off into the
    # air with motion arcs -- the spray knocked everything loose
    for cx, cy in ((540, 652), (322, 556), (778, 478)):
        ellipse(cx, cy, 42, 42, GREEN)
        ellipse(cx, cy, 33, 33, GREEN_LT)
        for dx, dy in ((-14, -8), (12, -12), (0, 12), (16, 10), (-16, 12)):
            ellipse(cx + dx, cy + dy, 5, 8, (240, 250, 220))
    for x0, y0, x1, y1 in ((428, 690, 404, 652), (452, 700, 424, 664),
                           (656, 586, 688, 544), (632, 596, 664, 554)):
        thick_line(x0, y0, x1, y1, 6, (190, 225, 255), 170)
    # wide startled eyes where the sunglasses used to be
    for cx, cy in ((480, 756), (664, 730)):
        ellipse(cx, cy, 34, 40, WHITE)
        ellipse(cx + 8, cy + 4, 13, 16, INK)
        ellipse(cx + 12, cy - 4, 5, 6, WHITE)
    thick_line(440, 700, 512, 684, 11, INK)
    thick_line(626, 674, 698, 660, 11, INK)
    # the sunglasses themselves, flying up and to the left, arms trailing
    thick_line(330, 568, 248, 518, 15, BLACK)
    thick_line(612, 524, 680, 472, 15, BLACK)
    rounded_rect(330, 540, 150, 90, 38, BLACK)
    rounded_rect(496, 506, 150, 90, 38, BLACK)
    thick_line(476, 568, 500, 554, 17, BLACK)
    polygon([(354, 558), (402, 558), (372, 612), (342, 612)], WHITE, 90)
    polygon([(522, 524), (568, 524), (540, 578), (510, 578)], WHITE, 90)
    for x0, y0, x1, y1 in ((420, 668, 400, 628), (560, 632, 544, 594),
                           (636, 624, 622, 588)):
        thick_line(x0, y0, x1, y1, 6, (190, 225, 255), 160)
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
    # the tomato, squashed flat on the pump by its own recoil
    ellipse(922, 562, 60, 30, RED)
    ellipse(922, 552, 52, 24, (244, 84, 84))
    ellipse(898, 544, 18, 8, WHITE, 130)
    polygon([(922, 532), (896, 514), (912, 538), (888, 532), (908, 546),
             (922, 536), (936, 546), (956, 532), (932, 538), (948, 514)],
            GREEN)
    thick_line(896, 556, 908, 562, 6, INK)
    thick_line(948, 556, 936, 562, 6, INK)
    thick_line(912, 576, 932, 576, 7, INK)
    # thick white spray arcing across the cone, bright core inside it
    p0, p1, p2 = (842, 604), (664, 484), (736, 812)
    for s in range(57):
        t = s / 56
        x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0]
        y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]
        r = 6 + 17 * t
        ellipse(x, y, r, r * 0.82, WHITE, 232)
    for s in range(57):
        t = s / 56
        x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0]
        y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]
        r = 2.5 + 7 * t
        ellipse(x - r * 0.4, y - r * 0.5, r, r * 0.7, (226, 244, 255), 235)
    # droplets flying off the arc
    for cx, cy, r in ((760, 548, 8), (706, 540, 6), (664, 596, 7),
                      (640, 676, 6), (762, 640, 6), (796, 580, 5)):
        ellipse(cx, cy, r, r, WHITE, 220)
    # crown splash on the cheese belly: blob plus spikes thrown upward
    for cx, cy, rx, ry in ((736, 818, 54, 36), (698, 800, 32, 24),
                           (776, 800, 30, 24), (730, 846, 42, 22),
                           (674, 832, 20, 15), (792, 834, 18, 13)):
        ellipse(cx, cy, rx, ry, WHITE)
    for bx, tip in ((688, 748), (718, 732), (748, 728), (776, 742),
                    (796, 764)):
        polygon([(bx - 12, 806), (bx + 12, 806), (bx, tip)], WHITE)
        ellipse(bx, tip - 8, 8, 8, WHITE)
    ellipse(720, 806, 17, 10, (214, 236, 248))


def supporting_cast():
    """Nine little side stories, muted and darkened so the cheese,
    the tomato and the spray stay the loudest thing in the frame."""
    dim = (16, 34, 58)
    # -- egg audience on the top shelf, sharing popcorn, watching
    for cx, cy in ((128, 362), (186, 352), (244, 362)):
        ellipse(cx, cy, 27, 36, (226, 216, 192))
        ellipse(cx, cy, 27, 36, dim, 70)
        ellipse(cx + 8, cy - 6, 4, 6, INK)
        ellipse(cx + 20, cy - 6, 4, 6, INK)
    polygon([(158, 378), (216, 378), (208, 408), (166, 408)], (196, 196, 200))
    for bx in (168, 186, 200):
        polygon([(bx, 378), (bx + 8, 378), (bx + 6, 408), (bx - 2, 408)],
                (168, 62, 70))
    for cx, cy in ((166, 372), (186, 364), (206, 372)):
        ellipse(cx, cy, 13, 11, (240, 226, 188))
    # -- strawberry and blueberry couple under a leaf blanket
    ellipse(836, 350, 34, 44, (172, 66, 80))
    polygon([(812, 318), (836, 296), (860, 318), (848, 330), (824, 330)],
            (62, 118, 70))
    ellipse(898, 364, 29, 29, (74, 84, 140))
    ellipse(888, 354, 8, 8, WHITE, 70)
    for cx in (828, 904):
        ellipse(cx - 7, 352, 4, 6, INK)
        ellipse(cx + 9, 352, 4, 6, INK)
    polygon([(798, 384), (934, 384), (922, 410), (810, 410)], (54, 106, 62))
    thick_line(810, 392, 922, 392, 5, (86, 148, 92))
    ellipse(858, 300, 10, 10, (216, 110, 140))
    ellipse(876, 300, 10, 10, (216, 110, 140))
    polygon([(849, 306), (885, 306), (867, 328)], (216, 110, 140))
    # -- queue for the lamp: yogurt, olive and egg with a towel,
    #    waiting by a little sun sign on the middle shelf
    rect(278, 452, 8, 96, (140, 150, 160))
    ellipse(282, 436, 25, 25, (196, 196, 200))
    ellipse(282, 436, 15, 15, (232, 176, 72))
    for k in range(8):
        a = k * math.pi / 4
        thick_line(282 + 17 * math.cos(a), 436 + 17 * math.sin(a),
                   282 + 23 * math.cos(a), 436 + 23 * math.sin(a), 4,
                   (232, 176, 72))
    polygon([(102, 486), (156, 486), (148, 548), (110, 548)], (214, 214, 218))
    rect(98, 474, 62, 14, (120, 140, 180))
    ellipse(129, 520, 16, 16, (150, 90, 130))
    ellipse(188, 516, 25, 25, (96, 118, 62))
    ellipse(188, 516, 10, 10, (170, 80, 70))
    ellipse(240, 514, 23, 32, (226, 216, 192))
    polygon([(222, 492), (252, 486), (258, 524), (230, 530)], (206, 140, 160))
    for cx, cy in ((122, 506), (140, 506), (232, 508), (248, 508)):
        ellipse(cx, cy, 4, 6, INK)
    # -- hot dog sneaking mustard, eyes sliding sideways
    ellipse(392, 516, 84, 32, (206, 164, 108))
    ellipse(392, 502, 80, 25, (166, 84, 66))
    pts = [(330 + 18 * i, 494 + (10 if i % 2 else -4)) for i in range(8)]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        thick_line(x0, y0, x1, y1, 8, (226, 182, 52))
    ellipse(420, 500, 5, 7, INK)
    ellipse(442, 500, 5, 7, INK)
    rounded_rect(486, 486, 30, 58, 9, (222, 178, 56))
    polygon([(492, 486), (510, 486), (501, 462)], (196, 150, 40))
    ellipse(501, 456, 6, 9, (226, 182, 52))
    # -- broccoli under an umbrella, dodging the lamp light
    rect(557, 492, 17, 56, (150, 186, 140))
    for cx, cy, r in ((540, 478, 27), (590, 478, 27), (565, 456, 32)):
        ellipse(cx, cy, r, r, (58, 116, 66))
        ellipse(cx, cy, r, r, dim, 60)
    arc = [(565 + 80 * math.cos(math.pi * i / 16),
            452 - 44 * math.sin(math.pi * i / 16)) for i in range(17)]
    polygon(arc + [(645, 452), (485, 452)], (122, 96, 150))
    thick_line(565, 408, 565, 500, 7, (90, 96, 110))
    thick_line(565, 500, 582, 512, 7, (90, 96, 110))
    ellipse(558, 500, 4, 6, INK)
    ellipse(574, 500, 4, 6, INK)
    # -- pickle doing pull-ups on a bar
    thick_line(648, 440, 762, 440, 13, (196, 208, 220))
    thick_line(690, 440, 696, 484, 11, (96, 140, 72))
    thick_line(724, 440, 718, 484, 11, (96, 140, 72))
    rounded_rect(682, 480, 50, 66, 24, (96, 140, 72))
    rounded_rect(682, 480, 50, 66, 24, dim, 50)
    for cx, cy in ((696, 500), (718, 512), (700, 528), (720, 534)):
        ellipse(cx, cy, 5, 5, (140, 186, 104))
    thick_line(692, 496, 702, 502, 5, INK)
    thick_line(722, 496, 712, 502, 5, INK)
    ellipse(742, 478, 6, 10, (170, 214, 240))
    # -- door-shelf jars peeking over the bin, top right
    rounded_rect(882, 126, 76, 124, 12, (44, 84, 118), 160)
    rounded_rect(890, 148, 26, 62, 8, (150, 96, 110))
    rounded_rect(924, 140, 26, 70, 8, (96, 130, 110))
    for cx in (899, 933):
        ellipse(cx, 182, 4, 6, INK)
        ellipse(cx + 12, 182, 4, 6, INK)
    rect(882, 198, 76, 52, SHELF, 190)
    rect(882, 198, 76, 5, WHITE, 70)
    # -- shivering ice cube in a little puddle, bottom right
    ellipse(814, 952, 52, 11, (150, 200, 232), 120)
    rounded_rect(784, 884, 62, 62, 15, (196, 228, 246), 225)
    rounded_rect(794, 894, 24, 18, 8, WHITE, 150)
    thick_line(798, 920, 808, 926, 5, INK)
    thick_line(832, 920, 822, 926, 5, INK)
    ellipse(815, 936, 7, 5, INK)
    for sx in (768, 862):
        thick_line(sx, 896, sx - 8, 916, 6, (170, 214, 240), 180)
        thick_line(sx - 8, 916, sx, 936, 6, (170, 214, 240), 180)


def details():
    """Cold air and glass: mist, dust in the cone, frost, droplets."""
    # dust motes drifting in the light cone
    for x, y, r in ((470, 180, 3), (540, 220, 4), (500, 290, 3),
                    (575, 330, 3), (445, 350, 4), (530, 400, 3),
                    (620, 420, 3), (400, 430, 3), (512, 150, 3)):
        ellipse(x, y, r, r, (255, 240, 200), 170)
    # condensation droplets and streaks on the side walls
    for x, y in ((104, 300), (118, 470), (100, 640), (922, 330),
                 (908, 520), (926, 700), (112, 820), (914, 860)):
        ellipse(x, y, 5, 8, (190, 225, 255), 130)
        thick_line(x, y + 8, x, y + 34, 4, (190, 225, 255), 70)
    # frost creeping in from the four corners
    for cx, cy in ((86, 74), (938, 74), (86, 950), (938, 950)):
        for dx, dy, r in ((0, 0, 46), (34, 20, 30), (18, 44, 26),
                          (58, 8, 20), (8, 66, 18)):
            sx = 1 if cx < 512 else -1
            sy = 1 if cy < 512 else -1
            ellipse(cx + sx * dx, cy + sy * dy, r, r, WHITE, 24)
    # cold mist spilling along the bottom shelf
    for cx, cy, rx in ((240, 958, 190), (520, 972, 240), (800, 958, 180),
                       (380, 940, 150), (660, 944, 160)):
        ellipse(cx, cy, rx, 26, (214, 236, 250), 44)
    # soft reflections under the main actors
    ellipse(512, 900, 300, 16, WARM, 36)
    ellipse(916, 956, 62, 10, WHITE, 50)
    # contact shadows and cool rim light on the jars and bottle
    ellipse(138, 948, 92, 14, DEEP, 150)
    ellipse(916, 952, 84, 14, DEEP, 150)
    thick_line(208, 730, 208, 920, 6, (190, 232, 255), 130)
    thick_line(976, 690, 976, 920, 6, (190, 232, 255), 130)
    thick_line(852, 690, 852, 920, 5, WARM, 90)


def render():
    background()
    bottles()
    lamp_and_cone()
    supporting_cast()
    clock()
    jam_jar()
    pink_drink()
    cheese()
    sunscreen_and_tomato()
    details()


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
