# Level 4, Cyberpunk: the table picture, 375 x 320, drawn with numpy + Pillow. gen_assets.py runs it once per layer, and
# sprites.py lifts its functions to draw what the game moves (flippers, ramp, robot girl, speech bubble, banners).
# env: STATE=open|closed  TAG=on|off (GATE OPEN, SHOOT SLOT)  LAMPS=on|off  SPELL=1 (HACK spelled: the slot is open)
#      BARS=0..10  FR=0..1 (everything that moves)  OUT=file.npy|file.png
import os, sys, math, random
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import gfx
from gfx import W, H, SS, C, mask, comp, add_glow, noise, xx, yy, ell, poly, line, sphere_shade
OPEN = os.environ.get('STATE', 'open') == 'open'
ON = os.environ.get('LAMPS', 'off') == 'on'
TAG = os.environ.get('TAG', 'on') == 'on'
SPELL = os.environ.get('SPELL', '0') == '1'
BARS = int(os.environ.get('BARS', '0'))              # the mainframe's hack progress, of 10
FR = float(os.environ.get('FR', '0'))
OUT = os.environ.get('OUT', 'cyber.png')
FD = os.path.join(HERE, 'fonts')
TL, TR, PL0, PL1, CX, TOPR = 81, 294, 279, 292, 179, 52
tau = math.tau
GX, GY, GR = 128, 48, 21                            # the portal
RB, HW_ = [(204, 194), (196, 128), (134, 158), (128, 74)], 9.5     # the ramp's centre line (a cubic) and half width, as in the game
KEYS = ((216, 155), (228, 161), (260, 161), (271, 155))
A_DN, L_FLIP = math.atan2(13, 31), 33.6             # a flipper at rest: its angle and length
CY, MG, VI, BL, YE, WH = (40, 230, 255), (255, 50, 190), (150, 80, 255), (60, 120, 255), (255, 232, 70), (240, 248, 255)
def P(cx, cy, r, a): return (cx + r * math.cos(a), cy + r * math.sin(a))
def ring(cx, cy, r, w): return mask(lambda d, s: d.ellipse(s(cx - r, cy - r, cx + r, cy + r), outline=255, width=max(1, int(w * SS))))
def rr(x0, y0, x1, y1, r=2, w=None):
    return mask(lambda d, s: d.rounded_rectangle(s(x0, y0, x1, y1), radius=r * SS, **({'fill': 255} if w is None else {'outline': 255, 'width': int(w * SS)})))
