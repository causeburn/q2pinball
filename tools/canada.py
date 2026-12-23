# Level 3, Canada: the table picture, 375 x 320, drawn with numpy + Pillow. gen_assets.py runs it once per layer, and
# sprites.py lifts its functions to draw what the game moves (goalie, ice resurfacer, loonie, barrel, hats, flippers).
# env: STATE=open|closed  TAG=on|off (GATE OPEN, SHOOT FALLS)  LAMPS=on|off  SPELL=1 (CANADA spelled: the falls are open)
#      FRA=0..1 (northern lights)  FRW=0..1 (falling water)  FRB=0..1 (goal light's beam)  ARROW=0..2  TAIL=0..1 (beaver's
#      tail raised)  SORRY=1 (the moose after a drain)  OUT=file.npy|file.png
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
SORRY = os.environ.get('SORRY', '0') == '1'
FRA, FRW, FRB, TAIL = (float(os.environ.get(k, '0')) for k in ('FRA', 'FRW', 'FRB', 'TAIL'))
ARROW = int(os.environ.get('ARROW', '-1'))
OUT = os.environ.get('OUT', 'canada.png')
TL, TR, PL0, PL1, CX, TOPR = 81, 294, 279, 292, 179, 52
tau = math.tau
RED, REDHI, REDLO = (214, 28, 40), (255, 150, 140), (92, 6, 18)
WOOD, WOODHI, WOODLO = (190, 128, 66), (248, 206, 140), (84, 46, 20)
STEEL, STEELHI, STEELLO = (196, 208, 226), (255, 255, 255), (74, 90, 126)
A_DN, L_FLIP = math.atan2(13, 31), 33.6            # a flipper at rest: its angle and length
GD, ICE, RD, GRN, WH = (255, 206, 84), (150, 220, 255), (255, 92, 88), (110, 245, 170), (246, 248, 255)

def P(cx, cy, r, a): return (cx + r * math.cos(a), cy + r * math.sin(a))
def ring(cx, cy, r, w, r2=None):
    r2 = r if r2 is None else r2
    return mask(lambda d, s: d.ellipse(s(cx - r, cy - r2, cx + r, cy + r2), outline=255, width=max(1, int(w * SS))))
def rrect(x0, y0, x1, y1, r):
    return mask(lambda d, s: d.rounded_rectangle(s(x0, y0, x1, y1), radius=r * SS, fill=255))
