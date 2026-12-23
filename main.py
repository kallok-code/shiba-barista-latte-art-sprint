"""make.fun entry — shiba_latte: 'Shiba Barista Latte Art Sprint'.
A focused Shiba Inu barista in a green apron pours milk into a ceramic cup,
drawing a heart in the crema. Pure standard-library renderer, 1024x1024 PNG.
"""
import math
import os
import struct
import zlib
from pathlib import Path

W = H = 1024
PX = bytearray(W * H * 3)


def _clamp(v, lo, hi):
    return lo if v < lo else (hi if v > hi else v)


def blend(idx, r, g, b, cov):
    if cov <= 0:
        return
    if cov >= 255:
        PX[idx] = r; PX[idx + 1] = g; PX[idx + 2] = b
        return
    inv = 255 - cov
    PX[idx] = (PX[idx] * inv + r * cov) // 255
    PX[idx + 1] = (PX[idx + 1] * inv + g * cov) // 255
    PX[idx + 2] = (PX[idx + 2] * inv + b * cov) // 255


def gradient(x0, y0, x1, y1, c0, c1):
    x0 = max(0, int(x0)); y0 = max(0, int(y0))
    x1 = min(W, int(x1)); y1 = min(H, int(y1))
    span = max(1, y1 - y0)
    for y in range(y0, y1):
        t = (y - y0) / span
        r = int(c0[0] + (c1[0] - c0[0]) * t)
        g = int(c0[1] + (c1[1] - c0[1]) * t)
        b = int(c0[2] + (c1[2] - c0[2]) * t)
        base = y * W * 3
        for x in range(x0, x1):
            i = base + x * 3
            PX[i] = r; PX[i + 1] = g; PX[i + 2] = b


def ellipse(cx, cy, rx, ry, color, angle=0.0, alpha=255, soft=1.0):
    m = max(rx, ry) + 2
    x0 = max(0, int(cx - m)); x1 = min(W - 1, int(cx + m))
    y0 = max(0, int(cy - m)); y1 = min(H - 1, int(cy + m))
    ca = math.cos(math.radians(-angle)); sa = math.sin(math.radians(-angle))
    r, g, b = color
    a0 = alpha / 255.0
    for y in range(y0, y1 + 1):
        dy = y + 0.5 - cy
        for x in range(x0, x1 + 1):
            dx = x + 0.5 - cx
            if angle:
                ux = dx * ca - dy * sa
                uy = dx * sa + dy * ca
            else:
                ux, uy = dx, dy
            k = (ux / rx) ** 2 + (uy / ry) ** 2
            if k <= 1.0:
                dist = (1.0 - math.sqrt(k)) * min(rx, ry)
                cov = _clamp((dist + 0.5) / soft, 0.0, 1.0)
            else:
                dist = (math.sqrt(k) - 1.0) * min(rx, ry)
                cov = _clamp((0.5 - dist) / soft, 0.0, 1.0)
                if cov <= 0.0:
                    continue
            blend((y * W + x) * 3, r, g, b, int(cov * a0 * 255))


def rrect(cx, cy, w, h, rad, angle, color, alpha=255, soft=1.0):
    ca = math.cos(math.radians(-angle)); sa = math.sin(math.radians(-angle))
    hw, hh = w / 2.0, h / 2.0
    m = math.hypot(hw, hh) + 2
    x0 = max(0, int(cx - m)); x1 = min(W - 1, int(cx + m))
    y0 = max(0, int(cy - m)); y1 = min(H - 1, int(cy + m))
    r, g, b = color
    a0 = alpha / 255.0
    for y in range(y0, y1 + 1):
        dy = y + 0.5 - cy
        for x in range(x0, x1 + 1):
            dx = x + 0.5 - cx
            ux = abs(dx * ca - dy * sa)
            uy = abs(dx * sa + dy * ca)
            qx = ux - hw + rad
            qy = uy - hh + rad
            d = math.hypot(max(qx, 0.0), max(qy, 0.0)) + min(max(qx, qy), 0.0) - rad
            cov = _clamp((0.5 - d) / soft, 0.0, 1.0)
            if cov > 0.0:
                blend((y * W + x) * 3, r, g, b, int(cov * a0 * 255))


