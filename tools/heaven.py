# Level 2, Heaven: the table picture, 375 x 320, drawn with numpy + Pillow. gen_assets.py runs it once per layer.
# env: STATE=open|closed  TAG=on|off (GATE OPEN)  LAMPS=on|off  LIT=0..13 (stairs lit)  GLASS=1|0 (targets up)
#      FRS=0..1 (the seraph's turn)  FRH=0..1 (harp strings; -1 at rest)  SAD=1 (angel after a drain)
#      GAME=1 leaves out what the game draws itself (ball, flippers, plunger, numbers)  OUT=file.npy|file.png
import os, sys, math, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import gfx
from gfx import W, H, SS, C, mask, comp, add_glow, noise, xx, yy, ell, poly, line, sphere_shade
OPEN = os.environ.get('STATE', 'open') == 'open'
FR = 0.0
FRS = float(os.environ.get('FRS', '0'))
FRH = float(os.environ.get('FRH', '-1'))
GAME = os.environ.get('GAME', '1') == '1'
ON = os.environ.get('LAMPS', 'off') == 'on'
GLASS = os.environ.get('GLASS', '1') == '1'
SAD = os.environ.get('SAD', '0') == '1'
TAG = os.environ.get('TAG', 'on') == 'on'
OUT = os.environ.get('OUT', 'heaven.png')
FD = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fonts')
TL, TR, PL0, PL1, CX, TOPR = 81, 294, 279, 292, 179, 52
tau = math.tau
GOLD, GOLDHI, GOLDLO = (232, 176, 62), (255, 244, 190), (120, 72, 18)
def P(cx, cy, r, a): return (cx + r * math.cos(a), cy + r * math.sin(a))
def ring(cx, cy, r, w, r2=None):
    r2 = r if r2 is None else r2
    return mask(lambda d, s: d.ellipse(s(cx - r, cy - r2, cx + r, cy + r2), outline=255, width=max(1, int(w * SS))))
