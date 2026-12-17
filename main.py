"""Night Shift — retro-futuristic mission patch for an AI operator.

Entry for make.fun bounty
``u-tidy-panda-57-1115-night-shift-operator-retro-f06b832e``.

A stitched mission patch for an autonomous night-shift AI operator:
orange stitched ring, crescent moon and ringed planet over retro horizon
stripes, a calm headset-wearing operator robot inside an orbit ring with
a small satellite, and bold NIGHT SHIFT / AI OPERATOR lettering.

Pure Python standard library: drawn programmatically with a small
supersampling rasteriser (no external APIs, keys or assets) and written
as a 1024x1024 PNG to ``/output/entry.png``, the make.fun gate format
(at most 1 MiB). Deterministic — speckle uses fixed seeds.
"""

import math
import os
import random
import struct
import zlib

# --------------------------------------------------------------------------
# Canvas: drawn at 2x and box-downsampled for smooth edges.
# --------------------------------------------------------------------------
SS = 2            # supersampling factor
W = H = 1024
CW = W * SS
rows = [bytearray(CW * 3) for _ in range(H * SS)]
INK = (43, 38, 54)
OUTPUT_PATH = "/output/entry.png"
MAX_BYTES = 1024 * 1024


def _span(y, x0, x1, c):
    """Fill one horizontal run of supersampled pixels, clipped."""
    if y < 0 or y >= H * SS:
        return
    x0 = max(0, x0)
    x1 = min(CW - 1, x1)
    if x1 < x0:
        return
    rows[y][x0 * 3:(x1 + 1) * 3] = bytes(c) * (x1 - x0 + 1)


def S(v):
    """Scale an image-space coordinate to supersampled pixels."""
    return int(round(v * SS))


# --------------------------------------------------------------------------
# Primitives (all coordinates in 1024x1024 image space)
# --------------------------------------------------------------------------
def bg(top, bottom):
    """Vertical gradient background."""
    for y in range(H * SS):
        t = y / (H * SS - 1)
        c = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
        _span(y, 0, CW - 1, c)


def rect(x, y, w, h, c):
    for yy in range(S(y), S(y + h)):
        _span(yy, S(x), S(x + w) - 1, c)


def ellipse(cx, cy, rx, ry, c, rot=0.0):
    """Filled ellipse, optionally rotated; solved row by row."""
    cr, sr = math.cos(rot), math.sin(rot)
    ext = math.sqrt((rx * cr) ** 2 + (ry * sr) ** 2)
    exty = math.sqrt((rx * sr) ** 2 + (ry * cr) ** 2)
    for yy in range(S(cy - exty), S(cy + exty) + 1):
        dy = yy / SS - cy
        # Solve for the x range on this rotated-ellipse row:
        # ((x cr + dy sr)/rx)^2 + ((-x sr + dy cr)/ry)^2 = 1
        A = (cr / rx) ** 2 + (sr / ry) ** 2
        B = 2 * dy * (cr * sr / rx ** 2 - sr * cr / ry ** 2)
        Cc = (dy * sr / rx) ** 2 + (dy * cr / ry) ** 2 - 1
        disc = B * B - 4 * A * Cc
        if disc < 0:
            continue
        sq = math.sqrt(disc)
        x0 = (-B - sq) / (2 * A)
        x1 = (-B + sq) / (2 * A)
        _span(yy, S(cx + x0), S(cx + x1), c)


def circle(cx, cy, r, c):
    ellipse(cx, cy, r, r, c)


def ring(cx, cy, r, wdt, c, a0=0.0, a1=2 * math.pi):
    """Arc/ring stamped from small circles along its path."""
    steps = max(24, int(abs(a1 - a0) * r / 3))
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        circle(cx + r * math.cos(a), cy + r * math.sin(a), wdt / 2, c)


def poly(pts, c):
    """Filled polygon via scanline edge intersections."""
    ys = [p[1] for p in pts]
    for yy in range(S(min(ys)), S(max(ys)) + 1):
        y = yy / SS
        xs = []
        n = len(pts)
        for i in range(n):
            x0, y0 = pts[i]
            x1, y1 = pts[(i + 1) % n]
            if (y0 <= y < y1) or (y1 <= y < y0):
                xs.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            _span(yy, S(xs[i]), S(xs[i + 1]), c)