def poly(pts, color, alpha=255):
    ys = [p[1] for p in pts]
    y0 = max(0, int(min(ys) - 1)); y1 = min(H - 1, int(max(ys) + 1))
    edges = list(zip(pts, pts[1:] + pts[:1]))
    r, g, b = color
    a0 = alpha / 255.0
    for y in range(y0, y1 + 1):
        yc = y + 0.5
        xs = []
        for (x1, y1e), (x2, y2e) in edges:
            if (y1e <= yc < y2e) or (y2e <= yc < y1e):
                t = (yc - y1e) / (y2e - y1e)
                xs.append(x1 + t * (x2 - x1))
        xs.sort()
        for k in range(0, len(xs) - 1, 2):
            xa, xb = xs[k], xs[k + 1]
            if xb <= xa:
                continue
            xi0 = max(0, int(math.floor(xa)))
            xi1 = min(W - 1, int(math.floor(xb)))
            for x in range(xi0, xi1 + 1):
                cov = min(xb, x + 1.0) - max(xa, float(x))
                if cov <= 0.0:
                    continue
                blend((y * W + x) * 3, r, g, b, int(_clamp(cov, 0.0, 1.0) * a0 * 255))


def capsule(x1, y1, x2, y2, rad, color, alpha=255, soft=1.0):
    m = rad + 2
    bx0 = max(0, int(min(x1, x2) - m)); bx1 = min(W - 1, int(max(x1, x2) + m))
    by0 = max(0, int(min(y1, y2) - m)); by1 = min(H - 1, int(max(y1, y2) + m))
    vx, vy = x2 - x1, y2 - y1
    L2 = vx * vx + vy * vy or 1.0
    r, g, b = color
    a0 = alpha / 255.0
    for y in range(by0, by1 + 1):
        py = y + 0.5
        for x in range(bx0, bx1 + 1):
            px = x + 0.5
            t = ((px - x1) * vx + (py - y1) * vy) / L2
            t = 0.0 if t < 0.0 else (1.0 if t > 1.0 else t)
            dx = px - (x1 + t * vx); dy = py - (y1 + t * vy)
            d = math.hypot(dx, dy)
            cov = _clamp((rad - d + 0.5) / soft, 0.0, 1.0)
            if cov > 0.0:
                blend((y * W + x) * 3, r, g, b, int(cov * a0 * 255))


def ring(cx, cy, r_out, r_in, color, alpha=255, yscale=1.0):
    m = int(r_out * max(1.0, yscale)) + 2
    x0 = max(0, int(cx - m)); x1 = min(W - 1, int(cx + m))
    y0 = max(0, int(cy - m)); y1 = min(H - 1, int(cy + m))
    r, g, b = color
    a0 = alpha / 255.0
    for y in range(y0, y1 + 1):
        dy = (y + 0.5 - cy) / yscale
        for x in range(x0, x1 + 1):
            dx = x + 0.5 - cx
            d = math.hypot(dx, dy)
            cov = _clamp(0.5 - abs(d - (r_out + r_in) / 2.0) + (r_out - r_in) / 2.0, 0.0, 1.0)
            if cov > 0.0:
                blend((y * W + x) * 3, r, g, b, int(cov * a0 * 255))


# ---------------- scene: Shiba barista pouring latte art ----------------

WALL_TOP = (88, 58, 46)
WALL_BOT = (138, 96, 72)
COUNTER_TOP = (212, 170, 120)
COUNTER_FRONT = (116, 78, 54)
COUNTER_FRONT_D = (92, 60, 42)
TAN = (206, 140, 74)
TAN_DARK = (168, 104, 48)
CREAM = (250, 240, 222)
CREAM_D = (226, 210, 184)
DARK = (40, 30, 26)
APRON = (56, 112, 86)
APRON_D = (42, 88, 66)
STEEL = (206, 204, 198)
STEEL_D = (132, 132, 130)
WHITE = (252, 250, 244)
CREMA = (166, 108, 58)
CREMA_D = (128, 80, 42)
COFFEE = (86, 52, 32)


