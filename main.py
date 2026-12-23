#!/usr/bin/env python3
"""The Cat Clearly Did Not Knock Over That Mug.

Draws one square 1024x1024 picture with the Python standard library only:
a ginger house cat sitting calmly beside a toppled red coffee mug, coffee
spilled across the floorboards, coffee paw prints leading back to the cat's
own stained paw -- while the cat stares wide-eyed off to the side, the very
picture of innocence. Deterministic: same bytes every run.
"""
import math
import os
import struct
import zlib

SS = 2  # supersampling factor for smooth edges


class Canvas:
    def __init__(self, w=1024, h=1024, ss=SS):
        self.w, self.h, self.ss = w, h, ss
        self.W, self.H = w * ss, h * ss
        self.buf = bytearray(self.W * self.H * 3)

    def span(self, y, x0, x1, c):
        if y < 0 or y >= self.H:
            return
        x0 = max(0, int(round(x0)))
        x1 = min(self.W - 1, int(round(x1)))
        if x1 < x0:
            return
        i = (y * self.W + x0) * 3
        self.buf[i:i + (x1 - x0 + 1) * 3] = bytes(c) * (x1 - x0 + 1)

    def rect(self, x, y, w, h, c):
        s = self.ss
        for yy in range(int(y * s), int((y + h) * s)):
            self.span(yy, x * s, (x + w) * s - 1, c)

    def ellipse(self, cx, cy, rx, ry, c, rot=0.0):
        s = self.ss
        if rot == 0.0:
            cx, cy, rx, ry = cx * s, cy * s, rx * s, ry * s
            for yy in range(int(cy - ry), int(cy + ry) + 1):
                t = (yy - cy) / ry
                if abs(t) > 1:
                    continue
                dx = rx * math.sqrt(1 - t * t)
                self.span(yy, cx - dx, cx + dx, c)
        else:
            pts = [(cx + rx * math.cos(a) * math.cos(rot) - ry * math.sin(a) * math.sin(rot),
                    cy + rx * math.cos(a) * math.sin(rot) + ry * math.sin(a) * math.cos(rot))
                   for a in (i * math.pi / 90 for i in range(180))]
            self.polygon(pts, c)

    def polygon(self, pts, c):
        s = self.ss
        P = [(x * s, y * s) for x, y in pts]
        ys = [p[1] for p in P]
        n = len(P)
        for yy in range(int(min(ys)), int(max(ys)) + 1):
            xs = []
            for i in range(n):
                x0, y0 = P[i]
                x1, y1 = P[(i + 1) % n]
                if (y0 <= yy < y1) or (y1 <= yy < y0):
                    xs.append(x0 + (yy - y0) * (x1 - x0) / (y1 - y0))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.span(yy, xs[i], xs[i + 1], c)

    def circle(self, cx, cy, r, c):
        self.ellipse(cx, cy, r, r, c)

    def thick_line(self, pts, width, c):
        r = width / 2
        for x, y in pts:
            self.circle(x, y, r, c)

    def line(self, x0, y0, x1, y1, width, c):
        d = math.hypot(x1 - x0, y1 - y0)
        n = max(2, int(d / 2))
        self.thick_line([(x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n)
                         for i in range(n + 1)], width, c)

    def bezier(self, p0, p1, p2, p3, n=60):
        pts = []
        for i in range(n + 1):
            t = i / n
            u = 1 - t
            pts.append((u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0],
                        u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1]))
        return pts

    def blob(self, cx, cy, rx, ry, wobbles, c, phase=0.0):
        pts = []
        for i in range(90):
            a = i / 90 * 2 * math.pi
            f = 1.0
            for k, amp in wobbles:
                f += amp * math.sin(k * a + phase)
            pts.append((cx + rx * f * math.cos(a), cy + ry * f * math.sin(a)))
        self.polygon(pts, c)

    def save(self, path):
        s, wd, hd = self.ss, self.w, self.h
        out = bytearray(wd * hd * 3)
        src, sw = self.buf, self.W
        for y in range(hd):
            for x in range(wd):
                r = g = b = 0
                for dy in range(s):
                    base = ((y * s + dy) * sw + x * s) * 3
                    for dx in range(s):
                        i = base + dx * 3
                        r += src[i]
                        g += src[i + 1]
                        b += src[i + 2]
                o = (y * wd + x) * 3
                n = s * s
                out[o] = r // n
                out[o + 1] = g // n
                out[o + 2] = b // n
        raw = b"".join(b"\x00" + bytes(out[y * wd * 3:(y + 1) * wd * 3]) for y in range(hd))

        def chunk(t, d):
            return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)

        png = (b"\x89PNG\r\n\x1a\n"
               + chunk(b"IHDR", struct.pack(">IIBBBBB", wd, hd, 8, 2, 0, 0, 0))
               + chunk(b"IDAT", zlib.compress(raw, 9))
               + chunk(b"IEND", b""))
        with open(path, "wb") as f:
            f.write(png)