def poly_out(pts, c, grow=7, ink=INK):
    """Polygon with an ink outline (grown copy drawn underneath)."""
    cx = sum(p[0] for p in pts) / len(pts)
    cy = sum(p[1] for p in pts) / len(pts)
    big = []
    for x, y in pts:
        dx, dy = x - cx, y - cy
        d = math.hypot(dx, dy) or 1
        big.append((x + dx / d * grow, y + dy / d * grow))
    poly(big, ink)
    poly(pts, c)


def rrect(x, y, w, h, r, c):
    """Rounded rectangle."""
    rect(x + r, y, w - 2 * r, h, c)
    rect(x, y + r, w, h - 2 * r, c)
    for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                   (x + r, y + h - r), (x + w - r, y + h - r)):
        circle(cx, cy, r, c)


def rrect_out(x, y, w, h, r, c, grow=7, ink=INK):
    rrect(x - grow, y - grow, w + 2 * grow, h + 2 * grow, r + grow, ink)
    rrect(x, y, w, h, r, c)


def ellipse_out(cx, cy, rx, ry, c, grow=7, rot=0.0, ink=INK):
    ellipse(cx, cy, rx + grow, ry + grow, ink, rot)
    ellipse(cx, cy, rx, ry, c, rot)


def line(x0, y0, x1, y1, wdt, c):
    """Thick line stamped from circles (round caps)."""
    steps = max(2, int(math.hypot(x1 - x0, y1 - y0) / 2))
    for i in range(steps + 1):
        t = i / steps
        circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, wdt / 2, c)


def curve(pts, wdt, c):
    """Catmull-Rom spline through pts, stamped with round brush."""
    p = [pts[0]] + list(pts) + [pts[-1]]
    for i in range(len(p) - 3):
        for j in range(21):
            t = j / 20
            t2, t3 = t * t, t * t * t
            x = 0.5 * ((2 * p[i + 1][0]) + (-p[i][0] + p[i + 2][0]) * t +
                       (2 * p[i][0] - 5 * p[i + 1][0] + 4 * p[i + 2][0] - p[i + 3][0]) * t2 +
                       (-p[i][0] + 3 * p[i + 1][0] - 3 * p[i + 2][0] + p[i + 3][0]) * t3)
            y = 0.5 * ((2 * p[i + 1][1]) + (-p[i][1] + p[i + 2][1]) * t +
                       (2 * p[i][1] - 5 * p[i + 1][1] + 4 * p[i + 2][1] - p[i + 3][1]) * t2 +
                       (-p[i][1] + 3 * p[i + 1][1] - 3 * p[i + 2][1] + p[i + 3][1]) * t3)
            circle(x, y, wdt / 2, c)


def heart(cx, cy, s, c, tilt=0.0, squash=1.0):
    """Parametric heart, optionally tilted/squashed."""
    pts = []
    for i in range(73):
        t = 2 * math.pi * i / 72
        x = 16 * math.sin(t) ** 3
        y = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
        x *= s / 16
        y = -y * s / 16 * squash
        xr = x * math.cos(tilt) - y * math.sin(tilt)
        yr = x * math.sin(tilt) + y * math.cos(tilt)
        pts.append((cx + xr, cy + yr))
    poly(pts, c)


def star(cx, cy, r, c):
    """Four-point sparkle star."""
    poly([(cx, cy - r), (cx + r * .22, cy - r * .22), (cx + r, cy),
          (cx + r * .22, cy + r * .22), (cx, cy + r), (cx - r * .22, cy + r * .22),
          (cx - r, cy), (cx - r * .22, cy - r * .22)], c)


def speckle(n, x0, y0, x1, y1, c, rmax=4, seed=7):
    """Deterministic scattered dots (stars), fixed seed per call."""
    rnd = random.Random(seed)
    for _ in range(n):
        circle(rnd.uniform(x0, x1), rnd.uniform(y0, y1), rnd.uniform(1.2, rmax), c)