def draw_scene():
    # warm cafe wall
    gradient(0, 0, W, 720, WALL_TOP, WALL_BOT)
    # bokeh lights
    for (bx, by, br, ba) in [(150, 130, 62, 26), (872, 118, 84, 22), (760, 330, 40, 18), (210, 320, 46, 16), (640, 90, 34, 20)]:
        ellipse(bx, by, br, br, (255, 214, 150), alpha=ba)
    # shelf with jars on the right
    rrect(840, 250, 260, 14, 6, 0, (98, 64, 44))
    for (jx, jw, jh, col) in [(770, 34, 52, (176, 130, 88)), (830, 40, 64, (150, 110, 80)), (896, 32, 48, (196, 152, 104))]:
        rrect(jx, 250 - jh / 2 - 9, jw, jh, 8, 0, col)
        rrect(jx, 250 - jh - 5, jw - 8, 10, 4, 0, (70, 48, 34))
    # pendant lamp
    capsule(146, 0, 146, 96, 4, (44, 34, 30))
    poly([(104, 152), (188, 152), (166, 96), (126, 96)], (232, 186, 116))
    ellipse(146, 152, 44, 16, (252, 224, 160))
    ellipse(146, 168, 86, 54, (255, 218, 150), alpha=26)

    # counter top + front
    gradient(0, 700, W, 772, COUNTER_TOP, (186, 142, 96))
    gradient(0, 772, W, H, COUNTER_FRONT, COUNTER_FRONT_D)
    gradient(0, 764, W, 774, (86, 56, 38), (86, 56, 38))
    # front panel lines
    for lx in (120, 512, 904):
        capsule(lx, 790, lx, 1010, 3, (72, 46, 32), alpha=130)
    # soft sheen on counter
    ellipse(430, 716, 300, 16, (255, 236, 200), alpha=26)

    # ---- Shiba Inu barista ----
    # tail curled behind (fluffy)
    ellipse(586, 636, 52, 46, TAN)
    ellipse(560, 664, 42, 38, TAN_DARK)
    ellipse(602, 610, 30, 26, CREAM)

    # torso
    ellipse(400, 640, 156, 190, TAN)
    ellipse(400, 610, 100, 130, CREAM)
    # green apron: neck straps, bib, waist tie, pocket
    capsule(338, 520, 356, 574, 9, APRON_D)
    capsule(462, 520, 444, 574, 9, APRON_D)
    poly([(322, 566), (478, 566), (498, 728), (302, 728)], APRON)
    capsule(280, 726, 520, 726, 10, APRON_D)
    capsule(300, 724, 272, 704, 8, APRON_D)
    rrect(400, 664, 120, 52, 10, 0, APRON_D)
    capsule(372, 664, 428, 664, 4, (86, 146, 114), alpha=170)
    # apron highlight
    capsule(330, 600, 318, 696, 5, (86, 146, 114), alpha=130)

    # arms reaching to the pitcher (right side)
    capsule(320, 596, 486, 574, 36, TAN)
    capsule(486, 574, 540, 566, 30, CREAM)
    capsule(470, 618, 596, 590, 34, TAN)
    ellipse(614, 574, 34, 28, CREAM)
    ellipse(536, 566, 30, 26, CREAM)

    # steam from the cup (behind the stream)
    for sx, sy in [(506, 636), (560, 628), (612, 636)]:
        capsule(sx, sy, sx - 8, sy - 44, 5, WHITE, alpha=64)
        capsule(sx - 8, sy - 44, sx + 6, sy - 88, 4, WHITE, alpha=46)

    # ceramic cup with crema and heart latte art
    ellipse(560, 732, 142, 28, (238, 232, 222))
    ellipse(560, 738, 128, 20, (210, 202, 190), alpha=120)
    poly([(492, 648), (628, 648), (608, 716), (512, 716)], WHITE)
    poly([(512, 652), (608, 652), (598, 692), (522, 692)], (236, 230, 220), alpha=110)
    # handle
    ring(654, 680, 36, 21, WHITE)
    # cup opening + crema (viewed from above-front)
    ellipse(560, 646, 76, 30, (232, 226, 214))
    ellipse(560, 646, 68, 24, CREMA)
    ellipse(560, 648, 56, 17, CREMA_D, alpha=110)
    # big white heart latte art
    ellipse(541, 640, 20, 12, WHITE)
    ellipse(579, 640, 20, 12, WHITE)
    poly([(560, 667), (521, 645), (599, 645)], WHITE)
    ellipse(536, 634, 7, 4, WHITE)
    # white ring swirl at the rim
    ring(560, 646, 64, 59, (244, 236, 222), alpha=140, yscale=0.36)

    # milk stream from the pitcher spout into the cup
    capsule(544, 548, 552, 600, 5, WHITE, alpha=245)
    capsule(552, 600, 558, 640, 5, WHITE, alpha=245)

    # stainless milk pitcher, tilted
    rrect(592, 528, 132, 118, 20, -16, STEEL_D)
    rrect(586, 522, 116, 100, 18, -16, STEEL)
    capsule(556, 496, 600, 480, 7, (246, 248, 250), alpha=220)
    capsule(540, 516, 560, 508, 5, WHITE, alpha=200)
    poly([(528, 512), (556, 496), (548, 546)], STEEL)
    capsule(529, 515, 548, 545, 3, (232, 236, 240), alpha=200)
    ring(676, 512, 38, 22, STEEL_D)
    ring(676, 512, 34, 22, STEEL, alpha=220)
    # milk surface in pitcher
    ellipse(586, 486, 34, 12, WHITE, angle=-16)

    # coffee beans on the counter
    for (bx, by, ba) in [(420, 716, -20), (452, 742, 10), (688, 740, 24), (716, 712, -8), (380, 742, 32)]:
        ellipse(bx, by, 15, 10, COFFEE, angle=ba)
        capsule(bx - 6, by - 2, bx + 6, by + 2, 1.4, (150, 110, 78), alpha=200)

    # ---- Shiba head (focused, eyes fixed on the cup) ----
    ellipse(400, 344, 168, 142, TAN)
    # white cheek fluff
    ellipse(288, 434, 82, 64, CREAM)
    ellipse(512, 434, 82, 64, CREAM)
    # muzzle
    ellipse(400, 414, 120, 86, CREAM)
    # ears
    poly([(286, 248), (244, 92), (392, 198)], TAN)
    poly([(514, 248), (556, 92), (408, 198)], TAN)
    ellipse(248, 100, 14, 14, TAN)
    ellipse(552, 100, 14, 14, TAN)
    poly([(296, 224), (270, 138), (356, 198)], CREAM)
    poly([(504, 224), (530, 138), (444, 198)], CREAM)
    # white eyebrow spots (Shiba trait)
    ellipse(346, 296, 28, 15, CREAM)
    ellipse(454, 296, 28, 15, CREAM)
    # focused brows (angled inward and down)
    capsule(310, 282, 376, 300, 7, (120, 72, 34))
    capsule(490, 282, 424, 300, 7, (120, 72, 34))
    # eyes fixed on the cup below
    ellipse(346, 334, 17, 16, DARK)
    ellipse(454, 334, 17, 16, DARK)
    ellipse(342, 330, 5, 5, WHITE)
    ellipse(450, 330, 5, 5, WHITE)
    # nose + mouth
    ellipse(400, 382, 32, 24, DARK)
    ellipse(392, 374, 8, 5, (126, 114, 108), alpha=180)
    capsule(400, 404, 400, 422, 3, (70, 52, 44))
    capsule(400, 422, 378, 432, 3, (70, 52, 44))
    capsule(400, 422, 422, 432, 3, (70, 52, 44))
    # a tiny focused tongue tip
    ellipse(400, 440, 11, 9, (232, 136, 136))
    # forehead fur lines
    capsule(388, 250, 384, 282, 4, TAN_DARK, alpha=150)
    capsule(412, 250, 416, 282, 4, TAN_DARK, alpha=150)


def write_png(path):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw.extend(PX[y * stride:(y + 1) * stride])

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    path.write_bytes(png)


def main():
    draw_scene()
    out = Path(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"))
    out.mkdir(parents=True, exist_ok=True)
    write_png(out / "entry.png")
    print("entry.png written", (out / "entry.png").stat().st_size, "bytes")


if __name__ == "__main__":
    main()