def blur(a, r):
    m = Image.fromarray(np.clip(a[..., 0] * 255, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(r))
    return np.asarray(m, np.float32)[..., None] / 255
def shadow(a, off=(2, 3), b=1.8, k=0.65):
    comp(np.roll(np.roll(blur(a, b), off[1], 0), off[0], 1) * pmask * k, (3, 3, 20))
def solid(a, base, hi, lo, r=1.2, k=4.0):
    gy_, gx_ = np.gradient(blur(a, r)[..., 0]); e = np.clip(gx_ * k + gy_ * k * 1.3, -1, 1)[..., None]
    comp(a, np.where(e > 0, C(base) * (1 - e) + C(hi) * e, C(base) * (1 + e) - C(lo) * e))
def steel(a, r=1., k=3.2): solid(a, (74, 82, 122), (214, 228, 255), (18, 18, 48), r, k)
def neon(a, col, r=2.5, k=1., core=.55):
    """a lit tube: colour, hot core, halo"""
    comp(a, col); comp(np.clip(a * 1.6 - .8, 0, 1) * core, (255, 255, 255)); add_glow(a, col, r, k); add_glow(a, col, r * 2.6, k * .4)
def hexa(cx, cy, r, a0=0): return [P(cx, cy, r, a0 + k * tau / 6) for k in range(6)]
def loop(pts, w): return line(pts + pts[:2], w)
def pix(rows, x, y, col, g=0, k=1.):
    """crisp 1:1 pixel art"""
    a = np.zeros((H, W, 1), np.float32)
    for j, q in enumerate(rows):
        for i, v in enumerate(q):
            if v not in ' .0': a[int(y) + j, int(x) + i] = 1
    comp(a * k, col)
    if g: add_glow(a, col, 1.6, g)

# ------------------------------------------------------------------ side walls: a pixel crowd of robot heads
def bot(w, k, kind, lit, tint, look):
    h = int(w * 1.25); im = Image.new('RGBA', (w + 6, h + 5), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    f = lambda c, q=1: tuple(int(min(238, v * k * q)) for v in c) + (255,)
    M0, M1, M2 = [tuple(v * t for v, t in zip(c, tint)) for c in ((48, 52, 96), (104, 112, 168), (176, 188, 232))]
    x0, y0, x1, y1 = 3, 4, w + 2, h + 3; cx = (x0 + x1) // 2
    on = lit if lit else f((60, 110, 150))
    if kind == 0:                                   # helmet, one wide visor
        d.rounded_rectangle((x0, y0, x1, y1), 4, fill=f(M0)); d.rounded_rectangle((x0 + 1, y0, x1 - 1, y1 - 2), 4, fill=f(M1)); d.line((x0 + 3, y0 + 1, cx, y0 + 1), fill=f(M2))
        vy = y0 + h // 3; d.rectangle((x0 + 1, vy, x1 - 1, vy + 3), fill=(8, 8, 26, 255)); d.rectangle((x0 + 2, vy + 1, x1 - 2, vy + 2), fill=on)
        for q in range(-2, 3, 2): d.line((cx + q, y1 - 5, cx + q, y1 - 3), fill=f(M0))
        d.line((x1 - 2, 0, x1 - 2, y0), fill=f(M1))
    elif kind == 1:                                 # boxy, two square eyes, grille
        d.rectangle((x0, y0, x1, y1 - 1), fill=f(M0)); d.rectangle((x0 + 1, y0, x1 - 1, y1 - 3), fill=f(M1)); d.line((x0 + 1, y0, x1 - 2, y0), fill=f(M2)); d.line((x0 + 1, y0, x0 + 1, y1 - 4), fill=f(M2, .8))
        ey = y0 + h // 3
        for q in (cx - 3, cx + 3): d.rectangle((q - 2, ey - 1, q + 1, ey + 2), fill=(8, 8, 26, 255)); d.rectangle((q - 1 + (look > 0), ey, q + (look > 0), ey + 1), fill=on)
        d.rectangle((x0 + 3, y1 - 6, x1 - 3, y1 - 4), fill=(8, 8, 26, 255))
        for q in range(x0 + 4, x1 - 3, 2): d.line((q, y1 - 6, q, y1 - 4), fill=f(M2))
        d.rectangle((x0 - 2, ey, x0 - 1, ey + 3), fill=f(M0)); d.rectangle((x1 + 1, ey, x1 + 2, ey + 3), fill=f(M0)); d.line((cx, 1, cx, y0), fill=f(M1)); d.point((cx, 0), fill=on)
    else:                                           # round drone, one eye
        d.ellipse((x0, y0, x1, y1 - 1), fill=f(M0)); d.ellipse((x0 + 1, y0, x1 - 1, y1 - 3), fill=f(M1)); d.arc((x0 + 2, y0 + 1, x1 - 2, y1 - 4), 180, 300, fill=f(M2))
        ey = y0 + h // 2 - 1; r = max(2, w // 4); d.ellipse((cx - r - 1, ey - r - 1, cx + r + 1, ey + r + 1), fill=(8, 8, 26, 255)); d.ellipse((cx - r + 1 + look, ey - r + 1, cx + r - 1 + look, ey + r - 1), fill=on)
        d.line((cx - 2, y1 - 3, cx + 2, y1 - 3), fill=f(M0))
    return im
def crowd(x0, x1, seed):
    r = random.Random(seed); lay = Image.new('RGBA', (W, H), (9, 9, 30, 255)); d = ImageDraw.Draw(lay)
    for q in range(26):                             # cables behind them
        x, y = r.randint(x0, x1), r.randint(0, H); d.line((x, y, x + r.randint(-14, 14), y + 30), fill=(26, 24, 66, 255), width=2)
    for w0, dy, k in ((11, 16, .36), (15, 24, .66)):
        for row, y in enumerate(range(-8, H, dy)):
            for x in range(x0 - w0 + (row % 2) * w0 // 2 - 4, x1 + 2, w0 + 6):
                lit = r.choice((CY, CY, MG, VI)) + (255,) if OPEN else None
                if lit and k < .5: lit = tuple(int(v * .62) for v in lit[:3]) + (255,)
                s = bot(w0 + r.choice((-1, 0, 1)), k * r.uniform(.85, 1.08), r.randrange(3), lit, r.choice(((1, 1, 1), (.8, .95, 1.1), (1.08, .85, 1.08))), r.choice((-1, 0, 1)))
                lay.paste(s, (x + r.randint(-2, 2), y + r.randint(-2, 2)), s)
    A = np.asarray(lay, np.float32)[..., :3]
    reg = ((xx >= x0) & (xx <= x1))[..., None].astype(np.float32)
    lit = ((A.max(-1) > 239))[..., None].astype(np.float32) * reg
    edge = np.clip(np.minimum(np.abs(xx - TL), np.abs(xx - TR)) / 14, .4, 1)[..., None]
    gfx.img = gfx.img * (1 - reg) + reg * A * np.maximum(edge, lit)
    if OPEN:
        for c in (CY, MG, VI):
            add_glow(((np.abs(A - C(c)).sum(-1) < 4)[..., None] * reg).astype(np.float32), c, 1.7, .8)
gfx.img[:] = C((9, 9, 28))
crowd(0, TL - 2, 5); crowd(TR + 2, W - 1, 11)

# ------------------------------------------------------------------ playfield: night city over a wet neon street, etched like a circuit board
tmask = mask(lambda d, s: d.rounded_rectangle(s(TL, 0, TR, H + 40), radius=TOPR * SS, fill=255))
pmask = mask(lambda d, s: d.rounded_rectangle(s(TL + 3, 3, TR - 3, H + 40), radius=(TOPR - 3) * SS, fill=255))
HZ = 222
stops = [(0, (12, 16, 62)), (.3, (24, 24, 98)), (.52, (62, 30, 132)), (HZ / 320, (150, 40, 150)), (HZ / 320 + .01, (30, 14, 74)), (1, (18, 10, 52))]
t = np.clip(yy / 320, 0, 1); pf = np.zeros((H, W, 3), np.float32)
for i in range(3): pf[..., i] = np.interp(t, [a for a, _ in stops], [c[i] for _, c in stops])
pf *= (.78 + .44 * noise(5, 5, 4))[..., None]
comp(tmask, (60, 66, 110)); comp(pmask, pf)
q = random.Random(21)
def city(base, col, wmin, wmax, hmin, hmax, win, k):
    x = 80
    while x < 280:
        w = q.randint(wmin, wmax); h = q.randint(hmin, hmax); y = base - h
        b = np.zeros((H, W, 1), np.float32); b[max(0, y):HZ, x:x + w] = 1
        st = q.randrange(3)
        if st == 0: b[y - 3:y, x + 2:x + w - 2] = 1
        if st == 1: b[y - 9:y, x + w // 2] = 1
        b *= pmask; v = np.clip((yy - y) / 90, 0, 1)[..., None]
        comp(b * k, C(col) * (1 - v * .3) + C((120, 40, 140)) * v * .5)
        e = np.zeros((H, W, 1), np.float32); e[max(0, y):HZ, x] = 1; comp(e * pmask * .22, (120, 170, 255))
        wc = q.choice(((90, 210, 255), (255, 110, 210), (170, 130, 255)))
        for wy in range(y + 4, HZ - 2, 4):
            for wx in range(x + 2, x + w - 2, 3):
                if q.random() < win: gfx.img[wy, wx] = gfx.img[wy, wx] * .45 + C(wc) * .5 * pmask[wy, wx]
        x += w + q.choice((0, 0, 1))
city(HZ, (44, 44, 140), 12, 22, 90, 160, .2, .7)
city(HZ, (20, 18, 72), 14, 26, 40, 112, .3, .9)
# wet street: perspective grid + reflections
g_ = np.zeros((H, W, 1), np.float32)
for k in range(-9, 10): g_ = np.maximum(g_, line([(CX + k * 9, HZ), (CX + k * 38, 330)], .8))
for k in range(9):
    y = HZ + 100 * ((k + FR) / 9) ** 2.1; g_ = np.maximum(g_, line([(82, y), (280, y)], .8) * min(1, .3 + k * .12))
g_ *= pmask; comp(g_ * .55, (190, 50, 220)); add_glow(g_, (170, 30, 220), 2, .35)
for x, c_ in ((96, CY), (124, MG), (166, VI), (205, CY), (240, MG), (264, BL)):
    a = np.exp(-((xx - x) / 5) ** 2) * np.clip((yy - HZ) / 8, 0, 1) * np.exp(-(yy - HZ) / 34) * (.75 + .25 * np.sin(yy * 1.9 + x))
    gfx.img = gfx.img + (a[..., None] * pmask) * C(c_) * .34
hz = line([(82, HZ), (280, HZ)], 1.) * pmask; comp(hz * .8, MG); add_glow(hz, MG, 3, .6)
# circuit traces, with data pulses running along them
def trace(pts, col, ph, vias=True):
    a = line(pts, 1.1) * pmask; comp(a * .62, tuple(v * .72 for v in col)); add_glow(a, col, 1.6, .22)
    if vias:
        for p in (pts[0], pts[-1]): comp(ring(*p, 2.4, 1.1) * pmask * .85, col)
trace([(158, 12), (158, 28), (150, 36), (150, 74), (166, 90), (166, 104)], CY, .1)
trace([(164, 10), (164, 32), (157, 39), (157, 70), (178, 91)], BL, .55)
trace([(104, 82), (104, 96), (96, 104)], VI, .3)
trace([(112, 120), (120, 128), (120, 152), (132, 164), (132, 178)], CY, .7)
trace([(108, 126), (114, 132), (114, 166), (122, 174), (122, 184)], VI, .2)
trace([(206, 92), (213, 99), (213, 134), (207, 140)], BL, .0)
trace([(272, 160), (272, 184), (264, 192)], CY, .8)
trace([(224, 176), (234, 186), (234, 206), (242, 214)], VI, .6)

# ------------------------------------------------------------------ parts
def wall(pts, w=3.4, c_=CY):
    a = line(pts, w); shadow(a, (1, 2), 1.2, .6); steel(a, .8, 2.6); neon(line(pts, .9), c_, 1.6, .6, .5)
def stud(x, y, r, c_=CY):
    a = ell(x, y, r); shadow(a, (1, 2), 1); comp(a, sphere_shade(x, y, r * 1.15, (150, 160, 205), (255, 255, 255))); add_glow(a, c_, 2, .25)
def lamp(x, y, r, col, on=True):
    a = ell(x, y, r); comp(ell(x, y, r + .9), (16, 14, 44))
    if on: comp(a, sphere_shade(x, y, r * 1.4, col, (255, 255, 255))); add_glow(a, col, r + 1.5, .9)
    else: comp(a, tuple(int(c * .28) for c in col))

# plunger lane
wall([(PL0 - 1, 324), (PL0 - 1, 70)], 3)
comp(mask(lambda d, s: d.rectangle(s(PL0 + 1, 64, PL1 - 1, 320), fill=255)) * .8, (10, 10, 40))
for k in range(12):
    y = 84 + k * 13; lit = (11 - k - round(FR * 12)) % 4 == 0; f = k / 11; c_ = tuple(int(a * f + b * (1 - f)) for a, b in zip(CY, MG))
    a = line([(PL0 + 3, y + 3), ((PL0 + PL1) / 2, y), (PL1 - 3, y + 3)], 1.4); comp(a, c_ if lit else tuple(v * .55 for v in c_)); add_glow(a, c_, 1.5, 1.1 if lit else .15)

# HEX BUMPERS, upper right, each with its own icon
def bump(cx, cy, r, col, icon, hit, a0):
    add_glow(ell(cx, cy, r), col, 7, .55 + .7 * hit)
    o = poly(hexa(cx, cy, r, a0)); shadow(o, (2, 4), 2.2, .75); steel(o, 1.2, 3.4)
    comp(poly(hexa(cx, cy, r * .82, a0)), (12, 10, 42))
    neon(loop(hexa(cx, cy, r * .8, a0), 1.7), col, 2.4, .8 + hit)
    i_ = poly(hexa(cx, cy, r * .56, a0)); g = np.clip(np.hypot(xx + .5 - cx, yy + .5 - cy) / r / .6, 0, 1)[..., None]
    comp(i_, C(col) * (.75 - .5 * g + .5 * hit)); comp(loop(hexa(cx, cy, r * .58, a0), .7) * .8, tuple(v * .8 for v in col))
    comp(line([P(cx, cy, r * .93, a0 + k * tau / 6) for k in (3, 4)], .7) * .9, (255, 255, 255))
    for m in icon(cx, cy, r): comp(np.roll(m, 1, 0) * .6, (6, 6, 30)); comp(m, WH); add_glow(m, col, 1.8, .7)
def bolt(x, y, r): return [poly([(x + 1.8, y - 7), (x - 4.4, y + 1), (x - .4, y + 1), (x - 1.8, y + 7), (x + 4.4, y - 1.4), (x + .4, y - 1.4)])]
def chip(x, y, r): return [np.maximum.reduce([rr(x - 3.6, y - 3.6, x + 3.6, y + 3.6, .6, 1.3), rr(x - 1.2, y - 1.2, x + 1.2, y + 1.2, .3)] + [line([(x + a, y + s_ * 3.6), (x + a, y + s_ * 6)], 1) for a in (-2, 2) for s_ in (-1, 1)] + [line([(x + s_ * 3.6, y + a), (x + s_ * 6, y + a)], 1) for a in (-2, 2) for s_ in (-1, 1)])]
def cam(x, y, r):
    u = 0; return [np.maximum(poly([(x - 7, y), (x - 3.4, y - 3.6), (x + 3.4, y - 3.6), (x + 7, y), (x + 3.4, y + 3.6), (x - 3.4, y + 3.6)]) - ell(x, y, 2.9), ell(x + .9 * math.cos(u), y + .6 * math.sin(u), 1.6))]
bump(190, 34, 15.5, CY, bolt, .2, tau / 12)
bump(241, 46, 17, MG, cam, .2, 0)
bump(203, 70, 14, VI, chip, .2, tau / 12)

# THE GATE: a data portal, upper left
def gate():
    cap = poly([(GX - 13, GY - 21), (GX, GY - 29), (GX + 13, GY - 21)]); shadow(cap, (2, 4), 2, .6); steel(cap, 1, 3); lamp(GX, GY - 24.6, 1.6, CY if OPEN else (255, 40, 80))
    o = poly(hexa(GX, GY, GR + 4)); shadow(o, (2, 4), 2.5, .8); steel(o, 1.4, 3.8)
    in_ = poly(hexa(GX, GY, GR)); comp(in_, (4, 4, 22))
    if OPEN:
        add_glow(o, MG, 13, 1.0); add_glow(o, CY, 7, .7)
        dx, dy = xx + .5 - GX, yy + .5 - GY; d_ = np.hypot(dx, dy) + .01; an = np.arctan2(dy, dx)
        sw = .5 + .5 * np.sin(an * 3 + np.log(d_) * 5 + tau * FR); u = np.clip(d_ / GR, 0, 1)[..., None]
        col = (C(CY) * sw[..., None] + C(MG) * (1 - sw[..., None])) * (.55 + .55 * u); comp(in_, col)
        for k in range(4):                          # hexagons rushing out of the core
            f = ((k + FR) / 4); comp(loop(hexa(GX, GY, 2 + (GR - 3) * f ** 1.6, .5 * (1 - f)), .7 + f) * in_ * f, WH)
        core = np.exp(-(d_ / 6.5) ** 2)[..., None]; gfx.img = gfx.img * (1 - core) + C((255, 255, 255)) * core
        neon(loop(hexa(GX, GY, GR + 1), 1.8), CY, 3, 1.1)
    else:
        for k in range(6):                          # six shutter blades, locked
            a, b = P(GX, GY, GR, k * tau / 6), P(GX, GY, GR, (k + 1) * tau / 6); bl = poly([a, b, (GX, GY)]) * in_
            v = .5 + .5 * math.cos((k + .5) * tau / 6 + 2.2); comp(bl, C((34, 36, 78)) * (.55 + .9 * v)); comp(line([a, (GX, GY)], 1.) * in_, (6, 6, 24)); comp(line([(a[0] - .8, a[1] - .8), (GX - .8, GY - .8)], .6) * in_ * .5, (140, 150, 210))
        pu = .85
        for y in (-13, 13): neon(line([(GX - 13, GY + y), (GX + 13, GY + y)], 1.2) * in_, (255, 40, 80), 2, .7 * pu)
        c0 = ell(GX, GY, 8.6); steel(c0, .8, 3); comp(ell(GX, GY, 7), (16, 8, 30)); neon(ring(GX, GY, 7.4, 1), (255, 40, 80), 2.5, .9 * pu)
        lk = np.maximum(rr(GX - 3.4, GY - .6, GX + 3.4, GY + 4.4, .8), mask(lambda d, s: d.arc(s(GX - 2.6, GY - 4.8, GX + 2.6, GY + 1.6), 180, 360, fill=255, width=int(1.3 * SS)))); comp(lk, (255, 120, 140)); add_glow(lk, (255, 40, 80), 2, .8); comp(ell(GX, GY + 1.6, .9), (30, 4, 20))
        neon(loop(hexa(GX, GY, GR + 1), 1.3), (255, 40, 80), 2, .5 * pu)
    for k in range(6): stud(*P(GX, GY, GR + 3, k * tau / 6), 1.9, CY if OPEN else (255, 40, 80))

# HOLOGRAM RAMP: a glass S-curve through the middle of the table, up into the portal
def bez(t):
    a = 1 - t; return tuple(a**3 * RB[0][i] + 3 * a*a*t * RB[1][i] + 3 * a*t*t * RB[2][i] + t**3 * RB[3][i] for i in (0, 1))
def nrm(t):
    p, r_ = bez(max(0, t - .01)), bez(min(1, t + .01)); dx, dy = r_[0] - p[0], r_[1] - p[1]; L = math.hypot(dx, dy); return -dy / L, dx / L
def side(sg, w, t0=0, t1=1, n=30): return [(bez(t)[0] + sg * nrm(t)[0] * w, bez(t)[1] + sg * nrm(t)[1] * w) for t in np.linspace(t0, t1, n)]
def ramp(chase):
    """chase: which chevron is lit, 5 for all of them"""
    sm = poly(side(1, HW_) + side(-1, HW_)[::-1]); sh = np.roll(np.roll(blur(sm, 2.5), 7, 0), 4, 1) * pmask; comp(sh * .5, (2, 2, 18))
    v = np.clip((yy - 74) / 120, 0, 1)[..., None]; col = C(CY) * v + C(MG) * (1 - v)
    comp(sm * .34, col * .75); add_glow(sm, (90, 90, 255), 7, .22)
    N = 15
    for k in range(N):                              # light bars streaming up
        t_ = (k + chase * .6) % N / N; b = line([side(1, HW_ - 1.5, t_, t_, 1)[0], side(-1, HW_ - 1.5, t_, t_, 1)[0]], .8); comp(b * .6, col); add_glow(b, (120, 160, 255), 1.4, .25)
    for k in range(5):                              # chevrons
        t_ = .10 + k * .19; n_, c = nrm(t_), bez(t_); f_ = bez(min(1, t_ + .055)); on = chase == 5 or k == chase
        ch = line([(c[0] + n_[0] * 5, c[1] + n_[1] * 5), f_, (c[0] - n_[0] * 5, c[1] - n_[1] * 5)], 1.9); comp(ch * (1 if on else .45), WH); add_glow(ch, CY, 2.4, 1. if on else .1)
    for sg in (1, -1):
        e = line(side(sg, HW_), 2.1); comp(e, col); comp(line(side(sg, HW_), .8) * .75, (255, 255, 255)); add_glow(e, (110, 130, 255), 2.5, .8)
    for sg in (1, -1): stud(*side(sg, HW_, 0, 0, 1)[0], 3)
gate()

# THE MAINFRAME: hack it to lock balls
MX0, MY0, MX1, MY1 = 220, 92, 270, 135
def mainframe():
    rf = poly([(277, 75), (222, 89.5), (222, 98), (277, 98)]); shadow(rf, (2, 4), 2, .6); comp(rf, (14, 12, 44))      # a slanted housing over it: the ball rolls off to the left
    for k in range(5): comp(line([(230 + k * 10, 99), (232 + k * 10, 87 - k * 2.6)], 1.6), (52, 44, 110) if k % 2 else (90, 36, 130))
    e = line([(278, 75.5), (222.5, 90)], 3.6); steel(e, .9, 3); neon(line([(277, 75.4), (223, 89.6)], 1), MG, 2, .7)
    comp(rr(266, 100, 278, 137, 1), (20, 18, 54)); steel(line([(268, 136), (278, 136)], 3), .8, 2.6)
    add_glow(rr(MX0, MY0, MX1, MY1, 4), (50, 90, 255), 9, .5)
    o = np.maximum(rr(MX0, MY0, MX1, MY1, 4), rr(MX0 + 9, MY1 - 3, MX1 - 9, MY1 + 7, 2)); shadow(o, (3, 5), 3, .8); steel(o, 1.6, 4.4)
    for sg, x in ((-1, MX0), (1, MX1)):             # cooling fins
        for j in range(4): f = rr(x - 2.6, MY0 + 7 + j * 8, x + 2.6, MY0 + 11 + j * 8, 1); steel(f, .7, 2.4)
    sx0, sy0, sx1, sy1 = MX0 + 5, MY0 + 5, MX1 - 5, MY1 - 6
    comp(rr(sx0 - 1.5, sy0 - 1.5, sx1 + 1.5, sy1 + 1.5, 3), (6, 6, 24))
    s_ = rr(sx0, sy0, sx1, sy1, 2); g = np.clip(np.hypot((xx - 244) / 26, (yy - 113) / 20), 0, 1)[..., None]
    comp(s_, C((16, 74, 128)) * (1 - g) + C((6, 20, 58)) * g)
    r = random.Random(8)                            # code rain either side
    for x in list(range(sx0 + 2, sx0 + 8, 3)) + list(range(sx1 - 7, sx1 - 1, 3)):
        ph = r.random()
        for y in range(sy0 + 2, sy1 - 2, 2):
            f = ((y - sy0) / 32 - FR * 1 - ph) % 1
            if r.random() < .75: gfx.img[y, x] = C((60, 255, 210)) * (.25 + .75 * f ** 3)
    # access icon: a glitch skull
    sk = ["..#########..", ".###########.", "#############", "#############", "##...###...##", "##...###...##", "##...###...##", "######.######", ".####...####.", "..#########..", "..#.##.##.#..", "..#.##.##.#.."]
    gl = 1 if .3 < FR < .42 else 0
    pix(sk, 238 - 1 - gl, 99, MG, 0, .75); pix(sk, 238 + 1 + gl, 99, CY, 0, .75); pix(sk, 238, 99, WH, .5)
    for ex in (240, 247):
        pix(["#"], ex + 1 , 104, (255, 60, 120), 1.6)
    for k in range(10):                             # hack progress
        n_ = 10 if SPELL else BARS; c_ = YE if k < n_ else (30, 60, 100); a = rr(sx0 + 2.4 + k * 3.55, 116, sx0 + 5 + k * 3.55, 120, .2); comp(a, c_)
        if k < n_: add_glow(a, YE, 1.5, .4)
    sc = ((yy % 3) < 1)[..., None] * s_; comp(sc * .22, (0, 0, 20)); comp(poly([(sx0, sy0), (sx0 + 15, sy0), (sx0 + 4, sy1), (sx0, sy1)]) * s_ * .1, (255, 255, 255))
    neon(rr(sx0 - 1, sy0 - 1, sx1 + 1, sy1 + 1, 2.6, 1.), CY, 2.4, .7)
    sl = rr(234, 134.5, 254, 143, 3); steel(rr(232.5, 133, 255.5, 144.5, 4), 1, 3); comp(sl, (4, 4, 16)); c_ = (70, 255, 170) if SPELL else (255, 40, 80)
    neon(rr(234, 134.5, 254, 143, 3, 1.1), c_, 2.4, 1. if SPELL else .5)
mainframe()

# H-A-C-K keycap targets
for k, (ch, c_) in enumerate(zip('HACK', (CY, CY, MG, MG))):
    x, y = KEYS[k]; on = ON or SPELL
    o = rr(x - 6, y - 7, x + 6, y + 6.5, 2); shadow(o, (2, 3), 1.6, .7); steel(o, .9, 3)
    f = rr(x - 4.6, y - 6, x + 4.6, y + 3.8, 1.4); comp(f, tuple(v * (.62 if on else .16) for v in c_)); neon(rr(x - 4.6, y - 6, x + 4.6, y + 3.8, 1.4, .9), c_ if on else tuple(v * .5 for v in c_), 2.2, .8 if on else .05, .2)
    pix([r_.replace('0', '.').replace('1', '#') for r_ in gfx.FONT[ch]], round(x - 2.5), round(y - 4.5), WH if on else (130, 130, 170), .3 if on else 0)

# NEON SIGN on the left wall ("neon" in katakana): the ball kicks off it
def sign():
    pts = [(82, 104), (98, 113), (103, 119), (103, 168), (98, 174), (82, 184)]
    o = poly(pts); shadow(o, (3, 4), 2, .7); steel(o * pmask, 1.2, 3.2); i_ = poly([(82, 108), (96, 116), (100, 121), (100, 166), (96, 171), (82, 180)]) * pmask; comp(i_, (22, 8, 48))
    fl = 1
    for y0, c_, st in ((121, MG, [[(6, 0), (7.4, 2)], [(1, 3.5), (12, 3.5), (6.5, 8.5), (1, 11)], [(6.8, 8), (6.8, 14)], [(8.6, 8), (12, 10.6)]]),
                       (138, CY, [[(1, 3.6), (12.4, 3.6)], [(8.6, 0), (8.6, 13), (6.4, 12.4)], [(8.4, 4), (1.4, 11.6)]]),
                       (155, MG, [[(1.6, 1.4), (5.2, 4)], [(1.6, 12), (7.6, 9.4), (12.2, 2.6)]])):
        a = np.maximum.reduce([line([(85.2 + x * 1.02, y0 + y * .98) for x, y in s_], 1.9) for s_ in st]); neon(a, c_ if fl == 1 or c_ != MG else tuple(v * .5 for v in c_), 2.4, 1.1 * fl)
    neon(line([(83, 105.5), (97.6, 114), (102, 119.6), (102, 167.4), (97.6, 173), (83, 182.5)], 1.7), VI, 2.6, 1.0)
sign()

# JACK-IN port: kick hole, lower left
def port(cx, cy):
    cb = line([(82, cy + 17), (92, cy + 16), (99, cy + 11), (cx - 3, cy + 5)], 3.2) * pmask; shadow(cb, (1, 3), 1.4, .6); solid(cb, (88, 40, 160), (220, 160, 255), (24, 10, 60), .8, 3)
    o = ell(cx, cy, 9.6); shadow(o); steel(o, 1.1, 3.6); comp(ell(cx, cy, 7), (8, 6, 26)); comp(ell(cx, cy + .6, 5), (2, 2, 10)); neon(ring(cx, cy, 7.4, 1.4), MG, 2.6, 1.1)
    for k in range(6): a = P(cx, cy, 4.6, k * tau / 6); comp(ell(*a, .8), YE); add_glow(ell(*a, .8), YE, 1.2, 1)
port(110, 202)

# HOLOGRAM CUBE bumper, spinning over its projector
def cube(cx, cy, s):
    pr = ell(cx, cy + 12, 8.4); pr = mask(lambda d, q_: d.ellipse(q_(cx - 9, cy + 8, cx + 9, cy + 15.5), fill=255)); shadow(pr, (2, 3), 1.6); steel(pr, 1, 3)
    neon(mask(lambda d, q_: d.ellipse(q_(cx - 6, cy + 9.4, cx + 6, cy + 13.8), outline=255, width=int(1.2 * SS))), CY, 2.4, 1)
    be = poly([(cx - 5, cy + 11), (cx + 5, cy + 11), (cx + 11, cy - 10), (cx - 11, cy - 10)]); comp(be * np.clip((yy - cy + 14) / 26, 0, 1)[..., None] * .3, CY)
    a = FR * tau / 4 + .45; V = []
    for X in (-1, 1):
        for Y in (-1, 1):
            for Z in (-1, 1):
                x, z = X * math.cos(a) - Z * math.sin(a), X * math.sin(a) + Z * math.cos(a); y = Y * .92; V.append((cx + x * s, cy - 2 + (y * .9 + z * .34) * s, z))
    fc = np.zeros((H, W, 1), np.float32); hull = [(0, 1, 3, 2), (4, 5, 7, 6), (0, 1, 5, 4), (2, 3, 7, 6), (0, 2, 6, 4), (1, 3, 7, 5)]
    for f in hull: comp(poly([V[i][:2] for i in f]) * .17, (120, 120, 255))
    for i in range(8):
        for j in range(i + 1, 8):
            if bin(i ^ j).count('1') == 1:
                e = line([V[i][:2], V[j][:2]], 1.3); near = V[i][2] + V[j][2] > 0; c_ = (190, 250, 255) if near else (150, 90, 255); comp(e * (1 if near else .7), c_); add_glow(e, CY if near else VI, 2, .5)
cube(152, 204, 6.6)

# power-cell hole (extra ball), right
def cell(cx, cy):
    o = ell(cx, cy, 9.6); shadow(o); steel(o, 1.1, 3.6); comp(ell(cx, cy, 7), (4, 14, 30)); neon(ring(cx, cy, 7.4, 1.4), (70, 255, 170), 2.6, .9)
    ic = np.maximum(rr(cx - 3, cy - 3.4, cx + 3, cy + 4.6, .8, 1.), rr(cx - 1.2, cy - 5, cx + 1.2, cy - 3, .2)); comp(ic, (225, 255, 240))
    n = 3
    for k in range(3): comp(rr(cx - 1.7, cy + 1.9 - k * 2.1, cx + 1.7, cy + 3.3 - k * 2.1, .1), (70, 255, 170) if k < n else (16, 60, 60))
cell(256, 205)

# a wedge over the right outlane
wd = poly([(278, 206.5), (264.8, 222), (278, 237.5)]); shadow(wd, (2, 3), 1.8, .6); steel(wd, 1.2, 3.2); comp(poly([(277, 211), (268, 222), (277, 233)]), (30, 10, 56)); neon(line([(276.5, 210.5), (267.4, 222), (276.5, 233.5)], 1.5), MG, 2.2, .9)

# laser slings, rails, outlanes
LOW = 26
for sg in (1, -1):
    m = (lambda x: x) if sg == 1 else (lambda x: 2 * CX - x); c_ = CY if sg == 1 else MG
    A_, B_, D_ = (m(113), 243), (m(113), 262), (m(131), 272)
    tri = poly([A_, B_, D_]); shadow(tri, (2, 3), 1.8, .6); comp(tri, (24, 20, 74)); comp(loop([A_, B_, D_], 1.4), (110, 120, 170))
    for f in (.35, .7): comp(line([(m(113), 243 + 24 * f), (m(113 + 17 * f), 243 + 27 * f)], .8) * tri * .9, c_)
    neon(line([A_, D_], 2.2), c_, 2.8, 1.1)
    for p in (A_, B_, D_): stud(*p, 2.4, c_)
    p0, p1 = (m(96), 246 + LOW), (m(134), 268 + LOW)
    o = line([p0, p1], 7.4); shadow(o, (1, 2), 1.4, .6); solid(o, (30, 30, 62), (150, 160, 210), (8, 8, 24), 1, 2.8); neon(line([p0, p1], 1.6), c_, 2, .8)
    wall([(m(97), 214 + LOW), (m(97), 247 + LOW)], 2.6, c_); stud(m(97), 240, 2.8, c_)
    lamp(m(90.5), 252, 2, (90, 255, 170), ON)
    kb = rr(m(90.5) - 4, 308, m(90.5) + 4, 312, 1); steel(kb, .8, 2.4)

# ------------------------------------------------------------------ the android, pixel sprite above the flippers (background only)
def girl():
    SW, SH_ = 76, 56
    im = Image.new('RGBA', (SW, SH_), (0, 0, 0, 0)); d = ImageDraw.Draw(im); c = 38
    X = lambda x, sg: c + sg * x
    M0, M1, M2, M3 = (52, 56, 112, 255), (104, 114, 176, 255), (170, 184, 230, 255), (232, 240, 255, 255)
    K0, K1, K2 = (98, 16, 110, 255), (214, 36, 164, 255), (255, 120, 214, 255)
    N_, NC = (10, 8, 30, 255), CY + (255,)
    S0, S1, S2 = (150, 84, 140, 255), (232, 168, 186, 255), (255, 214, 214, 255)
    D0, D1 = (34, 26, 84, 255), (92, 74, 190, 255)
    for sg in (-1, 1):                                  # cables sweeping out and up, plugs glowing at the ends
        for k, (dx, dy, bend) in enumerate(((21, -13, 7), (23, -2, 7), (21, 9, 6))):
            pts = [(X(13 + dx * u, sg), 25 + k * 3 + dy * u + bend * math.sin(u * math.pi)) for u in np.linspace(0, 1, 12)]
            d.line(pts, fill=D0, width=5); d.line([(x, y - 1) for x, y in pts], fill=D1, width=2)
            for i in (3, 6): d.line((pts[i][0], pts[i][1] - 2, pts[i][0], pts[i][1] + 2), fill=M2)
            ex, ey = pts[-1]; d.rectangle((ex - 2, ey - 2, ex + 2, ey + 2), fill=M1); d.rectangle((ex - 1, ey - 1, ex + 1, ey + 1), fill=NC if k % 2 == 0 else MG + (255,))
    d.polygon([(c - 17, 20), (c - 12, 7), (c - 3, 2), (c + 6, 3), (c + 15, 9), (c + 17, 20), (c + 17, 42), (c + 11, 45), (c - 12, 45), (c - 19, 41)], fill=K0)     # neon bob
    d.polygon([(c - 15, 20), (c - 11, 8), (c - 3, 4), (c + 5, 5), (c + 13, 10), (c + 15, 20), (c + 15, 38), (c + 11, 40), (c - 11, 40), (c - 17, 39)], fill=K1)
    face = [(c - 10, 16), (c + 10, 16), (c + 11, 30), (c + 8, 40), (c + 3, 46), (c - 3, 46), (c - 8, 40), (c - 11, 30)]
    d.polygon(face, fill=S1); d.polygon([(c - 10, 18), (c - 1, 18), (c - 1, 36), (c - 6, 37), (c - 10, 29)], fill=S2)
    d.polygon([(c + 1, 16), (c + 10, 16), (c + 11, 30), (c + 8, 40), (c + 3, 46), (c + 1, 46)], fill=M1)                       # chrome half
    d.polygon([(c + 2, 18), (c + 9, 18), (c + 9, 23), (c + 2, 23)], fill=M2); d.polygon([(c + 9, 30), (c + 11, 30), (c + 8, 40), (c + 3, 46), (c + 5, 39)], fill=M0)
    d.line((c + 1, 17, c + 1, 45), fill=N_); d.line((c + 3, 34, c + 8, 34), fill=M0); d.line((c + 8, 34, c + 9, 30), fill=M0); d.point((c + 4, 41), fill=M3); d.point((c + 3, 20), fill=M3)
    d.polygon([(c - 15, 21), (c - 11, 8), (c - 2, 5), (c + 8, 7), (c + 13, 14), (c + 6, 16), (c - 1, 19), (c - 9, 22), (c - 12, 33)], fill=K1)                       # fringe
    for p in ([(c - 13, 20), (c - 9, 11), (c - 2, 7)], [(c - 9, 20), (c - 3, 13), (c + 5, 9)], [(c - 15, 26), (c - 15, 37)], [(c + 14, 17), (c + 14, 34)]): d.line(p, fill=K2, width=1)
    d.rectangle((c - 8, 26, c - 3, 29), fill=M3); d.rectangle((c - 6, 26, c - 4, 29), fill=(150, 60, 240, 255)); d.point((c - 5, 27), fill=N_); d.line((c - 9, 25, c - 3, 25), fill=N_); d.point((c - 9, 24), fill=N_); d.line((c - 8, 22, c - 3, 23), fill=K0)
    d.rectangle((c + 3, 24, c + 9, 30), fill=N_); d.rectangle((c + 4, 25, c + 8, 29), fill=(20, 90, 140, 255)); d.rectangle((c + 5, 26, c + 7, 28), fill=NC); d.point((c + 6, 27), fill=(255, 255, 255, 255))
    d.line((c, 30, c - 1, 33), fill=S0); d.line((c - 1, 34, c, 34), fill=S0)
    d.line((c - 5, 38, c, 38), fill=(190, 20, 110, 255)); d.line((c - 4, 39, c, 39), fill=(255, 70, 160, 255)); d.point((c - 6, 37), fill=(190, 20, 110, 255))
    for q_ in range(c + 2, c + 7, 2): d.line((q_, 37, q_, 39), fill=NC)
    d.point((c - 8, 34), fill=MG + (255,)); d.point((c - 7, 34), fill=MG + (255,)); d.line((c - 1, 44, c + 2, 44), fill=S0)
    for sg in (-1, 1):                                  # headset
        a, b = sorted((X(14, sg), X(19, sg))); d.rectangle((a, 21, b, 34), fill=M0); d.rectangle((a + 1, 22, b - 1, 32), fill=M2); d.rectangle((a + 2, 24, b - 2, 30), fill=NC)
    d.arc((c - 18, 1, c + 18, 42), 200, 340, fill=M0, width=3); d.arc((c - 17, 2, c + 17, 41), 205, 335, fill=M2, width=1)
    A = np.asarray(im).copy(); al = A[..., 3] > 0; gr = np.zeros_like(al)
    for ax, ay in ((1, 0), (-1, 0), (0, 1), (0, -1)): gr |= np.roll(np.roll(al, ay, 0), ax, 1)
    A[gr & ~al] = (8, 6, 28, 255)
    A = np.asarray(Image.fromarray(A).resize((int(SW * 1.25), int(SH_ * 1.25)), Image.NEAREST)).astype(np.float32)
    hh, ww = A.shape[:2]; x0, y0 = CX - ww // 2, 228
    a = np.zeros((H, W, 1), np.float32); col = np.zeros((H, W, 3), np.float32)
    a[y0:y0 + hh, x0:x0 + ww, 0] = A[:hh, :, 3] / 255; col[y0:y0 + hh, x0:x0 + ww] = A[:hh, :, :3]
    shadow(a, (2, 4), 2.4, .7); add_glow(a, VI, 5, .4); comp(a, col)
    for q_ in (CY, MG): add_glow(a * (np.abs(col - C(q_)).sum(-1) < 6)[..., None], q_, 2.4, 1.0)
# ------------------------------------------------------------------ what the game draws over the table
def flipper(px, py, tx, ty, c_, w=6.2):
    def shape(ww, rt): return mask(lambda d, s: (d.line(s(px, py, tx, ty), fill=255, width=int(ww * SS)), d.ellipse(s(px - ww * .72, py - ww * .72, px + ww * .72, py + ww * .72), fill=255), d.ellipse(s(tx - rt, ty - rt, tx + rt, ty + rt), fill=255)))
    o, i_ = shape(w + 1.8, 2.9), shape(w - .3, 1.9)
    shadow(o, (2, 3), 1.6, .75); comp(o, c_); add_glow(o, c_, 3, .8); solid(i_, (150, 160, 200), (255, 255, 255), (46, 48, 92), .9, 3)
    k_ = lambda f: (px + (tx - px) * f, py + (ty - py) * f); comp(line([k_(.22), k_(.92)], 2), (14, 12, 44)); neon(line([k_(.24), k_(.9)], 1.1), c_, 1.4, .5)
    cp = ell(px, py, 3.7); steel(cp, .8, 2.6); lamp(px, py, 1.5, c_)
def plunger():
    cap = rr(PL0 + 2, 286, PL1 - 2, 300, 3); solid(cap, (190, 40, 210), (255, 190, 255), (60, 10, 90), 1, 3); add_glow(cap, MG, 4, .7)
def silver(cx, cy, r):
    dx, dy = (xx + .5 - cx) / r, (yy + .5 - cy) / r; dz = np.sqrt(np.clip(1 - dx * dx - dy * dy, 0, 1))
    up, dn = np.clip(-dy, 0, 1)[..., None], np.clip(dy, 0, 1)[..., None]
    env = C((250, 252, 255)) * up + C((120, 126, 170)) * dn + C((140, 148, 180)) * (1 - up - dn).clip(0, 1)
    sp = np.clip(dx * -.5 + dy * -.6 + dz * .7, 0, 1) ** 20
    return env * (.7 + .3 * dz[..., None]) + C((255, 255, 255)) * sp[..., None]
_F = {}
def font(z):
    if z not in _F: _F[z] = ImageFont.truetype(os.path.join(FD, 'BarlowCondensed-ExtraBold.ttf'), z)
    return _F[z]
def thud(s, x, y, col, size=20, g=1., maxw=None):
    wid = lambda z: sum(font(z).getlength(q) for q in s)
    while maxw and size > 20 and wid(size) > maxw: size -= 1
    m = Image.new('L', (W * 4, H * 4), 0); d = ImageDraw.Draw(m); cx = (x - wid(size) / 2) * 4
    for q in s: d.text((cx, (y - font(size).getbbox('H')[1]) * 4), q, font=font(size * 4), fill=255); cx += font(size).getlength(q) * 4
    m = np.asarray(m.resize((W, H), Image.BOX), np.float32)[..., None] / 255
    comp(np.roll(np.roll(m, 1, 0), 1, 1) * .9, (4, 4, 20)); v = np.clip((yy - y) / (size * .75), 0, 1)[..., None]
    comp(m, np.clip(C(col) * (1.15 - .35 * v), 0, 255)); add_glow(m, col, 1.8, g * .35)
def box(x0, y0, x1, y1, e):
    comp(rr(x0, y0, x1, y1, 4), C((9, 8, 32)) * .86 + gfx.img * .14); o = rr(x0, y0, x1, y1, 4, 1.2); comp(o, e); add_glow(o, e, 2, .5)
def big(lines, cy, col, edge, glow_, maxw=178, top=58):
    """HAT TRICK! sized words across the table"""
    zs = []
    for s in lines:
        z = top
        while sum(font(z).getlength(q) for q in s) > maxw: z -= 1
        zs.append(z)
    hs = [z * .82 for z in zs]; y = cy - sum(hs) / 2
    for s, z, h in zip(lines, zs, hs):
        m = Image.new('L', (W * 4, H * 4), 0); o = Image.new('L', (W * 4, H * 4), 0); w_ = sum(font(z).getlength(q) for q in s); x = CX - w_ / 2; ty = y - font(z).getbbox('H')[1] + 2
        for q in s:
            ImageDraw.Draw(m).text((x * 4, ty * 4), q, font=font(z * 4), fill=255); ImageDraw.Draw(o).text((x * 4, ty * 4), q, font=font(z * 4), fill=255, stroke_width=11, stroke_fill=255); x += font(z).getlength(q)
        m, o = [np.asarray(q.resize((W, H), Image.BOX), np.float32)[..., None] / 255 for q in (m, o)]
        add_glow(o, glow_, 5, .9); comp(o, edge); v = np.clip((yy - y) / h, 0, 1)[..., None]; comp(m, C((255, 255, 255)) * (1 - v) + C(col) * v); y += h
def ball_over(x, y):                                # over the colour wave: a dark halo keeps the silver easy to follow
    comp(blur(ell(x, y, 8.5), 1.6) * .8, (6, 4, 24)); comp(ell(x, y, 5.2), silver(x, y, 5.2) * 1.12); comp(ring(x, y, 5.6, .9), (255, 255, 255))
def banner(k):
    if k == 0: big(['SYSTEM', 'CRASH!'], 140, (255, 60, 100), (24, 4, 30), (255, 30, 80))
    if k == 1: big(['ACCESS', 'GRANTED'], 160, (60, 255, 170), (4, 26, 34), (30, 255, 170))
    if k == 2: big(['ACCESS', 'DENIED'], 160, (255, 60, 90), (34, 4, 24), (255, 30, 80))
    if k == 3: big(['OVERCLOCK!'], 136, (255, 220, 60), (44, 8, 60), (255, 190, 30))
def bubble(lines, x0, y0, x1, y1, tip):
    a = np.maximum(rr(x0, y0, x1, y1, 5), poly([(x0 + 14, y1 - 2), (x0 + 28, y1 - 2), tip])); o = np.clip(blur(a, 1.1) * 4, 0, 1)
    add_glow(o, CY, 4, .6); comp(o, (10, 8, 34)); comp(a, (226, 250, 255)); y = y0 + 6
    for q in lines:
        m = Image.new('L', (W * 4, H * 4), 0); f = font(17 * 4); ImageDraw.Draw(m).text((((x0 + x1) / 2) * 4 - f.getlength(q) / 2, (y - font(17).getbbox('H')[1]) * 4), q, font=f, fill=255)
        comp(np.asarray(m.resize((W, H), Image.BOX), np.float32)[..., None] / 255, (190, 10, 110)); y += 17

v = np.clip((xx - TL) / (TR - TL), 0, 1)[..., None]
RIM = mask(lambda d, s: d.rounded_rectangle(s(TL, 0, TR, H + 40), radius=TOPR * SS, outline=255, width=int(2.4 * SS))); comp(RIM, C(CY) * (1 - v) + C(MG) * v)
comp(mask(lambda d, s: d.rounded_rectangle(s(TL + .8, .8, TR - .8, H + 40), radius=(TOPR - .8) * SS, outline=255, width=int(.8 * SS))) * .7, (255, 255, 255)); add_glow(RIM * (1 - v), CY, 3, .7); add_glow(RIM * v, MG, 3, .7)

# ------------------------------------------------------------------ HUD, same boxes and type as the other boards
HP, HV, RD, GN = (255, 110, 212), (186, 140, 255), (255, 70, 100), (90, 255, 170)
LX, RX = 41, 334
BOXES = ((8, 18, 76, 64), (6, 70, 76, 115), (6, 206, 76, 240), (6, 246, 78, 296), (TR + 5, 18, W - 10, 64), (TR + 5, 70, W - 6, 160), (TR + 5, 166, W - 6, 214), (TR + 5, 246, W - 10, 296))
box(*BOXES[0], CY); thud('SCORE', 42, 23, CY)
box(*BOXES[1], GN if SPELL else HV)              # spell HACK, then shoot the mainframe's slot
if SPELL:
    if TAG: thud('SHOOT', LX, 74, GN); thud('SLOT', LX, 94, GN)
else:
    thud('SPELL', LX, 74, HV); x = LX - (sum(font(22).getlength(q) for q in 'HACK') + 9) / 2
    for k, q in enumerate('HACK'): w_ = font(22).getlength(q); thud(q, x + w_ / 2, 93, (CY, CY, HP, HP)[k] if ON else (70, 64, 120), 22, 1.2 if ON else 0); x += w_ + 3
box(*BOXES[2], HP); thud('TILT', LX, 210, HP, 20, .5)
for k in range(3): lamp(LX - 10 + k * 10, 231, 2.8, (255, 70, 90), ON)
box(*BOXES[3], CY); thud('LEVEL 4', 42, 251, CY); thud('CYBER', 42, 273, HP, 22, 1., 64)
box(*BOXES[4], CY); thud('HIGH', RX - 2, 23, CY)
box(*BOXES[5], CY if OPEN else RD)
if OPEN:
    if TAG: thud('GATE', RX, 75, CY, 22); thud('OPEN', RX, 96, CY, 22)
    comp(ring(RX, 136, 21, 3), (44, 40, 90))
else:
    thud('GATE', RX, 75, RD, 22, .5); thud('CLOSED', RX, 96, RD, 22, .5)
    k_ = np.maximum(rr(RX - 11, 132, RX + 11, 150, 2.5), mask(lambda d, s: d.arc(s(RX - 7.5, 119, RX + 7.5, 143), 180, 360, fill=255, width=int(3 * SS)))); neon(k_, WH, 2, .3)
    comp(ell(RX, 139, 2.6), (20, 14, 44)); comp(line([(RX, 139), (RX, 145)], 2), (20, 14, 44))
box(*BOXES[6], HV); thud('BONUS', RX, 170, HV, 20, .6)
box(*BOXES[7], CY)
for k in range(3):
    x = RX - 16 + k * 14; a = ell(x, 282, 4.5)
    if ON: comp(a, silver(x, 282, 4.5))
    else: comp(a, (20, 18, 56)); comp(ring(x, 282, 4.5, 1), (90, 90, 150))

cn = Image.new('L', (W * SS, H * SS), 0); ImageDraw.Draw(cn).rounded_rectangle((0, 0, W * SS - 1, H * SS - 1), radius=22 * SS, fill=255)
cn = np.asarray(cn.resize((W, H), Image.BOX), np.float32)[..., None] / 255
if OUT.endswith('.map.npy'):
    # System Overload's colour wave, a word a pixel: where in the wave it is (16 bits, one turn), the swirl's phase (8 bits)
    # and its reach (7 bits, 128 a quarter turn); 0xff......: keep the colour (the panels and the rim)
    dx, dy = xx - 244, yy - 128; d_ = np.hypot(dx, dy); an = np.arctan2(dy, dx)
    w0 = (d_ / 130 % 1 * 65535).astype(np.uint32); ph = ((6 * an + d_ / 24) / tau % 1 * 255).astype(np.uint32); am = (.15 * d_ / (d_ + 45) * 512).astype(np.uint32)
    keep = (RIM[..., 0] > .3) | (cn[..., 0] < .9)
    for b in BOXES: keep |= rr(b[0] - .6, b[1] - .6, b[2] + .6, b[3] + .6, 4)[..., 0] > .3
    np.save(OUT, np.where(keep, 0xff000000, am << 24 | ph << 16 | w0).astype(np.uint32)); sys.exit()
out = np.clip(330 * np.tanh(gfx.img / 330) * 1.08, 0, 255)
out = out * cn
out = out.astype(np.uint8)
if OUT.endswith('.npy'): np.save(OUT, out)
else: Image.fromarray(out).save(OUT)