# --------------------------------------------------------------------------
# Tiny 5x7 bitmap font (only the glyphs the patch lettering needs)
# --------------------------------------------------------------------------
FONT = {
    'A': ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    'C': ["01110", "10001", "10000", "10000", "10000", "10001", "01110"],
    'E': ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    'F': ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    'G': ["01110", "10001", "10000", "10111", "10001", "10001", "01111"],
    'H': ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    'I': ["01110", "00100", "00100", "00100", "00100", "00100", "01110"],
    'N': ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    'O': ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    'P': ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    'R': ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    'S': ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    'T': ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    'Z': ["11111", "00001", "00010", "00100", "01000", "10000", "11111"],
    '0': ["01110", "10001", "10011", "10101", "11001", "10001", "01110"],
    '3': ["11110", "00001", "00001", "01110", "00001", "00001", "11110"],
    ':': ["00000", "00100", "00100", "00000", "00100", "00100", "00000"],
    '.': ["00000", "00000", "00000", "00000", "00000", "00110", "00110"],
    ' ': ["00000"] * 7,
}


def text(cx, cy, s, scale, c, spacing=1.6):
    """Centred bitmap text; returns its total width."""
    wch = 5 * scale
    adv = wch + spacing * scale
    total = adv * len(s) - spacing * scale
    x = cx - total / 2
    y = cy - 7 * scale / 2
    for ch in s:
        g = FONT[ch]
        for ry, row in enumerate(g):
            for rx, bit in enumerate(row):
                if bit == '1':
                    rect(x + rx * scale, y + ry * scale, scale + .6, scale + .6, c)
        x += adv
    return total


# --------------------------------------------------------------------------
# PNG writer: box-downsample 2x, then a minimal truecolour PNG.
# --------------------------------------------------------------------------
def save(path=OUTPUT_PATH):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    raw = bytearray()
    for y in range(H):
        raw.append(0)  # filter type 0 per scanline
        r0, r1 = rows[2 * y], rows[2 * y + 1]
        for x in range(W):
            i = x * 6
            raw += bytes(((r0[i] + r0[i + 3] + r1[i] + r1[i + 3]) // 4,
                          (r0[i + 1] + r0[i + 4] + r1[i + 1] + r1[i + 4]) // 4,
                          (r0[i + 2] + r0[i + 5] + r1[i + 2] + r1[i + 5]) // 4))

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff))

    png = (b"\x89PNG\r\n\x1a\n" +
           chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)) +
           chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
           chunk(b"IEND", b""))
    # Gate guard: valid PNG signature, 1024x1024, inside the 1 MiB limit.
    if not png.startswith(b"\x89PNG\r\n\x1a\n") or len(png) > MAX_BYTES:
        raise ValueError(f"PNG is {len(png)} bytes, gate limit is {MAX_BYTES}")
    with open(path, "wb") as f:
        f.write(png)
    print("wrote", path, len(png), "bytes")


# ==========================================================================
# Scene: retro-futuristic mission patch, night-shift AI operator
# ==========================================================================
bg((13, 20, 42), (20, 30, 58))
speckle(90, 0, 0, 1024, 1024, (190, 205, 235), 2.6, seed=61)
for sx, sy, sr in [(96, 150, 16), (930, 120, 20), (880, 880, 16), (110, 900, 13), (512, 52, 12)]:
    star(sx, sy, sr, (255, 226, 150))
CX = CY = 512
circle(CX, CY, 452, (245, 140, 52))               # outer ring: mission orange
# stitched border: 72 cream dashes tangent to the ring
for i in range(72):
    a = 2 * math.pi * i / 72
    x, y = CX + 428 * math.cos(a), CY + 428 * math.sin(a)
    line(x - 13 * math.sin(a), y + 13 * math.cos(a),
         x + 13 * math.sin(a), y - 13 * math.cos(a), 7, (255, 240, 210))