def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


# palette
WALL_TOP = (250, 232, 204)
WALL_BOT = (243, 214, 178)
TABLE = (196, 142, 96)
TABLE_DARK = (166, 114, 72)
FUR = (242, 158, 76)
FUR_DARK = (204, 112, 48)
CREAM = (255, 241, 220)
IRIS = (216, 138, 44)
MUG = (214, 62, 58)
MUG_DARK = (150, 36, 36)
COFFEE = (92, 54, 32)
COFFEE_D = (66, 36, 20)
COFFEE_L = (140, 92, 56)


def draw_cat(cv, cx, base):
    s = 1.0
    # tail rising behind the left side, tip curled, striped
    tail = cv.bezier((cx - 150, base - 40), (cx - 268, base - 90),
                     (cx - 262, base - 330), (cx - 196, base - 392), 56)
    cv.thick_line(tail, 48, FUR)
    for i in range(14, 48, 11):
        x, y = tail[i]
        x2, y2 = tail[min(i + 3, 56)]
        cv.line(x - 20, y, x2 + 20, y2, 12, FUR_DARK)
    cv.circle(tail[-1][0], tail[-1][1], 24, FUR_DARK)
    cv.circle(tail[-5][0], tail[-5][1], 23, FUR)
    # haunches and body
    cv.ellipse(cx - 138, base - 78, 92, 96, FUR)
    cv.ellipse(cx + 138, base - 78, 92, 96, FUR)
    body = (cv.bezier((cx - 168, base - 30), (cx - 175, base - 300), (cx - 95, base - 430), (cx, base - 438), 40)
            + cv.bezier((cx, base - 438), (cx + 95, base - 430), (cx + 175, base - 300), (cx + 168, base - 30), 40))
    cv.polygon(body, FUR)
    chest = (cv.bezier((cx - 88, base - 16), (cx - 96, base - 230), (cx - 55, base - 360), (cx, base - 366), 36)
             + cv.bezier((cx, base - 366), (cx + 55, base - 360), (cx + 96, base - 230), (cx + 88, base - 16), 36))
    cv.polygon(chest, CREAM)
    # front legs, paws planted neatly together: a very good cat
    for dx in (-56, 56):
        cv.ellipse(cx + dx, base - 102, 34, 108, FUR)
        cv.ellipse(cx + dx, base - 102, 21, 94, mix(FUR, CREAM, 0.30))
        cv.ellipse(cx + dx, base - 8, 47, 25, CREAM)
        for tdx in (-16, 0, 16):
            cv.line(cx + dx + tdx, base - 27, cx + dx + tdx, base - 9, 4.5, mix(CREAM, FUR_DARK, 0.55))
    # coffee stain on the right paw: the evidence
    cv.ellipse(cx + 70, base - 12, 23, 13, (110, 68, 40))
    cv.ellipse(cx + 61, base - 16, 13, 8, COFFEE_L)
    # head
    hy = base - 520
    for side in (-1, 1):
        ex = cx + side * 118
        cv.polygon([(ex - 72, hy - 58), (ex + side * 38, hy - 196), (ex + 78, hy - 40)], FUR)
        cv.polygon([(ex - 46, hy - 60), (ex + side * 34, hy - 172), (ex + 54, hy - 46)], (244, 172, 168))
        cv.polygon([(ex - 28, hy - 66), (ex + side * 28, hy - 140), (ex + 36, hy - 54)], (250, 198, 192))
    cv.ellipse(cx, hy, 196, 168, FUR)
    cv.ellipse(cx - 168, hy + 62, 62, 74, FUR)
    cv.ellipse(cx + 168, hy + 62, 62, 74, FUR)
    for dx, ln in ((-52, 52), (0, 66), (52, 52)):
        cv.line(cx + dx, hy - 158, cx + dx * 0.92, hy - (158 - ln), 15, FUR_DARK)
    for side in (-1, 1):
        for dy in (-6, 34):
            cv.line(cx + side * 186, hy + dy, cx + side * 140, hy + dy + 12, 12, FUR_DARK)
    cv.ellipse(cx, hy + 92, 104, 72, CREAM)
    cv.ellipse(cx - 52, hy + 78, 56, 48, CREAM)
    cv.ellipse(cx + 52, hy + 78, 56, 48, CREAM)
    cv.ellipse(cx - 138, hy + 72, 34, 20, mix(FUR, (246, 150, 140), 0.55))
    cv.ellipse(cx + 138, hy + 72, 34, 20, mix(FUR, (246, 150, 140), 0.55))
    # huge wide eyes, glancing away from the scene of the crime
    eye_r = 36
    for side in (-1, 1):
        ex, ey = cx + side * 82, hy - 18
        cv.ellipse(ex, ey, eye_r * 1.18, eye_r * 1.34, (255, 252, 246))
        ix, iy = ex - 17, ey - 7
        cv.circle(ix, iy, eye_r * 0.78, IRIS)
        cv.ellipse(ix, iy, eye_r * 0.34, eye_r * 0.52, (28, 20, 18))
        cv.circle(ix - eye_r * 0.30, iy - eye_r * 0.34, eye_r * 0.24, (255, 255, 255))
        cv.circle(ix + eye_r * 0.28, iy + eye_r * 0.30, eye_r * 0.12, (255, 255, 255))
        brow = [(ex + eye_r * 1.25 * math.cos(a), ey - eye_r * 1.05 + eye_r * 0.55 * math.sin(a))
                for a in (math.pi + i * math.pi / 24 for i in range(25))]
        cv.thick_line(brow, 7, FUR_DARK)
    cv.polygon([(cx - 17, hy + 58), (cx + 17, hy + 58), (cx, hy + 76)], (238, 118, 128))
    cv.line(cx, hy + 76, cx, hy + 88, 5, (120, 70, 66))
    cv.thick_line(cv.bezier((cx, hy + 88), (cx - 14, hy + 102), (cx - 30, hy + 100), (cx - 38, hy + 90), 20), 5.5, (120, 70, 66))
    cv.thick_line(cv.bezier((cx, hy + 88), (cx + 14, hy + 102), (cx + 30, hy + 100), (cx + 38, hy + 90), 20), 5.5, (120, 70, 66))
    for side in (-1, 1):
        for dy in (-4, 18, 40):
            cv.line(cx + side * 72, hy + 66 + dy, cx + side * 232, hy + 44 + dy * 1.7, 4, (255, 250, 240))