def blur(a, r):
    m = Image.fromarray(np.clip(a[..., 0] * 255, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(r))
    return np.asarray(m, np.float32)[..., None] / 255
def shadow(a, off=(2, 3), b=1.8, k=0.55, col=(20, 24, 70)):
    s = np.roll(np.roll(blur(a, b), off[1], 0), off[0], 1) * pmask * k
    comp(s, col)
def emboss(a, r=2.0, k=5.0):
    """light from the upper left on a rounded version of a mask"""
    h = blur(a, r)[..., 0]
    gy_, gx_ = np.gradient(h)
    return np.clip(gx_ * k + gy_ * k * 1.3, -1, 1)[..., None]
def solid(a, base, hi, lo, r=1.2, k=4.0):
    e = emboss(a, r, k)
    comp(a, np.where(e > 0, C(base) * (1 - e) + C(hi) * e, C(base) * (1 + e) - C(lo) * e))
def gold(a, r=1.0, k=3.2): solid(a, GOLD, GOLDHI, GOLDLO, r, k)
def marble(a, r=1.2, k=3.6): solid(a, (226, 226, 240), (255, 255, 255), (118, 124, 176), r, k)
def cloud(blobs, sh=True, tint=(214, 226, 250), lo=(120, 142, 205), hi=(255, 255, 255), r=3.0, clip=None):
    a = np.zeros((H, W, 1), np.float32)
    for x, y, q in blobs: a = np.maximum(a, ell(x, y, q))
    if clip is not None: a = a * clip
    if sh: shadow(a, (2, 4), 2.4, 0.5)
    e = emboss(a, r, 7)
    for x, y, q in blobs:                       # each puff gets its own soft light
        m = ell(x, y, q) * a
        dx, dy = (xx + .5 - x) / q, (yy + .5 - y) / q
        l = np.clip(0.55 - 0.32 * dx - 0.5 * dy, 0, 1)[..., None]
        comp(m * 0.9, C(lo) * (1 - l) + C(hi) * l)
    comp(a * 0.28, C(tint) + e * 40)
    return a

# ------------------------------------------------------------------ side walls: a pixel choir of cherubs
def cherub(w, k, turn, lit):
    """a small winged cherub head, w = head width; returns a sprite 2w x 1.3w"""
    h = int(w * 1.3); im = Image.new('RGBA', (w * 2, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    f = lambda c, q=1: tuple(int(min(255, v * k * q)) for v in c) + (255,)
    cx = w; top = max(2, w // 6); r = w // 2 - 1; cy = top + r + 1
    for sg in (-1, 1):                          # plump three-feather wings
        for j, (L, up) in enumerate(((.98, .30), (.86, .02), (.70, -.24))):
            tip = (cx + sg * int(w * L), cy + 2 - int(w * up)); rt = (cx + sg * r // 2, cy + 3 + j)
            d.line((*rt, *tip), fill=f((120, 134, 190)), width=max(3, w // 4)); d.line((rt[0], rt[1] - 1, tip[0] - sg, tip[1] - 1), fill=f((236, 240, 255), 1 - j * .1), width=max(2, w // 5))
    d.ellipse((cx - r - 1, cy - r, cx + r + 1, cy + r), fill=f((176, 128, 66)))
    d.ellipse((cx - r, cy - r, cx + r // 2, cy), fill=f((226, 178, 96)))
    d.ellipse((cx - r + 1, cy - r + max(2, w // 4), cx + r - 1, cy + r + 1), fill=f((232, 192, 178)))
    d.ellipse((cx - r + 1, cy - r + max(2, w // 4), cx + r // 3, cy + r - 1), fill=f((252, 220, 204)))
    e = max(2, w // 5); ey = cy + 1
    for sg in (-1, 1):
        ex = cx + turn + sg * e; d.line((ex - (w > 12), ey, ex, ey), fill=f((70, 60, 110))); d.point((ex + sg, ey + 2), fill=f((244, 150, 150)))
    d.line((cx + turn - (w > 13), ey + 3, cx + turn, ey + 3), fill=f((190, 80, 96)))
    d.ellipse((cx - r + 1, 0, cx + r - 1, max(3, w // 4)), outline=(255, 222, 90, 255) if lit else f((214, 178, 90)))
    return im
def choir(x0, x1, seed):
    r = random.Random(seed)
    lay = Image.new('RGBA', (W, H), (26, 36, 84, 255)); d = ImageDraw.Draw(lay)
    for y in range(-6, H + 10, 7):              # banks of pixel cloud behind them
        for q in range(9):
            x = r.randint(x0 - 6, x1 + 6); z = r.randint(5, 10); u = r.uniform(.8, 1.15)
            d.ellipse((x - z, y - z + 2, x + z, y + z + 2), fill=(int(34 * u), int(44 * u), int(98 * u), 255)); d.ellipse((x - z + 1, y - z + 1, x + z - 3, y + z - 3), fill=(int(56 * u), int(68 * u), int(130 * u), 255))
    for w0, dy, k in ((11, 15, .42), (15, 24, .72)):
        for row, y in enumerate(range(-8, H, dy)):
            for x in range(x0 - w0 * 2 + (row % 2) * w0, x1 + w0, int(w0 * 1.9)):
                w = w0 + r.choice((-1, 0, 1)); s = cherub(w, k * r.uniform(.9, 1.06), r.choice((-1, 0, 0, 1)), OPEN)
                lay.paste(s, (x + r.randint(-3, 3), y + r.randint(-3, 3)), s)
    A = np.asarray(lay, np.float32)[..., :3]
    halo = ((A[..., 0] > 250) & (A[..., 2] < 100))[..., None].astype(np.float32)
    reg = ((xx >= x0) & (xx <= x1))[..., None].astype(np.float32)
    edge = np.clip(np.minimum(np.abs(xx - TL), np.abs(xx - TR)) / 14, .4, 1)[..., None]
    gfx.img = gfx.img * (1 - reg) + reg * A * np.maximum(edge, halo) * C((.92, .97, 1.12))
    if OPEN: add_glow(halo * reg, (255, 190, 40), 1.6, .6)
gfx.img[:] = C((16, 22, 52))
choir(0, TL - 2, 4); choir(TR + 2, W - 1, 9)

# ------------------------------------------------------------------ playfield: dawn sky, light pouring from the gate
tmask = mask(lambda d, s: d.rounded_rectangle(s(TL, 0, TR, H + 40), radius=TOPR * SS, fill=255))
pmask = mask(lambda d, s: d.rounded_rectangle(s(TL + 3, 3, TR - 3, H + 40), radius=(TOPR - 3) * SS, fill=255))
stops = [(0, (64, 104, 196)), (.3, (58, 110, 208)), (.55, (84, 104, 200)), (.78, (150, 108, 186)), (1, (226, 138, 128))]
t = np.clip(yy / 320, 0, 1); pf = np.zeros((H, W, 3), np.float32)
for i in range(3): pf[..., i] = np.interp(t, [a for a, _ in stops], [c[i] for _, c in stops])
n1 = noise(5, 5, 4)
pf *= (.84 + .32 * n1)[..., None]
pf *= (1 - .3 * np.clip(np.abs(xx - CX) / 110, 0, 1) ** 2)[..., None]
GX, GY = 179, 44
ang = np.arctan2(yy - GY, xx - GX); dist = np.hypot(xx - GX, yy - GY)
rays = np.zeros_like(ang); rr = random.Random(3)
for k in range(17):
    a0 = rr.uniform(-.2, math.pi + .2); w_ = rr.uniform(.03, .1)
    rays += rr.uniform(.5, 1) * (.8 + .2 * math.sin(tau * (FR + k / 5))) * np.exp(-((ang - a0) / w_) ** 2)
rays = np.clip(rays, 0, 1.3) * np.exp(-dist / 150)
base = np.exp(-(dist / 62) ** 2)
kk = 1.0 if OPEN else .5
pf = pf + C((255, 222, 150)) * ((rays * .42 + base * .5) * kk)[..., None]
comp(tmask, (90, 110, 140)); comp(pmask, pf)
# painted stars high up
for k in range(46):
    x, y = rr.uniform(86, 276), rr.uniform(8, 120)
    comp(ell(x, y, rr.choice((.4, .5, .8))) * pmask * rr.uniform(.4, 1), (255, 250, 225))
# painted cloud sea at the bottom
rc = random.Random(12)
for row, (y0, q, k, hi, lo) in enumerate(((252, 15, .3, (204, 150, 204), (134, 100, 184)), (278, 17, .62, (236, 178, 196), (160, 108, 180)), (306, 19, .8, (255, 212, 200), (190, 126, 172)))):
    for x in range(84, 282, 9):
        r_ = q * rc.uniform(.6, 1.1); y = y0 + rc.uniform(-5, 5) + 6 * math.sin(x / 19 + row * 2)
        l = np.clip(.5 - .3 * (xx - x) / r_ - .55 * (yy - y) / r_, 0, 1)[..., None]
        comp(blur(ell(x, y, r_), .7) * pmask * (.62 + .3 * k), C(lo) * (1 - l) + C(hi) * l)
# rose window inlaid in the floor
OX, OY_ = 179, 124
for r_, w_, k in ((62, 1.1, .5), (58, .6, .35), (41, .9, .45)):
    comp(ring(OX, OY_, r_, w_) * pmask * k, (255, 224, 140))
for k in range(16):
    a = k / 16 * tau
    comp(ring(*P(OX, OY_, 49.5, a), 8.2, .7) * pmask * .4, (255, 224, 140))
    comp(line([P(OX, OY_, 32, a + tau / 32), P(OX, OY_, 41, a + tau / 32)], .8) * pmask * .4, (255, 224, 140))

# ------------------------------------------------------------------ parts
def wall(pts, w=3.4):
    a = line(pts, w); shadow(a, (1, 2), 1.2, .5); gold(a, .8, 2.6)
    comp(line([(x - .5, y - .5) for x, y in pts], .7) * .8, (255, 252, 225))
def lamp(x, y, r, col, on=True):
    a = ell(x, y, r)
    comp(ell(x, y, r + .9), GOLDLO)
    if on: comp(a, sphere_shade(x, y, r * 1.4, col, (255, 255, 255))); add_glow(a, col, r + 1.5, .9)
    else: comp(a, tuple(int(c * .3) for c in col))
def feather(p, a, L, w, tone=1.0):
    ux, uy = math.cos(a), math.sin(a); nx, ny = -uy, ux
    pts = []
    for f, q in ((0, .35), (.35, .9), (.7, 1), (.9, .7), (1, 0)): pts.append((p[0] + ux * L * f + nx * w * q / 2, p[1] + uy * L * f + ny * w * q / 2))
    for f, q in ((.9, .6), (.7, .9), (.35, .8), (0, .35)): pts.append((p[0] + ux * L * f - nx * w * q / 2, p[1] + uy * L * f - ny * w * q / 2))
    m = poly(pts)
    comp(np.roll(m, 1, 0) * .55, (70, 84, 150))
    e = np.clip(((xx - p[0]) * nx + (yy - p[1]) * ny) / w + .5, 0, 1)[..., None]
    if ny > 0: e = 1 - e
    comp(m, (C((168, 180, 226)) * (1 - e) + C((255, 255, 255)) * e) * tone)
def wing(root, a0, a1, L0, L1, n, w):
    for k in range(n):
        f = k / (n - 1)
        feather(root, a0 + (a1 - a0) * f, L0 + (L1 - L0) * f, w)
def eye(x, y, r, iris, ir, look=(0, 0), slit=False):
    comp(ell(x, y, r), sphere_shade(x, y, r * 1.25, (246, 244, 250), (255, 255, 255)))
    ix, iy = x + look[0], y + look[1]; g = np.clip(np.hypot(xx + .5 - ix, yy + .5 - iy) / ir, 0, 1)[..., None]
    comp(ell(ix, iy, ir) * ell(x, y, r), C(iris) * (1.25 - .75 * g) + C((255, 250, 200)) * np.clip(.55 - g, 0, 1))
    comp(ring(ix, iy, ir, .8) * .8, (16, 24, 70)); comp(ell(ix, iy, ir * .4), (8, 8, 26))
    comp(ell(ix - ir * .35, iy - ir * .45, max(.6, ir * .2)), (255, 255, 255))

# plunger lane
wall([(PL0 - 1, 324), (PL0 - 1, 70)], 3)
lane = mask(lambda d, s: d.rectangle(s(PL0 + 1, 64, PL1 - 1, 320), fill=255))
comp(lane * .7, (24, 34, 92))
for k in range(12):
    y = 84 + k * 13; lit = (k + int(FR * 12)) % 4 == 0
    a = line([(PL0 + 3, y + 3), ((PL0 + PL1) / 2, y), (PL1 - 3, y + 3)], 1.4)
    comp(a, (255, 232, 140) if lit else (196, 160, 90)); add_glow(a, (255, 200, 70), 1.5, .9 if lit else .15)

# STAIRWAY: a curved flight of marble steps climbing the right side into the gate
B = [(243, 203), (268, 136), (244, 80), (195, 66)]
def bez(t):
    a = (1 - t); return tuple(a**3 * B[0][i] + 3 * a*a*t * B[1][i] + 3 * a*t*t * B[2][i] + t**3 * B[3][i] for i in (0, 1))
def nrm(t):
    p, q = bez(max(0, t - .01)), bez(min(1, t + .01)); dx, dy = q[0] - p[0], q[1] - p[1]; L = math.hypot(dx, dy); return -dy / L, dx / L
HWD = 9.5
def side(sg, w=HWD, t0=0, t1=1): return [(bez(t)[0] + sg * nrm(t)[0] * w, bez(t)[1] + sg * nrm(t)[1] * w) for t in np.linspace(t0, t1, 26)]
# cloud bank closing the gap between the stairs and the plunger lane
rb = random.Random(6)
bank = [(266 + rb.uniform(-1, 7), y, rb.uniform(8, 11)) for y in range(84, 206, 7)] + [(275, 74, 6), (268, 207, 7)]
lm = mask(lambda d, s: d.rectangle(s(TL, 0, PL0 - 2, H), fill=255))
cloud(bank, clip=lm)
sm = poly(side(1) + side(-1)[::-1]); shadow(sm, (3, 5), 3, .6)
comp(sm, (150, 156, 205))
NS = 13; LIT = 13 if OPEN else int(os.environ.get('LIT', '0'))
for k in range(NS):
    ta, tb = k / NS, (k + 1) / NS
    q = side(1, HWD - .8, ta, tb) + side(-1, HWD - .8, ta, tb)[::-1]; m = poly(q)
    f = np.clip(((xx - bez(ta)[0]) * (bez(tb)[0] - bez(ta)[0]) + (yy - bez(ta)[1]) * (bez(tb)[1] - bez(ta)[1])) / (math.dist(bez(ta), bez(tb)) ** 2), 0, 1)[..., None]
    on = k < LIT
    lo, hi = ((236, 178, 84), (255, 250, 214)) if on else ((112, 120, 184), (226, 230, 248))
    comp(m, C(hi) * (1 - f) + C(lo) * f)
    e = line([side(1, HWD - .8, tb, tb)[0], side(-1, HWD - .8, tb, tb)[0]], .9); comp(e, (92, 74, 120))
    if on:
        ch = .3
        add_glow(m, (255, 196, 70), 3, .12 + .38 * ch)
for sg in (1, -1): wall(side(sg, HWD + .6), 2.6)
for sg in (1, -1):
    x, y = side(sg, HWD + .6)[0]; a = ell(x, y, 3); shadow(a, (1, 2), 1); comp(a, sphere_shade(x, y, 3.4, (236, 232, 246), (255, 255, 255)))

# PEARLY GATE
GT = 22; GB = 56
def gate():
    cl = [(143, 57, 4), (149, 55, 6), (156, 59, 6.5), (163, 60, 4), (196, 60, 4), (202, 57, 6), (209, 55, 5), (214, 57, 3)]
    arch = mask(lambda d, s: d.rounded_rectangle(s(GX - 13, GT + 4, GX + 13, GB + 14), radius=13 * SS, fill=255)) * (yy < GB)[..., None]
    outer = mask(lambda d, s: d.rounded_rectangle(s(GX - 16, GT + 1, GX + 16, GB + 14), radius=16 * SS, fill=255)) * (yy < GB)[..., None]
    if OPEN: add_glow(outer, (255, 214, 120), 11, 1.3)
    shadow(outer, (2, 3), 2, .5); gold(outer, 1, 3)
    g = np.clip(np.hypot(xx - GX, (yy - GB + 8) * .8) / 24, 0, 1)[..., None]
    if OPEN:
        comp(arch, C((255, 255, 248)) * (1 - g) + C((255, 214, 110)) * g); add_glow(arch, (255, 236, 170), 6, 1.0)
        for sg in (-1, 1):                              # leaves swung outward
            comp(poly([(GX + sg * 13, GT + 10), (GX + sg * 8.5, GT + 14), (GX + sg * 8.5, GB + 3), (GX + sg * 13, GB)]) * .25, (120, 80, 20))
            for j in range(3): comp(line([(GX + sg * (12.4 - j * 1.9), GT + 10.5 + j * 1.8), (GX + sg * (12.4 - j * 1.9), GB + j)], .9), (176, 116, 26))
            for q in (.35, .75): comp(line([(GX + sg * 13, GT + 10 + 34 * q * .7), (GX + sg * 8.5, GT + 14 + 34 * q * .7)], .9), (176, 116, 26))
    else:
        comp(arch, C((150, 176, 236)) * (1 - g) + C((40, 58, 130)) * g)
        bars = np.zeros((H, W, 1), np.float32)
        for j in range(-5, 6):
            if j: bars = np.maximum(bars, line([(GX + j * 2.4, GT + 4), (GX + j * 2.4, GB)], .9))
        for y in (GT + 15, GB - 8): bars = np.maximum(bars, line([(GX - 13, y), (GX + 13, y)], 1.2))
        for sg in (-1, 1): bars = np.maximum(bars, ring(GX + sg * 6.5, GT + 20.5, 3.2, 1))
        bars = np.maximum(bars, line([(GX, GT + 4), (GX, GB)], 1.8)) * arch
        comp(np.roll(bars, 1, 1) * arch * .6, (14, 20, 60)); comp(bars, (252, 206, 96))
        lk = ell(GX, GB - 14, 3.4); gold(lk, .7, 2); comp(ell(GX, GB - 14.6, 1), (40, 24, 10)); comp(line([(GX, GB - 14), (GX, GB - 12)], .9), (40, 24, 10))
    for sg in (-1, 1):                                  # marble pillars with pearls on top
        x = GX + sg * 18
        pil = mask(lambda d, s: d.rectangle(s(x - 3.2, GT + 9, x + 3.2, GB + 1), fill=255)); shadow(pil, (2, 2), 1.5, .5)
        v = np.clip(1 - np.abs(xx + .5 - x + .8) / 4.2, 0, 1)[..., None]
        comp(pil, C((130, 138, 196)) * (1 - v) + C((255, 255, 255)) * v)
        for o in (-1.4, 1.2): comp(line([(x + o, GT + 12), (x + o, GB - 2)], .5) * .5, (110, 118, 180))
        for y in (GT + 9, GB): gold(mask(lambda d, s: d.rounded_rectangle(s(x - 4.4, y - 1.6, x + 4.4, y + 1.6), radius=SS, fill=255)), .7, 2)
        pr = ell(x, GT + 3.6, 4); comp(pr, sphere_shade(x, GT + 3.6, 4.6, (236, 226, 244), (255, 255, 255))); add_glow(pr, (255, 230, 250), 3, .5)
    cloud(cl)
gate()

# CLOUD POP BUMPERS (three, upper left)
def cloudpop(cx, cy, r, col, seed, hit=0):
    q = random.Random(seed); n = 9
    add_glow(ell(cx, cy, r), col, 6, .7 + hit)
    bl = [(*P(cx, cy, r * .74, k / n * tau + q.uniform(-.1, .1)), r * q.uniform(.33, .42)) for k in range(n)] + [(cx, cy, r * .82)]
    cloud(bl, r=2)
    d_ = ell(cx, cy, r * .60); gold(d_, .8, 2.6)
    a = ell(cx, cy, r * .47); comp(a, sphere_shade(cx, cy, r * .6, col, (255, 255, 255)) * (1 + .5 * hit)); add_glow(a, col, 3, .6 + hit)
    st = poly([P(cx, cy, r * (.36 if k % 2 == 0 else .15), -math.pi / 2 + k * tau / 10) for k in range(10)]); comp(st, (255, 253, 235))
pls = [0, 0, 0]
cloudpop(116, 48, 16, (70, 170, 255), 1, pls[0])
cloudpop(139, 87, 14, (255, 120, 170), 2, pls[1])
cloudpop(105, 88, 14, (255, 190, 60), 3, pls[2])

# THE SERAPH: wheels within wheels, all eyes
add_glow(ell(OX, OY_, 22), (255, 226, 150), 12, .7)
for sg in (-1, 1):
    m_ = (lambda a: a) if sg == 1 else (lambda a: math.pi - a)
    fl = .06 * math.sin(tau * FRS)
    wing((OX + sg * 9, OY_ - 7), m_(-1.35 + fl), m_(-.42 + fl), 27, 20, 6, 6)
    wing((OX + sg * 9, OY_ + 7), m_(1.35 - fl), m_(.42 - fl), 25, 18, 6, 6)
    wing((OX + sg * 10, OY_), m_(-.34 + fl), m_(.34 + fl), 27, 27, 5, 6)
wheel = ell(OX, OY_, 20); shadow(wheel, (2, 4), 2.5, .6)
g = np.clip(np.hypot(xx - OX, yy - OY_) / 20, 0, 1)[..., None]
comp(wheel, C((255, 246, 214)) * (1 - g) + C((70, 74, 170)) * g)
comp_eyes = []
for j, (a0, rx, ry) in enumerate(((.35, 21, 9), (.35 + tau / 6, 21, 9), (.35 + tau / 3, 21, 9))):
    pts = []
    for k in range(49):
        u = k / 48 * tau; x, y = rx * math.cos(u), ry * math.sin(u)
        pts.append((OX + x * math.cos(a0) - y * math.sin(a0), OY_ + x * math.sin(a0) + y * math.cos(a0)))
    b = line(pts, 3.4); comp(np.roll(b, 1, 0) * .5, (60, 40, 60)); gold(b, .8, 2.4)
    for k in range(6):
        u = (k + FRS) / 6 * tau + j * .4; x, y = rx * math.cos(u), ry * math.sin(u)
        comp_eyes.append((OX + x * math.cos(a0) - y * math.sin(a0), OY_ + x * math.sin(a0) + y * math.cos(a0)))
o_ = ring(OX, OY_, 22, 3.2); comp(np.roll(o_, 1, 0) * .5, (60, 40, 60)); gold(o_, .8, 2.6)
comp_eyes += [P(OX, OY_, 20.5, (k - FRS) / 10 * tau) for k in range(10)]
for x, y in comp_eyes:
    comp(ell(x, y, 1.7, 1.5), (255, 255, 255)); comp(ell(x, y, .8), (20, 60, 170))
BX, BY = (222, 178) if OPEN else (143, 160)
v = (BX - OX, BY - OY_); L = math.hypot(*v)
add_glow(ell(OX, OY_, 9), (255, 220, 120), 5, 1.0)
gold(ell(OX, OY_, 10.4), .8, 2.4)
if GAME: comp(ell(OX, OY_, 9), sphere_shade(OX, OY_, 9 * 1.25, (246, 244, 250), (255, 255, 255)))   # the iris is a sprite: it follows the ball
else: eye(OX, OY_, 9, (40, 150, 255), 5.4, (v[0] / L * 2.4, v[1] / L * 2.4))
for k in range(3): lamp(OX - 11 + k * 11, 164, 2.6, (255, 206, 70), ON)   # lock lamps

# HARP on the left wall: the ball strums it
fr = [(84, 113), (97, 118), (106, 126), (109, 136), (113, 148), (109, 160), (99, 171), (85, 181)]
def smooth(p, n=8):
    q = [p[0]] + p + [p[-1]]; o = []
    for i in range(1, len(q) - 2):
        for k in range(n):
            t = k / n; o.append(tuple(.5 * (2 * q[i][c] + (q[i+1][c] - q[i-1][c]) * t + (2*q[i-1][c] - 5*q[i][c] + 4*q[i+1][c] - q[i+2][c]) * t*t + (3*q[i][c] - q[i-1][c] - 3*q[i+1][c] + q[i+2][c]) * t**3) for c in (0, 1)))
    return o + [p[-1]]
sf = smooth(fr); inn = poly(sf + [(82, 181), (82, 113)]) * pmask
comp(inn * .55, (30, 40, 110))
cols = [(255, 120, 140), (255, 190, 90), (250, 245, 130), (130, 240, 170), (110, 200, 255), (190, 150, 255)]
for k, c_ in enumerate(cols):
    x = 87.5 + k * 3.7; vib = 1.5 * math.sin(tau * (FRH + k / 6)) if FRH >= 0 else 0
    ys = [y for (px, y) in sf if px >= x]; y0, y1 = (min(ys), max(ys)) if ys else (130, 165)
    s_ = line([(x, y0), (x + vib, (y0 + y1) / 2), (x, y1)], .9) * inn; add_glow(s_, c_, 1.8, 1.5); comp(s_, c_); comp(s_ * .35, (255, 255, 255))
b = line(sf, 4.4); shadow(b, (2, 3), 1.5, .6); gold(b, 1, 3.2)
for i in (0, len(sf) // 2, len(sf) - 1): pass
pr = ell(112.5, 147, 3.4); comp(pr, sphere_shade(112.5, 147, 4, (240, 230, 248), (255, 255, 255))); add_glow(pr, (255, 230, 250), 2, .4)

# TRUMPET kick hole (lower left)
def trumpet(cx, cy):
    tb = line([(cx - 20, cy + 12), (cx - 5, cy + 3)], 2.6); bell = poly([(cx - 9, cy + 3.6), (cx - 2, cy - 6.5), (cx + 5.5, cy + 4), (cx - 5, cy + 7)])
    lp = mask(lambda d, s: d.rounded_rectangle(s(cx - 18, cy + 5, cx - 7, cy + 12), radius=3 * SS, outline=255, width=int(1.5 * SS)))
    al = np.maximum(np.maximum(tb, bell), lp); shadow(al, (2, 3), 1.5, .5); gold(al, .8, 3)
    o = ell(cx, cy, 8.2); gold(o, .9, 3); comp(ell(cx, cy, 6), (58, 26, 14)); comp(ell(cx, cy + .6, 4.6), (12, 6, 14)); add_glow(ring(cx, cy, 6, 1), (255, 200, 80), 2.5, .8)
trumpet(112, 199)

# STAINED GLASS targets
def glass(x, y, cs):
    up = GLASS
    w, h = 6.4, 15
    f = mask(lambda d, s: (d.pieslice(s(x - w, y - w, x + w, y + w), 180, 360, fill=255), d.rectangle(s(x - w, y, x + w, y + h - w), fill=255)))
    i_ = mask(lambda d, s: (d.pieslice(s(x - w + 1.5, y - w + 1.5, x + w - 1.5, y + w - 1.5), 180, 360, fill=255), d.rectangle(s(x - w + 1.5, y, x + w - 1.5, y + h - w - 1.5), fill=255)))
    shadow(f, (2, 3), 1.6, .6); gold(f, .8, 2.6)
    a_ = np.arctan2(yy + .5 - y - 1.5, xx + .5 - x); idx = ((a_ + math.pi) / tau * 8).astype(int) % len(cs)
    comp(i_, np.array(cs, np.float32)[idx] * (1.05 if up else .35))
    for k in range(4):
        p = P(x, y + 1.5, 11, k * tau / 8); q = P(x, y + 1.5, 11, k * tau / 8 + math.pi); comp(line([p, q], .6) * i_, (50, 34, 40))
    comp(ell(x, y + 1.5, 2.3), (255, 250, 215) if up else (120, 100, 90))
    if up: add_glow(i_, cs[0], 4, .5)
glass(150, 184, [(255, 70, 90), (255, 180, 60), (90, 120, 255), (250, 90, 200)])
glass(179, 182, [(60, 170, 255), (110, 240, 190), (150, 100, 255), (255, 215, 90)])
glass(208, 184, [(150, 90, 255), (255, 90, 140), (70, 210, 190), (255, 200, 70)])

# sun bumper guarding the middle
sx, sy = 179, 214
for k in range(12):
    a = k / 12 * tau + FR * tau / 12
    r_ = poly([P(sx, sy, 6, a - .2), P(sx, sy, 12 if k % 2 == 0 else 9.5, a), P(sx, sy, 6, a + .2)]); add_glow(r_, (255, 180, 40), 2, .3); comp(r_, (255, 206, 80))
s_ = ell(sx, sy, 6.6); shadow(s_, (1, 2), 1.4, .4); comp(s_, sphere_shade(sx, sy, 7.4, (255, 196, 60), (255, 255, 230))); add_glow(s_, (255, 200, 80), 4, .8)

# DOVE kick hole (extra ball)
dx_, dy_ = 254, 222
comp(ring(dx_, dy_, 7.6, 1.8), GOLD); comp(ell(dx_, dy_, 6), (22, 24, 70)); add_glow(ring(dx_, dy_, 6.6, 1.4), (120, 255, 190), 3, 1)
dv = mask(lambda d, s: (d.ellipse(s(dx_ - 4, dy_ - .6, dx_ + 2.6, dy_ + 2.6), fill=255), d.ellipse(s(dx_ + 1, dy_ - 2.6, dx_ + 4, dy_ + .6), fill=255),
    d.polygon([s(dx_ - 2, dy_), s(dx_ - 2.4, dy_ - 5), s(dx_ + 1.6, dy_)], fill=255), d.polygon([s(dx_ - 3, dy_ + .6), s(dx_ - 5.6, dy_ - .8), s(dx_ - 5, dy_ + 2.4)], fill=255)))
comp(dv, (255, 255, 255))

# ANGEL WING slings, rails, outlanes
LOW = 26
for sg in (1, -1):
    m = (lambda x: x) if sg == 1 else (lambda x: 2 * CX - x)
    A_, B_, D_ = (m(113), 243), (m(113), 262), (m(131), 272)
    tri = poly([A_, B_, D_]); shadow(tri, (2, 3), 1.8, .5); comp(tri, (96, 110, 186))
    for k in range(6):
        f = k / 5; p = (m(113.5 + 13 * f), 261 + 8 * f)
        feather(p, (-math.pi / 2 + (.12 + .1 * f)) if sg == 1 else (-math.pi / 2 - (.12 + .1 * f)), 20 - 14 * f, 6)
    e = line([A_, D_], 2.4); gold(e, .7, 2); add_glow(e, (255, 200, 90), 2.5, .6)
    for p in (A_, B_, D_): a = ell(*p, 2.4); comp(a, sphere_shade(*p, 2.8, (238, 232, 248), (255, 255, 255)))
    p0, p1 = (m(96), 246 + LOW), (m(134), 268 + LOW)
    o = line([p0, p1], 7.4); shadow(o, (1, 2), 1.4, .55); gold(o, 1, 2.6); marble(line([p0, p1], 4.6), .8, 2.4)
    for f in (.2, .5, .8): x, y = p0[0] + (p1[0] - p0[0]) * f, p0[1] + (p1[1] - p0[1]) * f; comp(ell(x, y, 1.2), (250, 200, 80))
    wall([(m(97), 214 + LOW), (m(97), 247 + LOW)], 2.6)
    a = ell(m(97), 240, 2.8); comp(a, sphere_shade(m(97), 240, 3.2, (238, 232, 248), (255, 255, 255)))
    lamp(m(90.5), 252, 2, (90, 255, 170), ON)
    kb = mask(lambda d, s: d.rounded_rectangle(s(m(90.5) - 4, 308, m(90.5) + 4, 312), radius=SS, fill=255)); marble(kb, .8, 2.4)

# ------------------------------------------------------------------ guardian angel, pixel sprite like the Hell demon
SW, SH_ = 70, 52
im = Image.new('RGBA', (SW, SH_), (0, 0, 0, 0)); d = ImageDraw.Draw(im); c = 35
W0, W1, W2, W3 = (112, 124, 190, 255), (172, 186, 232, 255), (222, 230, 252, 255), (255, 255, 255, 255)
def both(pts, col): d.polygon(pts, fill=col); d.polygon([(SW - x, y) for x, y in pts], fill=col)
for sg in (-1, 1):
    X = lambda x: c + sg * x
    for k in range(7):                       # long primaries, then two rows of coverts
        a = -.62 + k * .27; L = 32 - k * 2.6
        x1, y1 = 9 + math.cos(a) * L * .82, 25 + math.sin(a) * L * .8
        d.line((X(9), 25, X(x1), y1), fill=W0, width=6); d.line((X(9), 24, X(x1), y1 - 1), fill=W2 if k % 2 == 0 else W1, width=4)
        d.point((X(x1), y1 - 2), fill=W3)
    for k in range(6):
        a = -.55 + k * .3; L = 19 - k
        d.line((X(8), 24, X(8 + math.cos(a) * L * .85), 24 + math.sin(a) * L * .8), fill=W1, width=5); d.line((X(8), 23, X(8 + math.cos(a) * L * .85), 23 + math.sin(a) * L * .8), fill=W3, width=3)
H0, H1, H2 = (150, 88, 24, 255), (214, 146, 42, 255), (255, 208, 96, 255)
S0, S1_, S2_ = (196, 128, 116, 255), (246, 198, 176, 255), (255, 226, 206, 255)
d.ellipse((c - 13, 11, c + 13, 40), fill=H0)
for x, y, r in ((-11, 20, 4), (11, 20, 4), (-12, 27, 4), (12, 27, 4), (-11, 34, 4), (11, 34, 4)):
    d.ellipse((c + x - r, y - r, c + x + r, y + r), fill=H1); d.arc((c + x - r + 1, y - r + 1, c + x + r - 1, y + r - 1), 150, 330, fill=H2)
d.polygon([(c - 9, 19), (c + 9, 19), (c + 10, 29), (c + 7, 38), (c + 2, 42), (c - 2, 42), (c - 7, 38), (c - 10, 29)], fill=S1_)
d.polygon([(c - 9, 19), (c, 19), (c - 1, 34), (c - 6, 36), (c - 9, 29)], fill=S2_)
d.polygon([(c + 7, 24), (c + 10, 28), (c + 7, 38), (c + 3, 41)], fill=S0)
for x, y, r in ((-7, 15, 4), (0, 13, 5), (7, 15, 4)):
    d.ellipse((c + x - r, y - r, c + x + r, y + r), fill=H1); d.arc((c + x - r + 1, y - r + 1, c + x + r - 1, y + r - 1), 170, 330, fill=H2)
for ex in (c - 5, c + 5):
    if SAD:                                   # brows up in the middle, eyes shut, a tear
        q = 1 if ex < c else -1
        d.line((ex - 3 * q, 24, ex + 2 * q, 21), fill=H0); d.line((ex - 2, 28, ex + 2, 28), fill=(90, 50, 40, 255)); d.point((ex - 3 * q, 27), fill=(90, 50, 40, 255))
        d.line((ex - q, 30, ex - q, 33), fill=(120, 200, 255, 255)); d.point((ex - q, 34), fill=W3)
        continue
    d.line((ex - 2, 22, ex + 2, 22), fill=H0); d.point((ex - 3 if ex < c else ex + 3, 23), fill=H0)
    d.rectangle((ex - 2, 26, ex + 2, 29), fill=W3); d.rectangle((ex - 1, 26, ex + 1, 29), fill=(40, 120, 235, 255)); d.point((ex, 27), fill=(10, 20, 60, 255)); d.point((ex - 1, 26), fill=W3)
    d.line((ex - 2, 25, ex + 2, 25), fill=(90, 50, 40, 255))
d.line((c, 29, c - 1, 33), fill=S0); d.point((c + 1, 33), fill=S0)
if SAD: d.line((c - 3, 36, c + 3, 36), fill=(150, 40, 62, 255)); d.point((c - 4, 37), fill=(150, 40, 62, 255)); d.point((c + 4, 37), fill=(150, 40, 62, 255))
else: d.line((c - 4, 35, c + 4, 35), fill=(150, 40, 62, 255)); d.line((c - 3, 36, c + 3, 36), fill=W3); d.line((c - 2, 37, c + 2, 37), fill=(214, 78, 96, 255)); d.point((c - 5, 34), fill=(150, 40, 62, 255)); d.point((c + 5, 34), fill=(150, 40, 62, 255))
for sg in (-1, 1): d.line((c + sg * 7 - 1, 32, c + sg * 7 + 1, 32), fill=(250, 160, 160, 255))
d.ellipse((c - 13, 1, c + 13, 8), outline=(255, 214, 80, 255), width=2); d.arc((c - 13, 1, c + 13, 8), 190, 300, fill=(255, 252, 215, 255))
A = np.asarray(im).copy(); al = A[..., 3] > 0; gr = np.zeros_like(al)
for ax, ay in ((1, 0), (-1, 0), (0, 1), (0, -1)): gr |= np.roll(np.roll(al, ay, 0), ax, 1)
A[gr & ~al] = (28, 26, 70, 255)
A = np.asarray(Image.fromarray(A).resize((int(SW * 1.3), int(SH_ * 1.3)), Image.NEAREST)).astype(np.float32)
hh, ww = A.shape[:2]; x0, y0 = CX - ww // 2, 233 + round(math.sin(tau * FR) * 1)
a = np.zeros((H, W, 1), np.float32); col = np.zeros((H, W, 3), np.float32)
hh = min(hh, H - y0); a[y0:y0+hh, x0:x0+ww, 0] = A[:hh, :, 3] / 255; col[y0:y0+hh, x0:x0+ww] = A[:hh, :, :3]
shadow(a, (2, 4), 2.4, .5); add_glow(a, (255, 230, 170), 5, .25); comp(a, col)
hm = a * ((col[..., 0] > 250) & (col[..., 2] < 120) & (yy < y0 + 12))[..., None]; add_glow(hm, (255, 200, 60), 2.5, 1.1)

# ------------------------------------------------------------------ flippers + plunger
def flipper(px, py, tx, ty, w=6.2):
    def shape(ww, rt): return mask(lambda d, s: (d.line(s(px, py, tx, ty), fill=255, width=int(ww * SS)), d.ellipse(s(px - ww * .72, py - ww * .72, px + ww * .72, py + ww * .72), fill=255), d.ellipse(s(tx - rt, ty - rt, tx + rt, ty + rt), fill=255)))
    o, i_ = shape(w + 1.8, 2.9), shape(w - .3, 1.9)
    shadow(o, (2, 3), 1.6, .65); solid(o, (52, 110, 232), (170, 215, 255), (14, 34, 110), 1, 3)
    solid(i_, (236, 238, 248), (255, 255, 255), (120, 128, 170), .9, 3)
    q = lambda f, n: (px + (tx - px) * f - (ty - py) / 33 * n, py + (ty - py) * f + (tx - px) / 33 * n)
    fe = poly([q(.2, 0), q(.4, -1.4), q(.8, -.9), q(.95, 0), q(.8, .9), q(.4, 1.4)]); comp(fe, (250, 196, 66)); comp(line([q(.2, 0), q(.95, 0)], .5), (150, 92, 20))
    cp = ell(px, py, 3.7); gold(cp, .8, 2.6); comp(ell(px, py, 1.4), (246, 240, 255)); add_glow(o, (90, 160, 255), 2.5, .35)
def plunger():
    cap = mask(lambda d, s: d.rounded_rectangle(s(PL0 + 2, 286, PL1 - 2, 300), radius=3 * SS, fill=255)); gold(cap, 1, 3); add_glow(cap, (255, 200, 80), 4, .7)
if not GAME:
    flipper(138, 298, 169, 311); flipper(2 * CX - 138, 298, 2 * CX - 169, 311); plunger()
# ------------------------------------------------------------------ ball
def silver(cx, cy, r):
    dx, dy = (xx + .5 - cx) / r, (yy + .5 - cy) / r; dz = np.sqrt(np.clip(1 - dx * dx - dy * dy, 0, 1))
    up, dn = np.clip(-dy, 0, 1)[..., None], np.clip(dy, 0, 1)[..., None]
    env = C((250, 252, 255)) * up + C((120, 126, 170)) * dn + C((140, 148, 180)) * (1 - up - dn).clip(0, 1)
    sp = np.clip(dx * -.5 + dy * -.6 + dz * .7, 0, 1) ** 20
    return env * (.7 + .3 * dz[..., None]) + C((255, 255, 255)) * sp[..., None]
if OPEN and not GAME:
    tr = [(BX - 1.5 * t - .10 * t * t, BY + 5.2 * t) for t in range(12)]
    for i in range(11, 0, -1):
        f = 1 - i / 12; s_ = line([tr[i], tr[i-1]], 1 + 5.5 * f); c_ = (255, int(150 + 80 * f), int(230 - 140 * f))
        comp(s_ * (.3 + .6 * f), c_); comp(line([tr[i], tr[i-1]], .4 + 1.6 * f) * f, (255, 255, 240)); add_glow(s_, c_, 3.5, .7 * f)
if not GAME: b = ell(BX, BY, 4.6); shadow(b, (2, 3), 1.5, .75); comp(b, silver(BX, BY, 4.6)); comp(ring(BX, BY, 4.6, 1) * .5, (30, 34, 70))
o = mask(lambda d, s: d.rounded_rectangle(s(TL, 0, TR, H + 40), radius=TOPR * SS, outline=255, width=int(2.4 * SS))); gold(o, .8, 2.4); add_glow(o, (255, 210, 110), 3, .35)

# ------------------------------------------------------------------ HUD, same boxes and type as Hell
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
    comp(np.roll(np.roll(m, 1, 0), 1, 1) * .9, (4, 6, 26)); v = np.clip((yy - y) / (size * .75), 0, 1)[..., None]
    comp(m, np.clip(C(col) * (1.15 - .4 * v), 0, 255)); add_glow(m, col, 1.8, g * .35)
def box(x0, y0, x1, y1, e):
    comp(mask(lambda d, s: d.rounded_rectangle(s(x0, y0, x1, y1), radius=4 * SS, fill=255)) * .82, (14, 20, 58))
    o = mask(lambda d, s: d.rounded_rectangle(s(x0, y0, x1, y1), radius=4 * SS, outline=255, width=int(1.2 * SS))); comp(o, e); add_glow(o, e, 2, .4)
GD, SKY, PK, WH = (255, 206, 84), (130, 210, 255), (255, 170, 205), (246, 246, 255)
LX, RX = 41, 334
box(8, 18, 76, 64, GD); thud('SCORE', 42, 23, SKY); 
if not GAME: thud('186,200', 42, 41, GD, 22, 1.2, 60)
box(6, 70, 76, 104, SKY); thud('LOCKS', LX, 74, SKY)
for k in range(3):
    x = LX - 14 + k * 14; o = ring(x, 95, 5, 1.6, 3); comp(o, GD if ON else (70, 78, 120))
    if ON: add_glow(o, (255, 200, 60), 2, .9)
box(6, 206, 76, 240, PK); thud('TILT', LX, 210, PK, 20, .5)
for k in range(3): lamp(LX - 10 + k * 10, 231, 2.8, (255, 90, 110), ON)
box(6, 246, 78, 296, GD); thud('LEVEL 2', 42, 251, GD); thud('HEAVEN', 42, 273, WH, 22, 1., 64)
box(TR + 5, 18, W - 10, 64, GD); thud('HIGH', RX - 2, 23, SKY); 
if not GAME: thud('350,000', RX - 2, 43, WH, 20, .6, 62)
box(TR + 5, 70, W - 6, 160, GD if OPEN else SKY)
if OPEN:
    if TAG: thud('GATE', RX, 75, GD, 22); thud('OPEN', RX, 96, GD, 22)
    comp(ring(RX, 136, 21, 3), (60, 56, 90))
    r_ = mask(lambda d, s: d.arc(s(RX - 21, 115, RX + 21, 157), -90, -90 + 360 * .8, fill=255, width=3 * SS))
    if not GAME: comp(r_, GD); add_glow(r_, (255, 190, 60), 3, 1); thud('24', RX, 127, WH, 22, 1.2)
else:
    thud('GATE', RX, 75, SKY, 22, .5); thud('CLOSED', RX, 96, SKY, 22, .5)
    k_ = np.maximum.reduce([ring(RX - 12, 137, 7.5, 2.8), line([(RX - 5, 137), (RX + 19, 137)], 3), line([(RX + 11, 137), (RX + 11, 145)], 3), line([(RX + 17, 137), (RX + 17, 146)], 3)])
    gold(k_, .8, 2.6); add_glow(k_, (255, 200, 80), 2, .5)
box(TR + 5, 166, W - 6, 214, PK); thud('BONUS', RX, 170, PK, 20, .6); 
if not GAME: thud('2X', RX, 191, WH, 20, .6)
box(TR + 5, 246, W - 10, 296, SKY); 
if not GAME: thud('BALL 2', RX - 2, 251, SKY)
for k in range(3):
    x = RX - 16 + k * 14; a = ell(x, 282, 4.5)
    if ON: comp(a, silver(x, 282, 4.5))
    else: comp(a, (30, 36, 80)); comp(ring(x, 282, 4.5, 1), (90, 100, 150))

out = np.clip(330 * np.tanh(gfx.img / 330) * 1.08, 0, 255)
cn = Image.new('L', (W * SS, H * SS), 0); ImageDraw.Draw(cn).rounded_rectangle((0, 0, W * SS - 1, H * SS - 1), radius=22 * SS, fill=255)
out = out * (np.asarray(cn.resize((W, H), Image.BOX), np.float32)[..., None] / 255)
if OUT.endswith('.npy'): np.save(OUT, out.astype(np.uint8))
else: Image.fromarray(out.astype(np.uint8)).save(OUT)