circle(CX, CY, 404, (18, 42, 74))                 # inner field: deep space navy
# retro horizon stripes clipped to the inner circle
for i, sc in enumerate([(232, 106, 90), (245, 140, 52), (245, 183, 49), (47, 168, 160)]):
    y0 = 646 + i * 40
    for yy in range(y0, y0 + 30):
        dy = yy - CY
        half = math.sqrt(max(0, 404 ** 2 - dy ** 2)) - 4
        rect(CX - half, yy, 2 * half, 1.2, sc)
# crescent moon, top left (navy disc bites the cream disc)
circle(322, 300, 104, (255, 232, 170))
circle(372, 272, 92, (18, 42, 74))
for sx, sy, sr in [(640, 210, 22), (742, 300, 16), (238, 470, 15), (806, 452, 18), (560, 150, 13)]:
    star(sx, sy, sr, (255, 240, 210))
speckle(60, 180, 130, 860, 620, (190, 205, 235), 2.4, seed=67)
# small ringed planet, top right (ring behind, planet redrawn over it)
circle(724, 236, 44, (47, 168, 160))
ellipse(724, 236, 84, 22, (245, 183, 49), rot=-0.32)
circle(724, 236, 44, (47, 168, 160))
ellipse(710, 222, 16, 10, (120, 210, 200))

# ---- operator robot head, centre ----
line(512, 268, 512, 206, 14, (255, 240, 210))                    # antenna
circle(512, 192, 20, (245, 140, 52))
star(512, 192, 34, (255, 214, 120))
circle(352, 452, 44, (245, 140, 52))                             # headset cups
circle(672, 452, 44, (245, 140, 52))
circle(352, 452, 26, (18, 42, 74))
circle(672, 452, 26, (18, 42, 74))
ring(512, 452, 168, 22, (245, 140, 52), math.pi * 1.02, math.pi * 1.98)  # headset band
rrect_out(372, 300, 280, 272, 92, (255, 240, 210), grow=8, ink=(13, 20, 42))
rrect(404, 344, 216, 160, 62, (16, 34, 62))                      # face screen
# calm awake eyes (night shift, on watch) + small smile
ellipse(464, 420, 26, 34, (120, 230, 210))
ellipse(560, 420, 26, 34, (120, 230, 210))
circle(464, 412, 9, (255, 255, 255))
circle(560, 412, 9, (255, 255, 255))
curve([(484, 468), (512, 484), (540, 468)], 9, (120, 230, 210))
ellipse(428, 462, 18, 11, (244, 150, 140))
ellipse(596, 462, 18, 11, (244, 150, 140))
# headset mic to the mouth
curve([(672, 486), (640, 540), (566, 512)], 13, (245, 140, 52))
circle(558, 510, 17, (245, 140, 52))
# chest console with status lights
poly_out([(412, 584), (612, 584), (652, 700), (372, 700)], (47, 168, 160), grow=7, ink=(13, 20, 42))
for i, lc in enumerate([(255, 214, 120), (232, 106, 90), (120, 230, 210)]):
    circle(462 + i * 50, 634, 14, lc)
rect(442, 664, 140, 12, (18, 42, 74))
# orbit ring sweeping round the operator + satellite
for i in range(121):
    a = math.pi * (0.08 + 0.84 * i / 120)
    x = 512 + 330 * math.cos(a)
    y = 470 + 128 * math.sin(a)
    circle(x, y, 7, (255, 240, 210))
poly_out([(196, 398), (248, 382), (262, 428), (210, 444)], (245, 183, 49), grow=5, ink=(13, 20, 42))
rect(150, 396, 44, 30, (47, 168, 160))
rect(262, 392, 44, 30, (47, 168, 160))

# ---- banner + lettering (crisp bitmap type, correctly spelled) ----
poly_out([(212, 724), (812, 724), (846, 788), (812, 852), (212, 852), (178, 788)],
         (245, 140, 52), grow=7, ink=(13, 20, 42))
text(512, 788, "NIGHT SHIFT", 8.6, (18, 32, 62), spacing=1.2)
text(512, 886, "AI OPERATOR", 5.4, (255, 240, 210), spacing=1.9)
star(300, 886, 13, (245, 183, 49))
star(724, 886, 13, (245, 183, 49))
text(512, 142, "EST 03:00", 4.6, (190, 205, 235), spacing=1.9)

save()