def draw_mug(cv, cx, cy):
    # handle ring up behind the body
    ring = [(cx + 118 + 62 * math.cos(a), cy - 58 + 62 * math.sin(a))
            for a in (i * math.pi / 40 for i in range(81))]
    cv.thick_line(ring, 30, MUG)
    body = (cv.bezier((cx - 128, cy - 92), (cx - 40, cy - 118), (cx + 90, cy - 112), (cx + 138, cy - 78), 30)
            + cv.bezier((cx + 138, cy - 78), (cx + 152, cy), (cx + 140, cy + 72), (cx + 96, cy + 94), 30)
            + cv.bezier((cx + 96, cy + 94), (cx + 10, cy + 112), (cx - 80, cy + 106), (cx - 128, cy + 88), 30))
    cv.polygon(body, MUG)
    cv.ellipse(cx + 6, cy + 80, 126, 32, mix(MUG, MUG_DARK, 0.45))
    cv.ellipse(cx + 128, cy + 2, 30, 88, mix(MUG, MUG_DARK, 0.28))
    cv.ellipse(cx + 128, cy + 2, 19, 70, mix(MUG, MUG_DARK, 0.45))
    # open mouth facing the spill, coffee still inside
    cv.ellipse(cx - 126, cy - 2, 38, 94, mix(MUG, (255, 255, 255), 0.55))
    cv.ellipse(cx - 126, cy - 2, 29, 82, (74, 42, 26))
    cv.ellipse(cx - 126, cy - 26, 20, 44, (104, 64, 38))
    cv.ellipse(cx - 132, cy - 44, 9, 22, (150, 102, 66))
    for dx in (-52, 8, 68):
        cv.circle(cx + dx, cy + 2, 17, (255, 240, 214))
    band = cv.bezier((cx - 96, cy - 72), (cx - 20, cy - 92), (cx + 70, cy - 90), (cx + 122, cy - 62), 36)
    cv.thick_line(band, 17, mix(MUG, (255, 255, 255), 0.42))