def blur(a, r):
    m = Image.fromarray(np.clip(a[..., 0] * 255, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(r))
    return np.asarray(m, np.float32)[..., None] / 255
def shadow(a, off=(2, 3), b=1.8, k=0.55, col=(4, 12, 40)):
    comp(np.roll(np.roll(blur(a, b), off[1], 0), off[0], 1) * pmask * k, col)
def solid(a, base, hi, lo, r=1.2, k=4.0):
    """shade a mask as a rounded solid lit from the upper left"""
    gy_, gx_ = np.gradient(blur(a, r)[..., 0])
    e = np.clip(gx_ * k + gy_ * k * 1.3, -1, 1)[..., None]
    comp(a, np.where(e > 0, C(base) * (1 - e) + C(hi) * e, C(base) * (1 + e) - C(lo) * e))
def steel(a, r=1.0, k=3.2): solid(a, STEEL, STEELHI, STEELLO, r, k)
def red(a, r=1.0, k=3.2): solid(a, RED, REDHI, REDLO, r, k)
def wood(a, r=1.0, k=3.2): solid(a, WOOD, WOODHI, WOODLO, r, k)
def rot(pts, x, y, a, z=1.0):
    c, s_ = math.cos(a), math.sin(a)
    return [(x + (u * c - v * s_) * z, y + (u * s_ + v * c) * z) for u, v in pts]
def lamp(x, y, r, col, on=True):
    comp(ell(x, y, r + .9), (30, 40, 70)); a = ell(x, y, r)
    if on: comp(a, sphere_shade(x, y, r * 1.4, col, (255, 255, 255))); add_glow(a, col, r + 1.5, .9)
    else: comp(a, tuple(int(c * .3) for c in col))

# the 11-point leaf of the flag, right half then mirrored, in units of its own height
_R = [(-45, -863), (111, -98), (859, 151), (-116, -320), (20, -73), (941, -762), (-212, -99), (-34, -79), (186, -572),
      (-542, 115), (-73, -38), (-105, -247), (-423, 454), (-111, -57), (204, -1052), (-327, 189), (-91, -27), (-332, -652)]
def _leaf():
    x, y = 90, 4430; p = [(x, y)]
    for dx, dy in _R: x += dx; y += dy; p.append((x, y))
    p = [(u / 4030, (v - 2415) / 4030) for u, v in p]
    return p + [(-u, v) for u, v in p[::-1]]
LEAF = _leaf()
def leaf(x, y, h, a=0, sx=1): return poly(rot([(u * sx, v) for u, v in LEAF], x, y, a, h))

# ------------------------------------------------------------------ side walls: a pixel flock of Canada geese
GOOSE = ["....KKKKK.......", "...KKKKKKK......", "..KeeKKKKKK.....", "bbKKKKWWKKK.....", "BBKKKWWWWKK.....", ".BBKKWWWKKK.....",
         "....KKWKKKK.....", ".....KKKKKh.....", "......KKKKh.....", "......KKKKh.....", ".....KKKKKh.....", ".....KKKKh......",
         "....KKKKKh......", "....KKKKKhTTT...", "...CCCCCDTTTTTT.", "..CCCCCDTTtTTTTT", "..CCCCDDTTTTtTTT", "..CCCDDDTtTTTTtT",
         "...CCDDDTTTTTTTT", "...CDDDDTTtTTTT."]
HONK = {3: "bbKKKKWWKKK.....", 4: "..KKKWWWWKK.....", 5: "BBBKKWWWKKK....."}
GP = dict(K=(20, 22, 32), h=(78, 88, 116), W=(244, 246, 250), b=(70, 74, 92), B=(44, 46, 60), C=(188, 170, 148), D=(140, 118, 96), T=(96, 70, 54), t=(128, 98, 74))
def goose(k, flip, honk, lit):
    im = Image.new('RGBA', (16, 20), (0, 0, 0, 0))
    for y, row in enumerate(GOOSE):
        for x, ch in enumerate(HONK.get(y, row) if honk else row):
            if ch == 'e': im.putpixel((x, y), (255, 30, 24, 255) if lit else tuple(int(230 * k) for _ in 'rgb') + (255,))
            elif ch != '.': im.putpixel((x, y), tuple(int(v * k) for v in GP[ch]) + (255,))
    return im.transpose(Image.Transpose.FLIP_LEFT_RIGHT) if flip else im
def flock(x0, x1, seed):
    r = random.Random(seed); lay = Image.new('RGBA', (W, H), (16, 36, 70, 255))
    for dx, dy, k in ((17, 21, .34), (19, 22, .9)):
        for row, y in enumerate(range(-12 + (k < .5) * 11, H, dy)):
            for x in range(x0 - 20 + (row % 2) * 7, x1 + 8, dx):
                s = goose(k * r.uniform(.9, 1.08), r.random() < .5, r.random() < .3, OPEN)
                lay.paste(s, (x + r.randint(-2, 2), y + r.randint(-2, 2)), s)
    A = np.asarray(lay, np.float32)[..., :3]
    eye = ((A[..., 0] > 250) & (A[..., 1] < 40))[..., None].astype(np.float32)
    reg = ((xx >= x0) & (xx <= x1))[..., None].astype(np.float32)
    edge = np.clip(np.minimum(np.abs(xx - TL), np.abs(xx - TR)) / 14, .4, 1)[..., None]
    gfx.img = gfx.img * (1 - reg) + reg * A * np.maximum(edge, eye)
    if OPEN: add_glow(eye * reg, (255, 30, 20), 1.6, 1.3)
gfx.img[:] = C((8, 16, 34))
flock(0, TL - 2, 4); flock(TR + 2, W - 1, 9)

# ------------------------------------------------------------------ playfield: a frozen lake under the northern lights
pmask = mask(lambda d, s: d.rounded_rectangle(s(TL + 3, 3, TR - 3, H + 40), radius=(TOPR - 3) * SS, fill=255))
tmask = mask(lambda d, s: d.rounded_rectangle(s(TL, 0, TR, H + 40), radius=TOPR * SS, fill=255))
HZ = 66                                          # shoreline
stops = [(0, (8, 14, 50)), (HZ - 1, (24, 52, 98)), (HZ, (58, 112, 158)), (120, (92, 156, 200)), (200, (84, 142, 194)), (320, (44, 84, 148))]
pf = np.stack([np.interp(yy, [a for a, _ in stops], [c[i] for _, c in stops]) for i in range(3)], -1).astype(np.float32)
sky = (yy < HZ)[..., None].astype(np.float32)
aur = np.zeros((H, W, 3), np.float32)
for y0, amp, wl, ph, h_, c1, c2, k in ((44, 9, 34, 0, 30, (60, 255, 160), (150, 70, 255), 1.0), (32, 7, 25, 2.1, 24, (70, 240, 210), (240, 70, 190), .75), (56, 5, 21, 4, 26, (120, 255, 120), (60, 150, 255), .6)):
    base = y0 + amp * np.sin(xx / wl * 1.7 + ph + .5 * math.sin(tau * FRA)) + 3 * np.sin(xx / 9 + ph + tau * FRA)
    up = (base - yy) / h_                        # 0 at the bright hem, 1 at the faded top
    v = np.where(up >= 0, np.exp(-up * 2.2), np.exp(up * 14))
    v = v * (.62 + .38 * np.sin(xx * .9 + 2.5 * np.sin(xx / 7 + ph) + tau * FRA)) * k
    q = np.clip(up, 0, 1)[..., None]
    aur += v[..., None] * (C(c1) * (1 - q) + C(c2) * q)
rs = random.Random(5)
comp(tmask, (70, 90, 120)); comp(pmask, pf)
for _ in range(60): comp(ell(rs.uniform(88, 288), rs.uniform(5, 60), rs.choice((.4, .5, .8))) * pmask * rs.uniform(.4, 1), (240, 248, 255))
gfx.img += aur * sky * pmask * .85
refl = np.zeros_like(aur); refl[HZ:HZ * 2] = aur[HZ - 1::-1][:HZ]          # the lights mirrored in the ice
gfx.img += np.asarray(refl) * pmask * (np.clip(1 - (yy - HZ) / 62, 0, 1) * .26)[..., None]
# the Rockies
def ridge(pts, rock, snow, seed, cap):
    m = poly(pts + [(300, HZ), (70, HZ)]) * pmask * sky
    top = np.interp(xx[0], [p[0] for p in pts], [p[1] for p in pts]); slope = np.gradient(top)
    n = noise(5, seed, 12); lit = np.where(slope < 0, .72, 1.12)[None, :] * (.75 + .5 * n)     # moonlight from the right
    cover = np.clip((top[None, :] + cap + 16 * (n - .5) * 2 - yy) / 3, 0, 1)
    c_ = C(rock) * (1 - cover[..., None]) + C(snow) * cover[..., None]
    comp(m, c_ * lit[..., None])
ridge([(70, 50), (92, 36), (106, 45), (126, 24), (142, 40), (154, 33), (172, 48), (196, 30), (212, 42), (236, 20), (254, 38), (268, 31), (300, 52)], (52, 70, 116), (178, 200, 236), 8, 13)
ridge([(70, 60), (100, 50), (128, 57), (150, 47), (180, 58), (208, 48), (236, 56), (262, 46), (300, 58)], (32, 50, 88), (130, 160, 206), 11, 6)
def pine(x, y, h, k=1.0, snow=True):
    for j in range(4):
        f = j / 4; w_ = h * (.12 + .23 * f); ty = y - h + h * f * .74
        t_ = poly([(x, ty), (x + w_, ty + h * .36), (x - w_, ty + h * .36)]) * pmask
        comp(t_, (int(16 * k), int(58 * k), int(56 * k)))
        if snow: comp(poly([(x, ty), (x + w_ * .1, ty + h * .3), (x - w_, ty + h * .36)]) * pmask * .55, (170, 210, 230))
for x in range(86, 282, 6): pine(x + rs.uniform(-2, 2), HZ + 1, rs.uniform(8, 14), rs.uniform(.7, 1.1))
# ice texture, cracks and skate marks
n1, n2 = noise(5, 5, 4), noise(4, 9, 22)
ice = pmask * (1 - sky)
gfx.img = gfx.img * (1 - ice) + ice * gfx.img * (.78 + .3 * n1 + .16 * n2)[..., None]
gfx.img *= 1 - ice * (.28 * np.clip(np.abs(xx - CX) / 105, 0, 1) ** 2)[..., None]
for _ in range(46):                              # long shallow skate arcs
    x, y = rs.uniform(84, 280), rs.uniform(72, 318); r_, a0 = rs.uniform(24, 90), rs.uniform(0, tau); da = rs.uniform(.25, .7)
    comp(line([P(x + r_ * math.cos(a0 + 3.14), y + r_ * math.sin(a0 + 3.14), r_, a0 + da * k / 8) for k in range(9)], .5) * ice * rs.uniform(.12, .34), (236, 248, 255))
for x, y, a in ((262, 196, 2.4), (96, 236, -.5), (222, 224, 1.2)):
    for b_ in range(3):
        p = [(x, y)]; aa = a + (b_ - 1) * .9
        for _ in range(5): aa += rs.uniform(-.5, .5); p.append(P(*p[-1], rs.uniform(4, 8), aa))
        comp(line(p, .7) * ice * .4, (226, 244, 255))
# rink paint under the ice
def paint(m, col, k): comp(m * ice * k, col)
paint(line([(84, 122), (277, 122)], 3), (36, 92, 220), .62); paint(line([(84, 226), (277, 226)], 3), (36, 92, 220), .55)
MY = 160
paint(line([(84, MY), (277, MY)], 2.6), (214, 40, 54), .55)
paint(ell(CX, MY, 33), (190, 222, 244), .35); paint(ring(CX, MY, 34, 1.8), (36, 92, 220), .7)
paint(leaf(CX, MY + 1, 56), (216, 24, 38), .85)
for x in (112, 246): paint(ring(x, 246, 17, 1.2), (214, 40, 54), .5); paint(ell(x, 246, 2.6), (214, 40, 54), .6)
paint(line([(84, 71), (277, 71)], 1.4), (214, 40, 54), .55)
cr = mask(lambda d, s: d.pieslice(s(CX - 25, 71 - 21, CX + 25, 71 + 21), 0, 180, fill=255)); paint(cr, (92, 190, 255), .75)
paint(mask(lambda d, s: d.arc(s(CX - 25, 50, CX + 25, 92), 0, 180, fill=255, width=int(1.4 * SS))), (214, 40, 54), .8)
# snowdrifts at the near shore
for y0, amp, wl, c_, k in ((296, 5, 26, (150, 186, 226), .55), (308, 4, 17, (214, 232, 250), .8)):
    e_ = y0 + amp * np.sin(xx / wl + y0) - 9 * (np.abs(xx - CX) / 100) ** 2
    m = np.clip((yy - e_) / 2.5, 0, 1)[..., None] * pmask * k
    comp(m, C(c_) * (1.05 - .3 * np.clip((yy - e_) / 26, 0, 1))[..., None])
for x, y, h in ((90, 318, 26), (101, 321, 19), (270, 318, 25), (260, 322, 18)): pine(x, y, h, 1.2)

# ------------------------------------------------------------------ parts
def wall(pts, w=3.4):
    a = line(pts, w); shadow(a, (1, 2), 1.2, .5); steel(a, .8, 2.6)
    comp(line([(x - .5, y - .5) for x, y in pts], .7) * .8, (255, 255, 255))
def rockface(pts, seed, base=(92, 104, 128)):
    m = poly(pts) * pmask; shadow(m, (2, 4), 2.4, .6)
    n = noise(5, seed, 26); gy_, gx_ = np.gradient(n)
    solid(m, base, (206, 220, 240), (28, 34, 56), 2.2, 5)
    comp(m * .75, np.clip(gfx.img * (.8 + 7 * (gx_ + gy_))[..., None], 0, 255))
    return m
def snowcap(blobs):
    a = np.zeros((H, W, 1), np.float32)
    for x, y, rx, ry in blobs: a = np.maximum(a, ell(x, y, rx, ry))
    solid(a * pmask, (222, 236, 252), (255, 255, 255), (120, 156, 206), 1.4, 4)

# plunger lane
wall([(PL0 - 1, 324), (PL0 - 1, 72)], 3)
comp(mask(lambda d, s: d.rectangle(s(PL0 + 1, 66, PL1 - 1, 320), fill=255)) * .72, (10, 26, 66))
for k in range(12):                              # a ladder of little leaves runs up the lane
    y = 86 + k * 14; lit = k % 4 == 0
    a = leaf((PL0 + PL1) / 2, y, 8.5); comp(a, (255, 80, 70) if lit else (150, 34, 48)); add_glow(a, (255, 50, 40), 1.8, 1.1 if lit else .1)

# NIAGARA: the barrel lock
FX, FT, FB = 106, 62, 112
rockface([(80, 40), (90, 37), (104, 42), (119, 40), (131, 50), (135, 72), (131, 92), (136, 108), (129, 118), (80, 122)], 21)
wat = poly([(90, FT - 5), (98, FT - 1), (106, FT), (114, FT - 1), (123, FT - 5), (126, FB), (88, FB)])
river = poly([(101, 45), (112, 45), (117, 51), (123, FT - 5), (114, FT - 1), (106, FT), (98, FT - 1), (90, FT - 5), (96, 51)])
comp(river, (62, 158, 204)); comp(river * (.5 + .5 * np.sin(yy * 1.5 + 1.6 * np.sin(xx / 4) - tau * FRW))[..., None] ** 3 * .6, (220, 246, 255))
rw = np.random.default_rng(2); col_ = np.convolve(rw.random(W + 4), np.ones(2) / 2, 'same')[:W]; ph_ = rw.random(W) * tau; fq = rw.integers(1, 3, W)
fall = .5 + .5 * np.sin((yy - FT) * tau / 25 * 1.0 - tau * FRW * 2 + ph_[None, :] * fq[None, :])
v = np.clip(.25 + .55 * col_[None, :] + .35 * fall * col_[::-1][None, :], 0, 1)[..., None]
comp(wat, C((40, 124, 184)) * (1 - v) + C((240, 252, 255)) * v)
comp(wat * np.exp(-((yy - FT) / 5) ** 2)[..., None] * .7, (120, 226, 220))
# plunge pool with a whirl in it
pool = ell(FX + 2, 118, 27, 12); solid(ell(FX + 2, 118.5, 30, 14.5) * pmask, (150, 170, 200), (246, 252, 255), (60, 78, 116), 1.6, 4)
comp(pool * pmask, (22, 96, 148))
an = np.arctan2((yy - 119) * 2.2, xx - FX - 2); di = np.hypot(xx - FX - 2, (yy - 119) * 2.2)
sw = np.clip(np.sin(an * 2 + di * .55 - tau * FRW) * 1.6 - .5, 0, 1)
comp(pool * pmask * sw[..., None] * .75, (190, 240, 255)); comp(ell(FX + 2, 119, 8, 4), (4, 20, 44)); add_glow(ring(FX + 2, 119, 9, 1.2, 4.6), (90, 230, 255), 2.5, 1.0)
rf = random.Random(3)
for k in range(17):
    x = 87 + k * 2.5; q = rf.uniform(2, 4) * (1 + .15 * math.sin(tau * (FRW + k / 5)))
    comp(blur(ell(x, FB - 1 + rf.uniform(-1.5, 1.5), q), .8) * pmask * .85, (244, 252, 255))
add_glow(wat * (yy > FB - 14)[..., None], (170, 230, 255), 6, .35)
snowcap([(87, 39, 8, 3), (95, 40, 5, 2.4), (120, 41.5, 6, 2.6), (128, 48, 4.6, 3), (133, 58, 2.6, 3)])
def barrel(x, y, a, z=1.0):
    b = poly(rot([(-7, -3.6), (-3.5, -5), (3.5, -5), (7, -3.6), (7, 3.6), (3.5, 5), (-3.5, 5), (-7, 3.6)], x, y, a, z)); shadow(b, (1, 2), 1.2, .5); wood(b, 1.3, 3.4)
    for v_ in (-2.4, 0, 2.4): comp(line(rot([(-6.6, v_), (6.6, v_)], x, y, a, z), .5) * .55, (70, 36, 16))
    for u in (-4.4, 4.4): comp(line(rot([(u, -4.8), (u, 4.8)], x, y, a, z), 1.3), (74, 84, 108)); comp(line(rot([(u - .3, -4.6), (u - .3, -1)], x, y, a, z), .6), (214, 226, 244))
if SPELL: add_glow(ring(FX + 2, 119, 24, 3, 11), (90, 255, 170), 5, 1.1)
for k in range(3):                               # arrows into the whirlpool, chasing once CANADA is spelled
    y = 137 + k * 6.5; on = SPELL and k == ARROW
    a = line([(FX - 5, y + 4), (FX + 2, y), (FX + 9, y + 4)], 2.2); comp(np.roll(a, 1, 0) * .5, (8, 20, 50))
    comp(a, (150, 255, 200) if on else ((40, 170, 110) if SPELL else (34, 66, 104)))
    if on: add_glow(a, (70, 255, 160), 3, 1.3)

# HOCKEY NET: the gate
GX, GT, GB = CX, 32, 71
def net():
    fw, bw = 20, 14
    if OPEN: add_glow(rrect(GX - fw, GT, GX + fw, GB, 4), (255, 70, 50), 10, 1.0)
    back = poly([(GX - fw, GT + 1), (GX + fw, GT + 1), (GX + fw, GB), (GX - fw, GB)])
    shadow(back, (2, 3), 2.4, .5)
    g = np.clip(np.hypot(xx - GX, (yy - GB + 14) * .9) / 26, 0, 1)[..., None]
    if OPEN: comp(back, C((255, 255, 244)) * (1 - g) + C((255, 146, 84)) * g); add_glow(back, (255, 214, 160), 5, .7)
    else: comp(back, C((40, 66, 112)) * (1 - g) + C((14, 26, 58)) * g)
    mesh = np.zeros((H, W, 1), np.float32)
    for k in range(-14, 15):
        x = GX + k * 4.6
        mesh = np.maximum(mesh, np.maximum(line([(x, GT), (x + 22, GB)], .6), line([(x, GT), (x - 22, GB)], .6)))
    comp(mesh * back * (.55 if OPEN else .75), (176, 60, 40) if OPEN else (226, 236, 250))
    fold = [line([(GX + sg * fw, GT + 1), (GX + sg * bw, GT + 8), (GX + sg * bw, GB - 5), (GX + sg * fw, GB)], .9) for sg in (-1, 1)] + [line([(GX - bw, GT + 8), (GX + bw, GT + 8)], .9)]
    for f in fold: comp(f * .7, (250, 250, 255) if not OPEN else (200, 80, 50))
def goalie(x, y):
    J, JH, JL = (206, 24, 38), (255, 130, 120), (92, 8, 20); WHT = ((228, 234, 246), (255, 255, 255), (110, 126, 164))
    body = np.maximum(poly([(x - 7, y - 25), (x + 7, y - 25), (x + 10, y - 13), (x + 8, y - 8), (x - 8, y - 8), (x - 10, y - 13)]), line([(x - 13, y - 14), (x - 6, y - 23), (x + 6, y - 23), (x + 13, y - 15)], 5))
    shadow(body, (1, 2), 1.5, .6); solid(body, J, JH, JL, 1.3, 3.4)
    comp(line([(x - 7.6, y - 12), (x + 7.6, y - 12)], 1.8), WH); comp(leaf(x, y - 17.5, 7), WH)
    for sg in (-1, 1):
        p = poly([(x + sg * 1, y - 11), (x + sg * 7, y - 12), (x + sg * 9.5, y), (x + sg * 2.5, y)]); solid(p, *WHT, 1.2, 3.4)
        for q in (3, 6.5): comp(line([(x + sg * 2, y - q), (x + sg * 8.6, y - q)], .8) * .8, J)
    st = line([(x - 13, y - 14), (x - 7, y - 1.5), (x + 3, y - .8)], 1.9); solid(st, WOOD, WOODHI, WOODLO, .7, 2)
    solid(rrect(x - 16.5, y - 18, x - 10, y - 9, 1.2), *WHT, 1, 3); solid(ell(x + 14, y - 16, 4.4, 4.8), *WHT, 1, 3); comp(ell(x + 14, y - 16, 2), (120, 60, 30))
    hd = ell(x, y - 30, 5.2, 5.8); solid(hd, *WHT, 1.3, 3.4); comp(ell(x, y - 29, 3.7, 3.3), (24, 28, 46))
    for u in (-2, 0, 2): comp(line([(x + u, y - 32), (x + u, y - 25.8)], .6), (222, 230, 244))
    comp(line([(x - 3.6, y - 28.4), (x + 3.6, y - 28.4)], .6), (222, 230, 244)); comp(leaf(x, y - 33.7, 3.6), J)
net()
def netframe():
    fr_ = np.maximum(line([(GX - 20, GB), (GX - 20, GT + 1), (GX + 20, GT + 1), (GX + 20, GB)], 3.2), np.maximum(ell(GX - 20, GT + 1, 1.6), ell(GX + 20, GT + 1, 1.6)))
    shadow(fr_, (1, 2), 1.2, .5); solid(fr_, (226, 26, 36), (255, 176, 160), (110, 6, 16), .9, 3)
netframe()
# goal light on the crossbar
steel(rrect(GX - 5, GT - 4, GX + 5, GT, 1), .7, 2)
gl = mask(lambda d, s: (d.pieslice(s(GX - 4.4, GT - 12, GX + 4.4, GT - 2), 180, 360, fill=255), d.rectangle(s(GX - 4.4, GT - 7, GX + 4.4, GT - 4), fill=255)))
if OPEN:
    a_ = math.pi * FRB
    for off in (0, math.pi):                     # rotating beam
        bm = poly([(GX, GT - 7), P(GX, GT - 7, 74, a_ + off - .16), P(GX, GT - 7, 74, a_ + off + .16)]) * pmask
        gfx.img += blur(bm, 2.5) * C((255, 40, 30)) * (np.exp(-np.hypot(xx - GX, yy - GT + 7) / 34) * .75)[..., None]
    comp(gl, sphere_shade(GX, GT - 7, 6, (255, 50, 40), (255, 240, 220)) * 1.2); add_glow(gl, (255, 40, 30), 7, 1.5)
else: comp(gl, sphere_shade(GX, GT - 7, 6, (120, 16, 24), (255, 170, 160)))

# MAPLE LEAF POP BUMPERS (autumn colours, upper right)
def leafpop(x, y, r, col, hit):
    add_glow(ell(x, y, r), col, 6, .55 + hit); sk = ell(x, y, r); shadow(sk, (2, 4), 2.2, .6); steel(sk, 1.4, 4)
    rg = ring(x, y, r * .84, 1.6); comp(rg, col); add_glow(rg, col, 2.5, .8 + hit)
    c_ = ell(x, y - .5, r * .72); comp(c_, sphere_shade(x, y - .5, r * .95, (236, 240, 250), (255, 255, 255)) * (1 + .25 * hit))
    lf = leaf(x, y - .2, r * 1.24); solid(lf, col, tuple(min(255, c + 90) for c in col), tuple(c * .4 for c in col), .9, 2.4); add_glow(lf, col, 2, .25 + .5 * hit)
pls = [0, 0, 0]
leafpop(233, 54, 14, (232, 30, 40), pls[0]); leafpop(254, 88, 12.4, (255, 176, 36), pls[1]); leafpop(221, 98, 13.2, (250, 104, 28), pls[2])

# ICE RESURFACER, driving back and forth across centre ice; it leaves the rink while the net is open
def resurfacer(x, y, sg, fr):
    X = lambda pts: [(x + sg * u, y + v_) for u, v_ in pts]
    wet = poly([(x - sg * 14, y + 7), (x - sg * 46, y + 7), (x - sg * 46, y + 12), (x - sg * 14, y + 12)])
    comp(wet * np.clip(1 - np.abs(xx - x) / 48, 0, 1)[..., None] * .75, (214, 246, 255))
    sh = poly(X([(-20, -4), (21, -4), (21, 11), (-20, 11)])); shadow(sh, (3, 5), 3, .65)
    tank = poly(X([(-2, -11), (17, -11), (20.5, -7), (20.5, 5), (-2, 5)])); solid(tank, (232, 238, 248), (255, 255, 255), (116, 132, 170), 1.6, 4)
    body = poly(X([(-19, -2), (-2, -2), (-2, 5), (20.5, 5), (20.5, 8), (-19, 8)])); solid(body, (30, 92, 206), (150, 206, 255), (8, 28, 90), 1.2, 3.6)
    comp(poly(X([(-2, -1), (20.5, -1), (20.5, 1.6), (-2, 1.6)])), (214, 26, 40)); comp(leaf(x + sg * 9, y - 5.6, 7.6), (214, 26, 40))
    solid(poly(X([(-24, 4), (-17, 4), (-16, 10.5), (-24, 10.5)])), (92, 104, 130), (216, 226, 242), (30, 36, 58), 1, 3)
    comp(line(X([(-17, -2), (-17, -9)]), 1.6), (40, 46, 70))
    dr = poly(X([(-14, -2), (-13, -9.5), (-7, -9.5), (-6, -2)])); solid(dr, (196, 30, 40), (255, 140, 130), (80, 8, 18), 1, 3)      # driver in a plaid jacket
    for u in (-12, -9.5, -7.2): comp(line(X([(u, -9), (u, -2)]), .6) * .7, (40, 10, 20))
    comp(line(X([(-13.6, -6), (-6.4, -6)]), .7) * .7, (40, 10, 20))
    hx, hy = x - sg * 10, y - 12.6; comp(ell(hx, hy, 3.1), sphere_shade(hx, hy, 3.6, (240, 190, 160), (255, 236, 220)))
    comp(poly([(hx - 3.6, hy - .8), (hx - 2.8, hy - 4.2), (hx + 2.8, hy - 4.2), (hx + 3.6, hy - .8)]), (30, 130, 90)); comp(line([(hx - 3.6, hy - 1), (hx + 3.6, hy - 1)], 1.3), WH); comp(ell(hx, hy - 4.8, 1.4), WH)
    comp(line(X([(-7, -7), (-3.4, -5)]), 1.4), (196, 30, 40)); comp(line(X([(-4, -7.4), (-2.6, -2.6)]), 1), (30, 34, 50))
    for u in (-10, 12):
        wx, wy = x + sg * u, y + 8.6; comp(ell(wx, wy, 4.3), sphere_shade(wx, wy, 5, (38, 42, 58), (150, 164, 190))); comp(ell(wx, wy, 1.9), (206, 216, 232))
        for j in range(3): p = P(wx, wy, 3.4, sg * tau * fr / 3 + j * tau / 3); comp(ell(*p, .55), (150, 160, 184))
    hl = ell(x + sg * 20.5, y - 3.6, 1.6); comp(hl, (255, 250, 210)); add_glow(hl, (255, 236, 150), 4, 1.3)
    if fr < .5: b_ = ell(x - sg * 3.4, y - 11.5, 1.3); comp(b_, (255, 190, 50)); add_glow(b_, (255, 160, 30), 3, 1.4)


# BEAVER DAM on the right wall, with the beaver on top
rb = random.Random(14)
dam = poly([(279, 118), (268, 125), (256, 140), (254, 148), (260, 158), (279, 170)]) * (xx < PL0 - 2)[..., None]
shadow(dam, (-2, 4), 2.5, .65); comp(dam, (52, 30, 18))
for k in range(46):
    y = rb.uniform(122, 168); f = 1 - abs(y - 146) / 26; x1 = 279 - 24 * max(.1, f); a = rb.uniform(-.55, .55); L = rb.uniform(9, 17); x = rb.uniform(x1 + 3, 277)
    s_ = line([(x - L / 2 * math.cos(a), y - L / 2 * math.sin(a)), (x + L / 2 * math.cos(a), y + L / 2 * math.sin(a))], rb.uniform(1.5, 2.6)) * blur(dam, .4) * (xx < PL0 - 2)[..., None]
    t_ = rb.uniform(.55, 1.05); comp(np.roll(s_, 1, 0) * .5, (20, 10, 8)); solid(s_, tuple(c * t_ for c in (168, 112, 66)), (244, 204, 150), (60, 32, 18), .8, 2.4)
for k in range(5):                               # gnawed stick ends poke out along the edge
    x, y = ((264, 130), (258, 138), (254, 147), (257, 155), (265, 162))[k]; e_ = line([(x, y), (x + 7, y + (y - 146) * -.2)], 2.4); shadow(e_, (0, 2), 1, .4); wood(e_, .8, 2.6); comp(ell(x, y, 1.2), (250, 226, 180))
snowcap([(274, 120, 4, 2), (267, 126.5, 3.6, 1.8), (261, 134, 2.8, 1.8)])
def beaver(x, y):
    sl = TAIL; F_, FH, FL = (128, 78, 44), (206, 146, 94), (52, 26, 14)
    tl = poly(rot([(0, -3.5), (8, -5), (15, -4), (17, 0), (15, 4), (8, 5), (0, 3.5)], x - 5, y + 6, math.pi + .12 + .55 * sl, .92)); shadow(tl, (1, 2 + 3 * sl), 1.4, .55); solid(tl, (84, 66, 66), (166, 146, 142), (30, 22, 28), 1.1, 3.4)
    for u in range(3, 16, 3):
        for q in (-1, 1): comp(line(rot([(u, -4), (u + 3 * q, 4)], x - 5, y + 6, math.pi + .12 + .55 * sl, .92), .45) * tl * .7, (36, 26, 32))
    bd = ell(x + 1, y + 3, 8, 7.6); shadow(bd, (1, 3), 1.6, .5); solid(bd, F_, FH, FL, 2, 5); comp(blur(ell(x + 1, y + 5, 4.6, 4.4), .8) * .7, (184, 130, 86))
    for sg in (-1, 1): solid(ell(x + sg * 5.2, y - 9.2, 2.1), F_, FH, FL, .8, 3)
    hd = ell(x, y - 5, 7, 6.2); solid(hd, (142, 88, 50), (222, 164, 110), FL, 1.8, 4.6)
    comp(ell(x, y - 2.4, 4.4, 3), (196, 146, 102)); comp(ell(x, y - 4.2, 2, 1.4), (30, 18, 20)); comp(ell(x - .6, y - 4.7, .6), (190, 170, 170))
    for sg in (-1, 1): comp(ell(x + sg * 3.6, y - 6.4, 1.25), (16, 10, 14)); comp(ell(x + sg * 3.6 - .4, y - 6.9, .45), (255, 255, 255))
    comp(mask(lambda d, s: d.rectangle(s(x - 1.7, y - 1.4, x + 1.7, y + 1.8), fill=255)), (255, 250, 226)); comp(line([(x, y - 1.4), (x, y + 1.8)], .4), (130, 100, 70))
    for sg in (-1, 1): solid(ell(x + sg * 4, y + 3.4, 1.8, 1.5), F_, FH, FL, .7, 2.6)
beaver(267, 142)

# C-A-N / A-D-A puck targets, two banks in a V (the same places as PUCK_X, PUCK_Y in game.c)
PUCKS = ((112, 168), (119, 180), (126, 192), (222, 196), (229, 184), (236, 172))
def font(z, _c={}):
    if z not in _c: _c[z] = ImageFont.truetype(os.path.join(HERE, 'fonts', 'BarlowCondensed-ExtraBold.ttf'), z)
    return _c[z]
def puck(x, y, ch, on):
    b = np.maximum(ell(x, y + 2, 7.4, 6.6), ell(x, y, 7.4, 6.6)); shadow(b, (2, 3), 1.6, .6); solid(b, (34, 36, 50), (132, 146, 176), (4, 4, 12), 1.1, 3)
    t = ell(x, y - .4, 6.2, 5.5); comp(t, (206, 24, 38) if on else (48, 52, 70))
    if on: add_glow(t, (255, 40, 40), 3.5, .7)
    m = Image.new('L', (W * 4, H * 4), 0); ImageDraw.Draw(m).text((x * 4, (y - .3) * 4), ch, font=font(40), fill=255, anchor='mm')
    comp(np.asarray(m.resize((W, H), Image.BOX), np.float32)[..., None] / 255, (255, 255, 255) if on else (170, 180, 204))
for k, (x, y) in enumerate(PUCKS): puck(x, y, 'CANADA'[k], ON or SPELL)

# LOONIE: a spinning gold dollar guarding the middle
def loonie(x, y, r, fr):
    c_ = math.cos(tau * fr); w_ = max(.16, abs(c_))
    poly11 = lambda z, dx=0: poly([(x + dx + z * w_ * math.sin(k * tau / 11), y - z * math.cos(k * tau / 11)) for k in range(11)])
    ed = np.maximum(poly11(r, 1.3), poly11(r)); shadow(ell(x, y, r), (2, 4), 2, .5); solid(ed, (170, 112, 28), (255, 226, 140), (84, 48, 10), .9, 3)
    f = poly11(r - .8); solid(f, (240, 184, 62), (255, 246, 190), (150, 92, 22), 1.6, 4); add_glow(f, (255, 200, 80), 4, .5)
    if w_ > .3:
        q = lambda pts: [(x + u * w_ * r / 10, y + v_ * r / 10) for u, v_ in pts]
        loon = [(-7.6, 1.2), (-4.6, -.8), (-.6, -1), (1, -2.4), (1, -4.6), (2.4, -6), (4.4, -5.8), (8.2, -4.2), (4.6, -3.6), (4.6, .6), (4.2, 2.2), (2.4, 3), (-5, 3)]
        comp(poly(q(loon)) * .95, (112, 62, 14)); comp(ell(*q([(-2.4, 1.2)])[0], 1.7 * w_, .8) * .9, (255, 232, 150))
        for v_ in (4.6, 6.2): comp(line(q([(-6, v_), (-2, v_ - .6), (2, v_), (6, v_ - .6)]), .6) * .8, (130, 76, 18))

# SYRUP kick hole (lower left)
def syrup(x, y):
    bt = poly([(x - 15, y - 7), (x - 12.4, y - 10), (x - 12.4, y - 13), (x - 8.6, y - 13), (x - 8.6, y - 10), (x - 6, y - 7), (x - 6, y + 6), (x - 15, y + 6)])
    shadow(bt, (1, 3), 1.5, .5); solid(bt, (190, 92, 18), (255, 206, 110), (84, 28, 4), 1.2, 4); add_glow(bt, (255, 150, 30), 2.5, .25)
    red(rrect(x - 13, y - 15.4, x - 8, y - 12.4, .8), .7, 2); comp(rrect(x - 14.6, y - 4.4, x - 6.4, y + 3.8, .8), (250, 244, 226)); comp(leaf(x - 10.5, y - .4, 6.6), (210, 26, 38))
    o = ell(x + 3, y, 9); shadow(o, (2, 3), 1.6, .55); wood(o, 1, 3.4); comp(ring(x + 3, y, 8.6, 1.2), (110, 122, 146))
    comp(ell(x + 3, y, 6.4), (214, 116, 20)); comp(ell(x + 3, y + .5, 4.9), (40, 14, 4)); add_glow(ring(x + 3, y, 6, 1.3), (255, 160, 40), 2.8, 1.0)
    comp(line([(x - 1.6, y - 2.4), (x + .6, y - 4.6)], .9), (255, 236, 180))
    dy = 1.5; comp(ell(x + 3, y - 4 + dy, 1.3, 1.9), (255, 180, 60))
syrup(103, 212)

# DOUBLE-DOUBLE: a donut round the extra ball hole
def donut(x, y):
    o = ell(x, y, 10); shadow(o, (2, 3), 1.8, .6); solid(o, (206, 144, 78), (255, 216, 150), (110, 62, 26), 1.6, 4.4)
    ic = poly([P(x, y, 8.6 + .8 * math.sin(k * tau / 40 * 7), k * tau / 40) for k in range(40)]); solid(ic, (255, 120, 178), (255, 222, 238), (180, 40, 104), 1.4, 4)
    sp_ = random.Random(8)
    for k in range(20):
        a = k * tau / 20 + sp_.uniform(-.1, .1); q = P(x, y, 5.6 if k % 2 else 7.6, a); b_ = sp_.uniform(0, 3); e_ = P(*q, 1.5, b_)
        comp(line([q, e_], .8), sp_.choice(((255, 240, 90), (90, 220, 255), (255, 255, 255), (130, 255, 150), (150, 80, 220))))
    comp(ell(x, y, 4.9), (170, 104, 50)); comp(ell(x, y + .3, 4.2), (16, 8, 16)); add_glow(ring(x, y, 9.8, 1), GRN, 3, .9)
donut(257, 206)

# RED CANOE slings, boards, outlanes
LOW = 26
def canoe(ax, ay, bx, by):
    L = math.hypot(bx - ax, by - ay) / 2; a = math.atan2(by - ay, bx - ax); x, y = (ax + bx) / 2, (ay + by) / 2
    hull = lambda k, w_: poly(rot([(u * L * k, w_ * (1 - abs(u) ** 2.2) * sg_) for sg_, us in ((1, np.linspace(-1, 1, 21)), (-1, np.linspace(1, -1, 21))) for u in us], x, y, a))
    h = hull(1, 6.4); shadow(h, (2, 4), 2, .6); red(h, 1.2, 4); g_ = hull(.84, 3.9); wood(g_, .7, 2.6); i_ = hull(.78, 2.9); comp(i_, (84, 46, 24))
    for u in np.linspace(-.7, .7, 8): comp(line(rot([(u * L, -4), (u * L, 4)], x, y, a), .6) * i_ * .6, (176, 116, 62))
    for u in (-.4, .1, .5): comp(line(rot([(u * L, -4), (u * L, 4)], x, y, a), 1.6) * g_, (226, 170, 100))
    pd = line(rot([(-.62 * L, 1.4), (.3 * L, -1)], x, y, a), 1.1); comp(pd, (250, 214, 150)); comp(ell(*rot([(.42 * L, -1.4)], x, y, a)[0], 2, 1.7), (250, 214, 150))
    add_glow(h, (255, 60, 50), 2.5, .3)
for sg in (1, -1):
    m = (lambda x: x) if sg == 1 else (lambda x: 2 * CX - x)
    canoe(m(114.5), 239, m(131), 267)
    p0, p1 = (m(96), 246 + LOW), (m(134), 268 + LOW)
    o = line([p0, p1], 7.6); shadow(o, (1, 2), 1.4, .55); solid(o, (226, 234, 246), (255, 255, 255), (116, 132, 172), 1, 3)     # rink boards: white, red cap, yellow kickplate
    q = lambda n: [(p0[0], p0[1] + n), (p1[0], p1[1] + n)]
    comp(line(q(-3.2), 1.6), (214, 26, 40)); comp(line(q(3), 1.8), (250, 200, 50))
    for f in (.3, .7): comp(ell(p0[0] + (p1[0] - p0[0]) * f, p0[1] + (p1[1] - p0[1]) * f, 1), (90, 108, 150))
    wall([(m(97), 214 + LOW), (m(97), 247 + LOW)], 2.6)
    a = ell(m(97), 240, 2.8); comp(a, sphere_shade(m(97), 240, 3.2, (226, 30, 42), (255, 220, 210)))
    lamp(m(90.5), 252, 2, (90, 255, 170), ON)
    kb = rrect(m(90.5) - 4, 308, m(90.5) + 4, 312, 1); steel(kb, .8, 2.4)

# ------------------------------------------------------------------ the moose, pixel sprite like the demon and the angel
SW, SH_ = 76, 54; c = SW // 2
im = Image.new('RGBA', (SW, SH_), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
def both(pts, col): d.polygon(pts, fill=col); d.polygon([(SW - 1 - x, y) for x, y in pts], fill=col)
def bothl(pts, col, w=1): d.line(pts, fill=col, width=w); d.line([(SW - 1 - x, y) for x, y in pts], fill=col, width=w)
A0, A1, A2 = (120, 78, 38, 255), (196, 142, 78, 255), (246, 208, 142, 255)
M0, M1, M2, M3 = (52, 30, 24, 255), (92, 56, 38, 255), (134, 86, 56, 255), (178, 126, 86, 255)
both([(30, 20), (24, 24), (17, 25), (9, 21), (4, 14), (1, 4), (5, 9), (6, 1), (10, 8), (13, 1), (15, 9), (19, 4), (20, 11), (25, 9), (23, 15), (25, 19), (30, 17)], A1)      # palmate antlers
both([(29, 20), (24, 24), (17, 25), (9, 21), (5, 15), (11, 19), (18, 21), (24, 20)], A0)
for p in ([(3, 7), (7, 14)], [(7, 4), (10, 13)], [(13, 4), (14, 13)], [(18, 7), (18, 14)], [(23, 10), (21, 15)]): bothl(p, A2)
bothl([(9, 16), (16, 17), (22, 17)], A2)
both([(27, 22), (18, 25), (15, 30), (20, 31), (28, 28)], M1); both([(25, 24), (19, 27), (18, 29), (25, 27)], (190, 128, 110, 255))                                             # ears
d.polygon([(c - 11, 19), (c + 10, 19), (c + 11, 28), (c + 8, 35), (c + 11, 42), (c + 11, 48), (c + 7, 52), (c - 8, 52), (c - 12, 48), (c - 12, 42), (c - 9, 35), (c - 12, 28)], fill=M1)
d.polygon([(c - 10, 20), (c - 1, 20), (c - 2, 36), (c - 7, 35), (c - 11, 28)], fill=M2); d.polygon([(c + 6, 24), (c + 11, 28), (c + 8, 35), (c + 5, 36)], fill=M0)
d.ellipse((c - 13, 36, c + 12, 52), fill=M2); d.ellipse((c - 12, 37, c + 6, 47), fill=M3); d.arc((c - 13, 36, c + 12, 52), 10, 110, fill=M1, width=2)                        # big soft muzzle
for sg in (-1, 1): x = c + sg * 6; d.ellipse((x - 3, 39, x + 2, 43), fill=M0); d.point((x - 2, 39), fill=(230, 180, 140, 255))
d.arc((c - 9, 40, c + 8, 49), 20, 160, fill=M0, width=1); d.rectangle((c - 3, 49, c + 1, 50), fill=(255, 250, 232, 255)); d.line((c - 1, 49, c - 1, 50), fill=M1)
for sg in (-1, 1):
    x = c + sg * 7 - (sg > 0); d.rectangle((x - 2, 27, x + 2, 31), fill=(255, 255, 255, 255)); d.rectangle((x - 1, 28, x + 1, 31), fill=(30, 18, 20, 255)); d.point((x - 1, 28), fill=(255, 255, 255, 255))
    d.line((x - 3, 26, x + 3, 26), fill=M0); d.line((x - 2, 32, x + 2, 32), fill=M0)
if SORRY:
    for sg in (-1, 1):
        x = c + sg * 7 - (sg > 0); d.rectangle((x - 2, 26, x + 2, 28), fill=M2 if sg < 0 else M1); d.line((x - 2, 29, x + 2, 29), fill=M0)
        d.line((x + sg * 3, 27, x - sg * 2, 24), fill=M0); d.rectangle((x - 1, 34, x + 1, 35), fill=(214, 120, 110, 255))
T0, T1, T2 = (128, 12, 26, 255), (214, 28, 42, 255), (255, 104, 96, 255)                                                                                                    # red toque with a pompom
d.polygon([(c - 12, 20), (c - 11, 12), (c - 6, 6), (c + 5, 6), (c + 10, 12), (c + 11, 20)], fill=T1); d.polygon([(c + 4, 6), (c + 10, 12), (c + 11, 20), (c + 6, 20)], fill=T0); d.line((c - 9, 13, c - 5, 8), fill=T2, width=2)
d.rounded_rectangle((c - 13, 17, c + 12, 24), 2, fill=T1); d.line((c - 12, 24, c + 11, 24), fill=T0); d.line((c - 12, 17, c + 11, 17), fill=T2)
for x in range(c - 11, c + 12, 3): d.line((x, 18, x, 23), fill=T0)
d.ellipse((c - 5, 0, c + 4, 8), fill=T0); d.ellipse((c - 4, 0, c + 2, 6), fill=T1); d.point([(c - 3, 2), (c, 1), (c - 1, 4), (c + 2, 3), (c - 4, 5), (c + 1, 6)], fill=T2)
A = np.asarray(im).copy(); al = A[..., 3] > 0; gr = np.zeros_like(al)
for ax, ay in ((1, 0), (-1, 0), (0, 1), (0, -1)): gr |= np.roll(np.roll(al, ay, 0), ax, 1)
A[gr & ~al] = (20, 14, 26, 255)
A = np.asarray(Image.fromarray(A).resize((int(SW * 1.25), int(SH_ * 1.25)), Image.NEAREST)).astype(np.float32)
# the toque's maple leaf, point up and stem down, drawn at the table's own pixels with a dark edge
LEAF = ('......#......', '.....###.....', '...#.###.#...', '...#######...', '#...#####...#', '##.#######.##', '#############',
        '.###########.', '..#########..', '...#######...', '..#########..', '......#......', '......#......')
lf = np.pad(np.array([[q == '#' for q in row] for row in LEAF]), 1); ed = lf.copy()
for ax, ay in ((1, 0), (-1, 0), (0, 1), (0, -1)): ed |= np.roll(np.roll(lf, ay, 0), ax, 1)
lx, ly = int((c - .5) * 1.25) - 7, 15
A[ly:ly + 15, lx:lx + 15][ed] = T0; A[ly:ly + 15, lx:lx + 15][lf] = (255, 255, 255, 255)
hh, ww = A.shape[:2]; x0, y0 = CX - ww // 2, 231
a = np.zeros((H, W, 1), np.float32); col = np.zeros((H, W, 3), np.float32)
a[y0:y0+hh, x0:x0+ww, 0] = A[..., 3] / 255; col[y0:y0+hh, x0:x0+ww] = A[..., :3]
shadow(a, (2, 4), 2.4, .55); comp(a, col)

# ELBOWS UP! rink sign on a wooden post by the cliff, left of the net (backdrop only, the ball never touches it)
def sign(x0, y0, x1, y1):
    for x, yb in ((x1 - 6, 69),): p = line([(x, y0 + 4), (x, yb)], 3); shadow(p, (1, 2), 1.2, .5); wood(p, .8, 2.8)
    f = rrect(x0, y0, x1, y1, 3.5); shadow(f, (2, 4), 2.2, .65); wood(f, 1, 3.4)
    b_ = rrect(x0 + 2, y0 + 2, x1 - 2, y1 - 2, 2); comp(b_, C((206, 20, 36)) * (1.12 - .4 * np.clip((yy - y0) / (y1 - y0), 0, 1))[..., None]); add_glow(f, (255, 50, 50), 4, .35)
    for s_, y, z, c_ in (('ELBOWS', y0 + 10.8, 16, (255, 255, 255)), ('UP!', y0 + 24.6, 19, (255, 222, 90))):
        m = Image.new('L', (W * 4, H * 4), 0); ImageDraw.Draw(m).text(((x0 + x1) * 2, (y + z * .36) * 4), s_, font=font(z * 4), fill=255, anchor='ms')
        m = np.asarray(m.resize((W, H), Image.BOX), np.float32)[..., None] / 255
        comp(np.roll(np.roll(m, 1, 0), 1, 1) * .8, (70, 0, 12)); comp(m, c_); add_glow(m, c_, 1.6, .25)
    for k, (x, y) in enumerate(((x0 + 6, y1 - 11), (x0 + 6, y1 - 5.5), (x1 - 6, y1 - 11), (x1 - 6, y1 - 5.5))):      # blinking bulbs beside UP!
        on = (k + int(FRA * 12 + .5)) % 2 == 0; comp(ell(x, y, 1.5), (255, 240, 170) if on else (120, 60, 30))
        if on: add_glow(ell(x, y, 1.5), (255, 210, 90), 2.2, 1)
    snowcap([(x0 + 10, y0, 7, 1.8), (x0 + 21, y0 - .3, 6, 1.4), (x1 - 9, y0, 6, 1.7)])
sign(102, 15, 154, 49)

# ------------------------------------------------------------------ flippers: taped wooden hockey sticks
def flipper(px, py, tx, ty, w=6.4):
    def shape(ww, rt): return mask(lambda d, s: (d.line(s(px, py, tx, ty), fill=255, width=int(ww * SS)), d.ellipse(s(px - ww * .72, py - ww * .72, px + ww * .72, py + ww * .72), fill=255), d.ellipse(s(tx - rt, ty - rt, tx + rt, ty + rt), fill=255)))
    o, i_ = shape(w + 1.8, 3.2), shape(w - .5, 2.1)
    shadow(o, (2, 3), 1.6, .65); solid(o, (214, 24, 38), (255, 160, 150), (96, 6, 18), 1, 3); solid(i_, (226, 168, 98), (255, 232, 180), (128, 76, 34), .9, 3)
    L = math.hypot(tx - px, ty - py); al_ = ((xx + .5 - px) * (tx - px) + (yy + .5 - py) * (ty - py)) / L
    tape = i_ * np.clip(al_ - L * .52, 0, 1)[..., None]; comp(tape, (34, 36, 48))
    for q in np.arange(L * .56, L + 2, 3.2): comp(i_ * np.clip(1 - np.abs(al_ - q) / .8, 0, 1)[..., None] * tape * .8, (120, 128, 150))
    steel(ell(px, py, 3.8), .8, 2.6); comp(leaf(px, py, 5.4), (214, 24, 38)); add_glow(o, (255, 60, 50), 2.5, .3)
def grey_flipper(s):                             # locked after a penalty: the colour drains out
    m = lambda x: x if s == 0 else 2 * CX - x
    flipper(m(138), 298, m(138 + L_FLIP * math.cos(A_DN)), 298 + L_FLIP * math.sin(A_DN))
    a = line([(m(138), 298), (m(138 + L_FLIP * math.cos(A_DN)), 298 + L_FLIP * math.sin(A_DN))], 9.5); comp(a * .62, (74, 84, 108))
def plunger():
    cap = rrect(PL0 + 2, 286, PL1 - 2, 300, 3); red(cap, 1, 3); add_glow(cap, (255, 50, 40), 4, .6)
def silver(cx, cy, r):
    dx, dy = (xx + .5 - cx) / r, (yy + .5 - cy) / r; dz = np.sqrt(np.clip(1 - dx * dx - dy * dy, 0, 1))
    up, dn = np.clip(-dy, 0, 1)[..., None], np.clip(dy, 0, 1)[..., None]
    env = C((250, 252, 255)) * up + C((90, 98, 130)) * dn + C((140, 148, 176)) * (1 - up - dn).clip(0, 1)
    sp = np.clip(dx * -.5 + dy * -.6 + dz * .7, 0, 1) ** 20
    return env * (.7 + .3 * dz[..., None]) + C((255, 255, 255)) * sp[..., None]
# banners and hats, drawn by the game over the table
def big(s_, y, z, c1, c2, edge, maxw=184):
    while font(z * 4).getlength(s_) > maxw * 4: z -= 1
    def t(st): m = Image.new('L', (W * 4, H * 4), 0); ImageDraw.Draw(m).text((CX * 4, y * 4), s_, font=font(z * 4), fill=255, anchor='mm', stroke_width=st); return np.asarray(m.resize((W, H), Image.BOX), np.float32)[..., None] / 255
    o_, m = t(13), t(0); shadow(o_, (3, 5), 3, .8); add_glow(o_, c2, 7, .7); comp(o_, edge); comp(t(5), (255, 255, 255))
    v_ = np.clip((yy - y + z * .36) / (z * .72), 0, 1)[..., None]; comp(m, C(c1) * (1 - v_) + C(c2) * v_)
def hat(x, y, a, kind, col, z=1.0):
    q = lambda p: poly(rot(p, x, y, a, z)) * pmask; hi, lo = tuple(min(255, c + 90) for c in col), tuple(c * .35 for c in col)
    dome = [(-6.5 * math.cos(t), -7.5 * math.sin(t)) for t in np.linspace(0, math.pi, 13)]
    if kind == 0:                                # ball cap
        b_, e_ = q(dome), q([(3, -1.6), (12.5, .4), (12, 2.2), (-6, 1.4), (-6.5, -.6)]); shadow(np.maximum(b_, e_), (2, 4), 1.8, .5)
        solid(b_, col, hi, lo, 1.2, 3.6); solid(e_, col, hi, lo, .8, 2.6); comp(q(rot([(u * 5, v * 5) for u, v in LEAF], 1.4, -3.4, 0)), WH)
    elif kind == 1:                              # toque
        b_, e_, p_ = q([(u, v * 1.15 - 1) for u, v in dome]), q([(-7.4, -2.4), (7.4, -2.4), (7.4, 1.6), (-7.4, 1.6)]), ell(*rot([(0, -10.6)], x, y, a, z)[0], 2.6 * z) * pmask
        shadow(np.maximum(b_, e_), (2, 4), 1.8, .5); solid(b_, col, hi, lo, 1.2, 3.6)
        for g in (e_, p_): solid(g, (228, 234, 246), (255, 255, 255), (120, 136, 176), .9, 3)
    else:                                        # fedora
        b_, e_ = q([(-6, 0), (-5, -7), (-1.5, -8), (0, -6.8), (1.5, -8), (5, -7), (6, 0)]), q([(-11, -.6), (-9, 1.8), (9, 1.8), (11, -.6), (6, -1), (-6, -1)]); shadow(np.maximum(b_, e_), (2, 4), 1.8, .5)
        solid(b_, col, hi, lo, 1.2, 3.6); comp(q([(-6, -2.8), (6, -2.8), (6, -.8), (-6, -.8)]), (24, 22, 34)); solid(e_, col, hi, lo, .8, 2.6)
def hat_at(x, y, k, a): hat(x, y, a, k % 3, ((214, 28, 40), (40, 96, 206), (112, 74, 46), (34, 38, 54), (30, 130, 88), (190, 150, 90))[k], 1.05)
def banner(k):
    if k == 0: big('PENALTY!', 150, 54, (255, 120, 96), (206, 14, 32), (60, 4, 16))
    if k == 1: big('HAT TRICK!', 150, 54, (255, 244, 170), (255, 166, 30), (92, 40, 6))
    if k == 2: big('GOAL!', 150, 76, (255, 255, 255), (255, 60, 40), (90, 4, 14))
if SORRY:                             # speech bubble from the moose
    bub = np.maximum(rrect(196, 197, 272, 228, 9), poly([(208, 224), (226, 224), (200, 272)])); ed = np.clip(blur(bub, 1.2) * 4, 0, 1)
    shadow(bub, (2, 4), 2.4, .6); comp(ed, (20, 14, 26)); comp(bub, (252, 253, 255))
    m = Image.new('L', (W * 4, H * 4), 0); ImageDraw.Draw(m).text((234 * 4, 212 * 4), 'Sorry', font=font(26 * 4), fill=255, anchor='mm'); comp(np.asarray(m.resize((W, H), Image.BOX), np.float32)[..., None] / 255, (200, 20, 36))
o = mask(lambda d, s: d.rounded_rectangle(s(TL, 0, TR, H + 40), radius=TOPR * SS, outline=255, width=int(2.6 * SS))); solid(o, (232, 238, 248), (255, 255, 255), (130, 146, 186), .8, 2.4)
o2 = mask(lambda d, s: d.rounded_rectangle(s(TL + 2.2, 2.2, TR - 2.2, H + 40), radius=(TOPR - 2) * SS, outline=255, width=int(1.1 * SS))); comp(o2, (224, 28, 42)); add_glow(o2, (255, 50, 50), 2.5, .4)

# ------------------------------------------------------------------ HUD, same boxes and type as the other boards
def thud(s, x, y, col, size=20, g=1., maxw=None):
    wid = lambda z: sum(font(z).getlength(q) for q in s)
    while maxw and size > 20 and wid(size) > maxw: size -= 1
    m = Image.new('L', (W * 4, H * 4), 0); d = ImageDraw.Draw(m); cx = (x - wid(size) / 2) * 4
    for q in s: d.text((cx, (y - font(size).getbbox('H')[1]) * 4), q, font=font(size * 4), fill=255); cx += font(size).getlength(q) * 4
    m = np.asarray(m.resize((W, H), Image.BOX), np.float32)[..., None] / 255
    comp(np.roll(np.roll(m, 1, 0), 1, 1) * .9, (2, 6, 20)); v = np.clip((yy - y) / (size * .75), 0, 1)[..., None]
    comp(m, np.clip(C(col) * (1.15 - .4 * v), 0, 255)); add_glow(m, col, 1.8, g * .35)
def box(x0, y0, x1, y1, e):
    comp(rrect(x0, y0, x1, y1, 4) * .86, (8, 18, 42))
    o = mask(lambda d, s: d.rounded_rectangle(s(x0, y0, x1, y1), radius=4 * SS, outline=255, width=int(1.2 * SS))); comp(o, e); add_glow(o, e, 2, .4)
LX, RX = 41, 334
box(8, 18, 76, 64, RD); thud('SCORE', 42, 23, ICE)
box(6, 70, 76, 116, GRN if SPELL else ICE)       # spell CANADA, then shoot the falls
if SPELL:
    if TAG: thud('SHOOT', LX, 75, GRN, 20); thud('FALLS', LX, 95, GRN, 20)
else:
    thud('SPELL', LX, 75, ICE); wd = [font(20).getlength(q) for q in 'CANADA']; x = LX - sum(wd) / 2
    for k, q in enumerate('CANADA'): thud(q, x + wd[k] / 2, 95, RD if ON else (72, 88, 124), 20, 1 if ON else 0); x += wd[k]
box(4, 206, 78, 240, GRN); thud('PENALTY', LX, 210, GRN, 20, .5)
for k in range(3): lamp(LX - 10 + k * 10, 231, 2.8, (255, 80, 80), ON)
box(6, 246, 78, 296, RD); thud('LEVEL 3', 42, 251, RD); thud('CANADA', 42, 273, WH, 22, 1., 64)
box(TR + 5, 18, W - 10, 64, RD); thud('HIGH', RX - 2, 23, ICE)
box(TR + 5, 70, W - 6, 160, RD if OPEN else ICE)
if OPEN:
    if TAG: thud('GATE', RX, 75, GD, 22); thud('OPEN', RX, 96, GD, 22)
    comp(ring(RX, 136, 21, 3), (50, 60, 92))
else:
    thud('GATE', RX, 75, ICE, 22, .5); thud('CLOSED', RX, 96, ICE, 22, .5)
    st = [line([(RX + sg * 15, 118), (RX - sg * 7, 149), (RX - sg * 15, 151)], 3) for sg in (-1, 1)]                    # crossed hockey sticks and a puck
    for sg, s_ in zip((-1, 1), st): solid(s_, WOOD, WOODHI, WOODLO, .8, 2.6); comp(s_ * (yy > 145)[..., None], (30, 32, 44)); comp(line([(RX - sg * 7, 149), (RX - sg * 15, 151)], 1), (150, 160, 186))
    pk = np.maximum(ell(RX, 151, 5, 2.4), ell(RX, 149, 5, 2.4)); solid(pk, (60, 66, 88), (190, 204, 230), (10, 12, 24), .8, 2.6)
box(TR + 5, 166, W - 6, 214, GRN); thud('BONUS', RX, 170, GRN, 20, .6)
box(TR + 5, 246, W - 10, 296, ICE)
for k in range(3):
    x = RX - 16 + k * 14; a = ell(x, 282, 4.5)
    if ON: comp(a, silver(x, 282, 4.5))
    else: comp(a, (22, 34, 70)); comp(ring(x, 282, 4.5, 1), (90, 108, 150))

out = np.clip(330 * np.tanh(gfx.img / 330) * 1.08, 0, 255)
cn = Image.new('L', (W * SS, H * SS), 0); ImageDraw.Draw(cn).rounded_rectangle((0, 0, W * SS - 1, H * SS - 1), radius=22 * SS, fill=255)
out = out * (np.asarray(cn.resize((W, H), Image.BOX), np.float32)[..., None] / 255)
out = out.astype(np.uint8)
if OUT.endswith('.npy'): np.save(OUT, out)
else: Image.fromarray(out).save(OUT)