def draw_spill(cv, cx, cy, rx, ry):
    cv.blob(cx, cy, rx, ry, [(3, 0.10), (5, 0.07), (2, 0.06)], COFFEE_D, 0.7)
    cv.blob(cx, cy - 4, rx * 0.96, ry * 0.94, [(3, 0.10), (5, 0.07), (2, 0.06)], COFFEE, 0.7)
    cv.blob(cx - rx * 0.25, cy - ry * 0.25, rx * 0.42, ry * 0.40, [(3, 0.12)], COFFEE_L, 2.0)
    cv.blob(cx + rx * 0.30, cy + ry * 0.18, rx * 0.30, ry * 0.30, [(4, 0.10)], mix(COFFEE, COFFEE_L, 0.5), 2.8)
    for dx, dy, ln in ((-0.45, -0.35, 0.5), (0.05, 0.30, 0.42), (-0.1, -0.05, 0.34)):
        pts = cv.bezier((cx + dx * rx, cy + dy * ry), (cx + (dx + ln * 0.4) * rx, cy + (dy - 0.16) * ry),
                        (cx + (dx + ln * 0.7) * rx, cy + (dy + 0.10) * ry), (cx + (dx + ln) * rx, cy + dy * ry), 30)
        cv.thick_line(pts, 9, (196, 148, 104))
    for dx, dy, r in ((-1.18, 0.25, 13), (1.12, -0.30, 11), (0.72, 0.95, 12), (-0.55, 1.05, 9), (1.28, 0.45, 8)):
        cv.ellipse(cx + dx * rx, cy + dy * ry, r, r * 0.62, COFFEE)
        cv.ellipse(cx + dx * rx - r * 0.3, cy + dy * ry - r * 0.2, r * 0.35, r * 0.2, COFFEE_L)


def paw_print(cv, x, y, s, rot, c):
    cv.ellipse(x, y, 17 * s, 13 * s, c, rot=rot)
    for dx, dy in ((-20, -14), (-7, -20), (7, -20), (20, -14)):
        ca, sa = math.cos(rot), math.sin(rot)
        cv.ellipse(x + (dx * ca - dy * sa) * s, y + (dx * sa + dy * ca) * s, 6.5 * s, 8.5 * s, c, rot=rot)


def main():
    cv = Canvas()
    for i in range(64):  # warm wall gradient
        cv.rect(0, i * 16, 1024, 17, mix(WALL_TOP, WALL_BOT, i / 63))
    for i in range(10):  # soft window light, upper left
        cv.circle(190, 130, 640 - i * 52, mix(WALL_TOP, (255, 250, 230), 0.032))
    # small framed fish picture
    cv.rect(726, 96, 196, 156, (146, 96, 62))
    cv.rect(742, 112, 164, 124, (214, 234, 238))
    cv.ellipse(812, 174, 52, 27, (240, 150, 84))
    cv.polygon([(858, 174), (892, 148), (892, 200)], (240, 150, 84))
    cv.circle(786, 166, 6, (40, 40, 48))
    cv.circle(770, 140, 7, (255, 255, 255))
    cv.circle(800, 128, 7, (255, 255, 255))
    # floorboards
    cv.rect(0, 716, 1024, 308, TABLE)
    cv.rect(0, 716, 1024, 10, mix(TABLE, (255, 255, 255), 0.22))
    for y in (782, 852, 926):
        cv.rect(0, y, 1024, 5, TABLE_DARK)
    for x, y, ln in ((90, 748, 240), (560, 748, 300), (240, 818, 260), (700, 888, 240), (80, 962, 320)):
        cv.rect(x, y, ln, 4, mix(TABLE, TABLE_DARK, 0.45))
    cat_x, cat_base = 378, 872
    mug_x, mug_y = 770, 806
    sx, sy, srx, sry = 716, 912, 252, 62
    for r, t in ((300, 0.16), (250, 0.16), (200, 0.16)):
        cv.ellipse(cat_x, cat_base + 26, r, 40, mix(TABLE, (60, 36, 24), t))
    for r, t in ((215, 0.16), (175, 0.16)):
        cv.ellipse(mug_x, mug_y + 104, r, 34, mix(TABLE, (60, 36, 24), t))
    draw_spill(cv, sx, sy, srx, sry)
    stream = cv.bezier((mug_x - 138, mug_y + 62), (mug_x - 168, mug_y + 96),
                       (sx - 60, sy - 30), (sx - 96, sy - 6), 36)
    cv.thick_line(stream, 20, COFFEE)
    cv.thick_line(stream, 8, COFFEE_L)
    # coffee paw prints walking away from the spill, straight to the cat
    for x, y, rot in ((sx - 252, sy + 42, -0.6), (sx - 330, sy + 14, -0.45), (sx - 404, sy + 46, -0.65)):
        paw_print(cv, x, y, 1.08, rot, (96, 58, 34))
    draw_cat(cv, cat_x, cat_base)
    draw_mug(cv, mug_x, mug_y)
    out_dir = "/output"
    try:
        os.makedirs(out_dir, exist_ok=True)
    except OSError:
        out_dir = "."
    cv.save(os.path.join(out_dir, "entry.png"))


if __name__ == "__main__":
    main()
