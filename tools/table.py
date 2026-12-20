import os
NOBALL = os.environ.get('NOBALL', '1') == '1'
NOFLIP = os.environ.get('NOFLIP', '1') == '1'
NOVALS = os.environ.get('NOVALS', '1') == '1'
LAMPS = os.environ.get('LAMPS', 'off')       # off | on | default (the mockup's)
JAW = os.environ.get('JAW', '0') == '1'
OUT = os.environ.get('OUT', '/tmp/layer.npy')
def LV(d): return d if LAMPS == 'default' else LAMPS == 'on'
LAUGH = os.environ.get('LAUGH', '0') == '1'
GATE_OPEN = os.environ.get('STATE', 'open') == 'open'
BALLPOS = (197, 176)
GATE_ON = os.environ.get("TAG", "on") == "on"
import sys, math, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image, ImageDraw
import gfx
from gfx import (W, H, SS, C, mask, comp, add_glow, noise, xx, yy, ell, poly, line,
                 sphere_shade, text_mask, text_w, FONT)
from PIL import ImageFont
_FD = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fonts')
_FONTS = {}
def _font(size, heavy=True):
    k = (size, heavy)
    if k not in _FONTS: _FONTS[k] = ImageFont.truetype(os.path.join(_FD, 'BarlowCondensed-ExtraBold.ttf' if heavy else 'BarlowCondensed-Bold.ttf'), size)
    return _FONTS[k]
def txtmask(s, x, y, size, center=True, track=0):
    """text with its cap tops at y; x is its centre (or left edge)"""
    f = _font(size)
    cap = f.getbbox('H')[1]
    w = sum(f.getlength(c) + track for c in s) - track
    x0 = x - w / 2 if center else x
    m = Image.new('L', (W * 4, H * 4), 0); d = ImageDraw.Draw(m)
    f4 = _font(size * 4)
    cx = x0 * 4
    for c in s:
        d.text((cx, (y + gfx.OY - cap) * 4), c, font=f4, fill=255); cx += (f.getlength(c) + track) * 4
    return np.asarray(m.resize((W, H), Image.BOX), np.float32)[..., None] / 255.0
def thud(s, x, y, col, size=20, g=1.0, center=True, maxw=None):
    while maxw and size > 20 and sum(_font(size).getlength(c) for c in s) > maxw: size -= 1
    comp(np.roll(np.roll(txtmask(s, x, y, size, center), 1, 0), 1, 1) * 0.9, (0, 0, 0))
    m = txtmask(s, x, y, size, center)
    vg = np.clip((yy - y) / (size * 0.75), 0, 1)[..., None]
    comp(m, np.clip(C(col) * (1.15 - 0.4 * vg), 0, 255))
    if g: add_glow(m, col, 1.8, g * 0.45)


TL, TR = 81, 294
PL0, PL1 = 279, 292
CX = 179
TOPR = 52

n1 = noise(6, 1, 3); n2 = noise(6, 2, 6)
gfx.img[:] = C((14, 10, 26)) * (0.6 + 0.8 * n1[..., None])

# ---------------------------------------------------------------- side panels: pixel-art wall of skulls
def skull_sprite(w, tone, turn, rng_):
    h = int(w * 1.05)
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    def sh(k): return tuple(int(min(255, c * k)) for c in tone) + (255,)
    cw = w - 1; ch = int(h * 0.72)
    d.ellipse((0, 0, cw, ch), fill=sh(0.75))
    d.ellipse((1, 0, cw - 3, ch - 3), fill=sh(1.0))
    d.ellipse((2, 1, cw // 2, ch // 3), fill=sh(1.25))
    jx0, jx1 = int(w * 0.22) + turn, int(w * 0.78) + turn
    d.rectangle((jx0, int(h * 0.6), jx1, h - 1), fill=sh(0.7))
    ey = int(h * 0.42); er = max(1, w // 6)
    for ex in (int(w * 0.32) + turn, int(w * 0.68) + turn):
        d.ellipse((ex - er, ey - er, ex + er, ey + er), fill=(8, 6, 8, 255))
        if GATE_OPEN: d.ellipse((ex - er + 1, ey - er + 1, ex + er - 1, ey + er - 1) if er > 1 else (ex, ey, ex, ey), fill=(235, 20, 20, 255))
    nx = w // 2 + turn
    d.polygon([(nx, int(h * 0.55)), (nx - 1, int(h * 0.66)), (nx + 1, int(h * 0.66))], fill=(10, 8, 10, 255))
    ty = int(h * 0.78)
    d.line((jx0 + 1, ty, jx1 - 1, ty), fill=(30, 26, 28, 255))
    for tx in range(jx0 + 1, jx1, 2):
        d.point((tx, ty + 1), fill=(25, 22, 24, 255))
    return im

def skull_wall(x0, x1, seed):
    rng_ = random.Random(seed)
    layer = Image.new('RGBA', (W, H), (4, 3, 5, 255))
    for depth, (n, wmin, wmax, k) in enumerate(((110, 9, 12, 0.25), (75, 12, 15, 0.42), (45, 15, 19, 0.66))):
        for i in range(n):
            w = rng_.randint(wmin, wmax)
            x = rng_.randint(x0 - w // 2, x1 - w // 2); y = rng_.randint(-w // 2, H - w // 2)
            g = int(150 * k + rng_.randint(-10, 10))
            spr_ = skull_sprite(w, (g, g, int(g * 1.02)), rng_.choice((-1, 0, 0, 1)), rng_)
            layer.alpha_composite(spr_, (x, y))
    arr_ = np.asarray(layer, np.float32)[..., :3]
    redm = ((arr_[..., 0] > 120) & (arr_[..., 1] < 50))[..., None].astype(np.float32)
    reg = ((xx >= x0) & (xx <= x1))[..., None].astype(np.float32)
    # darken toward the table edge and faint red underglow from the bottom
    edge = np.clip(np.minimum(np.abs(xx - TL), np.abs(xx - TR)) / 14, 0.35, 1)[..., None]
    red = C((60, 6, 8)) * np.clip((yy - 200) / 120, 0, 1)[..., None]
    gfx.img = gfx.img * (1 - reg) + reg * (arr_ * np.maximum(edge, redm) + red * 0.5)
    if GATE_OPEN: add_glow(redm * reg, (255, 0, 0), 1.5, 0.9)

skull_wall(0, TL - 2, 1)
skull_wall(TR + 2, W - 1, 2)

# ---------------------------------------------------------------- playfield base
tmask = mask(lambda d, s: d.rounded_rectangle(s(TL, 0, TR, H + 40), radius=TOPR * SS, fill=255))
pmask = mask(lambda d, s: d.rounded_rectangle(s(TL + 3, 3, TR - 3, H + 40), radius=(TOPR - 3) * SS, fill=255))

t = np.clip((yy - 20) / 260, 0, 1)[..., None]
top, mid, bot = C((34, 36, 105)), C((88, 22, 72)), C((118, 22, 16))
grad = np.where(t < 0.4, top * (1 - t / 0.4) + mid * (t / 0.4), mid * (1 - (t - 0.4) / 0.6) + bot * ((t - 0.4) / 0.6))
flesh = noise(4, 5, 4); cells = noise(3, 9, 8)
pf = grad * (0.75 + 0.5 * flesh[..., None]) * (0.92 + 0.16 * cells[..., None])
pf *= (1 - 0.4 * np.clip(np.abs(xx - CX) / 110, 0, 1) ** 2)[..., None]
comp(tmask, (90, 110, 140))
comp(pmask, pf)

# ribcage arcs radiating from the demon head (painted playfield art)
for i, r in enumerate(range(70, 175, 13)):
    a = mask(lambda d, s: d.arc(s(CX - r, 300 - r, CX + r, 300 + r), 205, 335, fill=255, width=int(3 * SS)))
    a = a * pmask * (0.55 - i * 0.04)
    comp(a, (55, 10, 18))
    h = mask(lambda d, s: d.arc(s(CX - r + 1, 300 - r + 1, CX + r - 1, 300 + r - 1), 210, 330, fill=255, width=SS))
    comp(h * pmask * (0.3 - i * 0.02), (230, 100, 80))

# glowing lava cracks, stronger toward the bottom
nc = noise(5, 21, 5)
ridge = 1 - np.abs(2 * nc - 1)
crack = np.clip((ridge - 0.965) / 0.035, 0, 1)
lw = np.clip((yy - 150) / 120, 0, 1)
ca = (crack * lw)[..., None] * pmask
comp(ca * 0.7, (255, 130, 40))
add_glow(ca, (255, 70, 10), 2, 0.7)
# cold circuit traces in the upper third
cw = np.clip((120 - yy) / 60, 0, 1)
nc2 = noise(5, 33, 7)
r2 = 1 - np.abs(2 * nc2 - 1)
cc = (np.clip((r2 - 0.975) / 0.025, 0, 1) * cw)[..., None] * pmask
comp(cc * 0.5, (70, 210, 255)); add_glow(cc, (40, 150, 255), 1.5, 0.3)

# ---------------------------------------------------------------- painted playfield art: bloody hand smear + claw slash
def rot(pts, cx, cy, ang):
    ca, sa = math.cos(ang), math.sin(ang)
    return [(cx + (x - cx) * ca - (y - cy) * sa, cy + (x - cx) * sa + (y - cy) * ca) for x, y in pts]
HCX, HCY, HA = 110, 301, -0.35
blood = C((70, 0, 6)); blood2 = C((35, 0, 3))
hand = np.zeros((H, W, 1), np.float32)
hand = np.maximum(hand, ell(HCX, HCY, 7, 8))
for (fx, fy, fl, fw) in ((-5.6, -7.5, 7.5, 2.0), (-1.9, -9.4, 9.4, 2.1), (2.1, -9, 8.8, 2.1), (5.8, -7, 7, 1.9)):
    p0 = rot([(HCX + fx, HCY + fy + 1), (HCX + fx * 1.15, HCY + fy - fl)], HCX, HCY, HA)
    hand = np.maximum(hand, line(p0, fw * 1.8))
hand = np.maximum(hand, line(rot([(HCX - 6, HCY + 1), (HCX - 14, HCY - 5)], HCX, HCY, HA), 4))
# drag smear downward
rgS = random.Random(8)
for k in range(7):
    x_ = HCX - 4 + k * 1.4 + rgS.uniform(-0.5, 0.5)
    sm = line([(x_, HCY + 3), (x_ + rgS.uniform(-1, 2), HCY + 10 + rgS.uniform(4, 14))], rgS.uniform(1.2, 2.4))
    hand = np.maximum(hand, sm * rgS.uniform(0.5, 0.85))
tex = (0.7 + 0.6 * noise(4, 41, 30))[..., None]
comp(np.clip(hand * tex, 0, 1) * 0.85 * pmask, blood)
comp(np.clip(hand * (tex - 0.9) * 3, 0, 1) * pmask * 0.6, blood2)
hedge = np.clip(hand - np.roll(np.roll(hand, 1, 0), 1, 1), 0, 1)
comp(hedge * pmask * 0.7, (200, 30, 30))
# glowing red demonic seal (lower right)
GX, GY = 251, 298
def sigil_mask():
    def f(d, s):
        w = lambda k: max(1, int(k * SS))
        d.ellipse(s(GX - 14.5, GY - 14.5, GX + 14.5, GY + 14.5), outline=255, width=w(0.9))
        d.ellipse(s(GX - 10.5, GY - 10.5, GX + 10.5, GY + 10.5), outline=255, width=w(0.9))
        for ox in (-4.5, -1.5, 1.5, 4.5):
            d.ellipse(s(GX + ox - 1.1, GY - 8, GX + ox + 1.1, GY - 5.6), outline=255, width=w(0.7))
            d.arc(s(GX + ox - 1.6, GY - 5.4, GX + ox + 1.6, GY - 0.2), 180, 360, fill=255, width=w(0.8))
            d.arc(s(GX + ox - 1.3, GY - 3.4, GX + ox + 0.6, GY - 1.2), 90, 330, fill=255, width=w(0.6))
        d.line(s(GX - 8, GY - 0.4, GX + 8, GY - 0.4), fill=255, width=w(1.0))
        for sg in (-1, 1):
            d.ellipse(s(GX + sg * 8.6 - 1, GY - 3.2, GX + sg * 8.6 + 1, GY - 1.2), outline=255, width=w(0.6))
            d.line(s(GX + sg * 5.8, GY - 0.4, GX + sg * 5.8, GY + 4.6), fill=255, width=w(0.8))
            d.ellipse(s(GX + sg * 8 - 1, GY + 3.4, GX + sg * 8 + 1, GY + 5.4), outline=255, width=w(0.6))
            d.arc(s(GX + sg * 5.3 - 2, GY + 5.5, GX + sg * 5.3 + 2, GY + 9.5), 0, 300 if sg < 0 else 240, fill=255, width=w(0.8))
        for ox in (-2.6, 0, 2.6):
            d.ellipse(s(GX + ox - 0.9, GY + 0.8, GX + ox + 0.9, GY + 2.8), outline=255, width=w(0.6))
        d.line(s(GX - 6, GY + 4.6, GX + 6, GY + 4.6), fill=255, width=w(1.0))
        # rune marks between the rings
        for k in range(6):
            ang = -math.pi / 2 + k * math.tau / 6
            cx_, cy_ = GX + 12.5 * math.cos(ang), GY + 12.5 * math.sin(ang)
            d.line(s(cx_ - 0.9, cy_ - 0.9, cx_ + 0.9, cy_ + 0.9), fill=255, width=w(0.6))
            d.line(s(cx_ - 0.9, cy_ + 0.9, cx_, cy_ - 1), fill=255, width=w(0.6))
    return mask(f)
sg_m = sigil_mask() * pmask
comp(ell(GX, GY, 15.5) * pmask * 0.75, (18, 0, 4))
add_glow(sg_m, (255, 0, 0), 2, 0.7)
comp(sg_m, (255, 40, 30))
comp(sg_m * 0.15, (255, 200, 170))

# ---------------------------------------------------------------- chaos star (background art, upper right; pulses blue on flipper press)
PULSE = float(os.environ.get('PULSE', '0'))
CSX, CSY, CSR = 249, 37, 21
arrows = [(0, 1.0, 1.0), (45, 0.45, 0.55), (90, 0.95, 0.5), (135, 0.85, 0.9), (180, 0.95, 0.75), (225, 0.8, 0.75), (270, 0.78, 0.9), (315, 1.0, 0.75)]
cm_ = np.zeros((H, W, 1), np.float32)
for ang_d, ln, hd in arrows:
    a_ = math.radians(ang_d)
    ux, uy = math.cos(a_), math.sin(a_); px_, py_ = -uy, ux
    L = CSR * ln; hl = CSR * 0.34 * hd; hw = CSR * 0.2 * hd
    tip = (CSX + ux * L, CSY + uy * L); base = (CSX + ux * (L - hl), CSY + uy * (L - hl))
    cm_ = np.maximum(cm_, line([(CSX, CSY), base], 2.0 + 0.8 * hd))
    cm_ = np.maximum(cm_, poly([tip, (base[0] + px_ * hw, base[1] + py_ * hw), (base[0] - px_ * hw, base[1] - py_ * hw)]))
cm_ = np.maximum(cm_, ell(CSX, CSY, 2.2))
cm_ = cm_ * pmask
comp(np.roll(np.roll(cm_, 2, 0), 1, 1) * 0.5, (10, 5, 20))
if PULSE > 0:
    add_glow(cm_, (60, 140, 255), 4, 2.2 * PULSE)
    rgP = random.Random(int(PULSE * 100))
    for ang_d, ln, hd in arrows:
        if rgP.random() > 0.35 + 0.5 * PULSE: continue
        a_ = math.radians(ang_d + rgP.uniform(-12, 12))
        pts = [(CSX + math.cos(a_) * CSR * ln * 0.6, CSY + math.sin(a_) * CSR * ln * 0.6)]
        for j in range(5):
            r_ = CSR * ln * (0.75 + j * 0.16)
            pts.append((CSX + math.cos(a_) * r_ + rgP.uniform(-2.2, 2.2), CSY + math.sin(a_) * r_ + rgP.uniform(-2.2, 2.2)))
        bl = line(pts, 0.8) * pmask
        add_glow(bl, (80, 160, 255), 2.5, 1.6 * PULSE); comp(bl * PULSE, (220, 240, 255))
comp(cm_, C((250, 250, 252)) * (1 - 0.35 * PULSE) + C((150, 205, 255)) * 0.35 * PULSE)

# ---------------------------------------------------------------- helpers
from PIL import ImageFilter
def shadow(a, off=(2, 3), blur=1.8, k=0.6):
    m = Image.fromarray(np.clip(a[..., 0] * 255, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(blur))
    b = np.roll(np.roll(np.asarray(m, np.float32) / 255, off[1], 0), off[0], 1)[..., None]
    gfx.img = gfx.img * (1 - k * b * pmask)

def wall(pts, w=3.5):
    a = line(pts, w)
    shadow(a, (1, 2), 1.2, 0.55)
    comp(a, (85, 90, 112))
    comp(line(pts, w * 0.55), (175, 182, 205))
    comp(line([(x - 0.5, y - 0.5) for x, y in pts], max(0.8, w * 0.22)), (250, 252, 255))

def lamp(x, y, r, col, on=True):
    a = ell(x, y, r)
    if on:
        comp(a, sphere_shade(x, y, r * 1.4, col, (255, 255, 255)))
        add_glow(a, col, r + 1.5, 1.1)
    else:
        comp(a, tuple(int(c * 0.22) for c in col))

def arrow(x, y, col, on=True, sz=5, ang=0):
    ca, sa = math.cos(ang), math.sin(ang)
    pts = [(0, -sz), (sz * 0.8, sz * 0.6), (0, sz * 0.2), (-sz * 0.8, sz * 0.6)]
    pts = [(x + px * ca - py * sa, y + px * sa + py * ca) for px, py in pts]
    a = poly(pts)
    if on:
        comp(a, col); add_glow(a, col, 3, 0.9)
        comp(poly([(x, y - sz + 1.5), (x + 1.2, y - 1), (x - 1.2, y - 1)]), (255, 255, 255))
    else:
        comp(a, tuple(int(c * 0.25) for c in col))

FONT3 = {
 'A': ["010","101","111","101","101"], 'C': ["011","100","100","100","011"], 'E': ["111","100","110","100","111"],
 'G': ["011","100","101","101","011"], 'H': ["101","101","111","101","101"], 'I': ["111","010","010","010","111"],
 'K': ["101","110","100","110","101"], 'L': ["100","100","100","100","111"], 'O': ["010","101","101","101","010"],
 'P': ["110","101","110","100","100"], 'R': ["110","101","110","101","101"], 'S': ["011","100","010","001","110"],
 'T': ["111","010","010","010","010"], 'V': ["101","101","101","101","010"], 'N': ["101","111","111","101","101"],
 'X': ["101","101","010","101","101"], 'B': ["110","101","110","101","110"], 'U': ["101","101","101","101","111"],
 'M': ["101","111","111","101","101"], '2': ["110","001","010","100","111"], '0': ["010","101","101","101","010"],
 '1': ["010","110","010","010","111"], '3': ["110","001","010","001","110"], '5': ["111","100","110","001","110"], '4': ["101","101","111","001","001"], 'D': ["110","101","101","101","110"], ' ': ["0","0","0","0","0"],
}

def small(s, x, y, col, center=True, g=0.7, shadow=True):
    w = sum(len(FONT3[c][0]) + 1 for c in s) - 1
    if center: x = int(round(x - w / 2))
    m = np.zeros((H, W), np.float32)
    cx = x
    for ch in s:
        for r, row in enumerate(FONT3[ch]):
            for c, v in enumerate(row):
                if v == '1': m[y + r + gfx.OY, cx + c] = 1
        cx += len(FONT3[ch][0]) + 1
    m = m[..., None]
    if shadow: comp(np.roll(np.roll(m, 1, 0), 1, 1) * 0.8, (0, 0, 0))
    comp(m, col)
    if g: add_glow(m, col, 1.5, g)
_small_px = small
def small(s, x, y, col, center=True, g=0.7, shadow=True):
    if col == (30, 10, 0):   # the cup lamps' lettering: only when the ball lands there, flashing red
        if os.environ.get('CUPHIT') == s[0]: thud(s, x, y - 20, (255, 40, 30), 26, 1.4)
        return
    thud(s, x, y - 4, col, 20, g)

def chrome_fill(p0, p1, w):
    oy = gfx.OY
    ax, ay = p1[0] - p0[0], p1[1] - p0[1]; L = math.hypot(ax, ay)
    nx, ny = -ay / L, ax / L
    if ny > 0: nx, ny = -nx, -ny          # normal points up (towards the light)
    t = ((xx + 0.5 - p0[0]) * nx + (yy + 0.5 - p0[1] - oy) * ny) / (w / 2)
    v = 150 + 105 * np.exp(-((t - 0.45) / 0.28) ** 2) - 80 * np.exp(-((t + 0.15) / 0.3) ** 2) + 45 * np.exp(-((t + 0.8) / 0.18) ** 2)
    v = np.clip(v, 40, 255)[..., None]
    return v * np.array([0.93, 0.96, 1.0], np.float32)

def bolt_decal(p0, p1, w, seed=0):
    ax, ay = p1[0] - p0[0], p1[1] - p0[1]; L = math.hypot(ax, ay)
    ux, uy = ax / L, ay / L; nx, ny = -uy, ux
    q = lambda f, o: (p0[0] + ax * f + nx * o, p0[1] + ay * f + ny * o)
    comp(line([q(0.0, 0), q(1.0, 0)], w), (38, 36, 44))
    zz = [q(0.04, 0.5), q(0.4, -0.9), q(0.46, 0.7), q(0.96, -0.6)]
    z = line(zz, 0.9)
    add_glow(z, (255, 200, 40), 1.6, 0.9); comp(z, (255, 225, 70))

def flipper(px, py, tx, ty, w=6.2):
    def shape(ww, rt):
        return mask(lambda d, s: (d.line(s(px, py, tx, ty), fill=255, width=int(ww * SS)),
                                  d.ellipse(s(px - ww * 0.72, py - ww * 0.72, px + ww * 0.72, py + ww * 0.72), fill=255),
                                  d.ellipse(s(tx - rt, ty - rt, tx + rt, ty + rt), fill=255)))
    outer = shape(w + 1.8, 2.9); inner = shape(w - 0.3, 1.9)
    shadow(outer, (2, 3), 1.6, 0.7)
    comp(outer, sphere_shade((px + tx) / 2, (py + ty) / 2 - 2, 30, (150, 20, 32), (255, 150, 150)))  # red rubber
    comp(inner, chrome_fill((px, py), (tx, ty), w))
    L = math.hypot(tx - px, ty - py)
    f0 = 5.5 / L
    bolt_decal((px + (tx - px) * f0, py + (ty - py) * f0), (px + (tx - px) * 0.86, py + (ty - py) * 0.86), 2.4)
    cap = ell(px, py, 3.7)
    comp(cap, sphere_shade(px, py - 0.5, 4.5, (150, 155, 170), (255, 255, 255)))
    comp(mask(lambda d, s: d.ellipse(s(px - 3.7, py - 3.7, px + 3.7, py + 3.7), outline=255, width=int(0.6 * SS))), (70, 70, 85))
    comp(ell(px, py, 1.3), (60, 60, 72)); comp(ell(px - 0.4, py - 0.4, 0.5), (240, 240, 250))
    add_glow(outer, (255, 40, 30), 2.5, 0.35)

def post(x, y):
    p = ell(x, y, 2.6); shadow(p, (1, 2), 1, 0.6)
    comp(p, (25, 22, 28)); comp(ell(x - 0.6, y - 0.8, 1.2), (215, 215, 225))
# ---------------------------------------------------------------- pop bumpers (blue jets)
def pop(cx, cy, r=8):
    skirt = ell(cx, cy, r)
    shadow(skirt, (2, 3), 2, 0.7)
    comp(skirt, sphere_shade(cx, cy, r, (30, 110, 200), (200, 240, 255)))
    capm = ell(cx, cy - 1, r - 3)
    comp(capm, sphere_shade(cx, cy - 1, r - 3, (110, 210, 255), (255, 255, 255)))
    ring = mask(lambda d, s: d.ellipse(s(cx - r + 1, cy - r + 1, cx + r - 1, cy + r - 1), outline=255, width=SS))
    comp(ring * 0.8, (150, 235, 255))
    add_glow(skirt, (40, 170, 255), 5, 0.9)

def eyeball(cx, cy, r, iris_col, iris_r, pupil, seed, lid=(120, 20, 30), sclera=(240, 225, 205), glow=(255, 40, 40)):
    rr = random.Random(seed)
    outer = ell(cx, cy, r)
    shadow(outer, (2, 3), 2, 0.7)
    add_glow(outer, glow, 5, 0.7)
    comp(outer, sphere_shade(cx, cy, r, lid, (255, 170, 160)) * (0.75 + 0.5 * flesh[..., None]))
    # fleshy lid creases
    for k in range(6):
        a0 = rr.uniform(0, 360)
        comp(mask(lambda d, s: d.arc(s(cx - r + 1, cy - r + 1, cx + r - 1, cy + r - 1), a0, a0 + 25, fill=255, width=SS)) * 0.6, (60, 5, 12))
    sr = r - 2.6
    sc = ell(cx, cy, sr)
    comp(sc, sphere_shade(cx, cy, sr * 1.2, sclera, (255, 255, 255)))
    # veins
    for k in range(9):
        ang = rr.uniform(0, math.tau)
        pts = [(cx + sr * math.cos(ang), cy + sr * math.sin(ang))]
        for j in range(3):
            ang += rr.uniform(-0.5, 0.5)
            d_ = sr * (0.8 - j * 0.15)
            pts.append((cx + d_ * math.cos(ang), cy + d_ * math.sin(ang)))
        comp(line(pts, 0.6) * sc * 0.8, (200, 20, 30))
    # iris (looks toward the ball)
    ocx, ocy = cx, cy
    vx, vy = BALLPOS[0] - cx, BALLPOS[1] - cy; vl = math.hypot(vx, vy) or 1
    cx, cy = cx + vx / vl * (sr - iris_r) * 0.7, cy + vy / vl * (sr - iris_r) * 0.7
    ir = ell(cx, cy, iris_r)
    ig_ = np.clip(np.hypot(xx - cx, yy - cy) / iris_r, 0, 1)[..., None]
    comp(ir, C(iris_col) * (1.15 - 0.6 * ig_) + C((255, 255, 200)) * (np.clip(0.4 - ig_, 0, 1) * 0.8))
    for k in range(14):
        ang = k / 14 * math.tau + rr.uniform(-0.1, 0.1)
        comp(line([(cx + iris_r * 0.3 * math.cos(ang), cy + iris_r * 0.3 * math.sin(ang)),
                   (cx + iris_r * 0.95 * math.cos(ang), cy + iris_r * 0.95 * math.sin(ang))], 0.5) * 0.4, (40, 10, 0))
    comp(mask(lambda d, s: d.ellipse(s(cx - iris_r, cy - iris_r, cx + iris_r, cy + iris_r), outline=255, width=SS)) * 0.8, (30, 5, 5))
    add_glow(ir, iris_col, 2, 0.5)
    # pupil
    if pupil == 'slit':
        comp(poly([(cx, cy - iris_r * 0.95), (cx + iris_r * 0.22, cy), (cx, cy + iris_r * 0.95), (cx - iris_r * 0.22, cy)]), (5, 0, 0))
    elif pupil == 'goat':
        comp(mask(lambda d, s: d.rounded_rectangle(s(cx - iris_r * 0.75, cy - iris_r * 0.22, cx + iris_r * 0.75, cy + iris_r * 0.22), radius=SS, fill=255)), (5, 0, 0))
    elif pupil == 'triple':
        for ox, oy in ((-0.38, -0.25), (0.38, -0.25), (0, 0.38)):
            comp(ell(cx + iris_r * ox, cy + iris_r * oy, iris_r * 0.24), (5, 0, 0))
    else:
        comp(ell(cx, cy, iris_r * 0.4), (5, 0, 0))
    cx, cy = ocx, ocy
    # wet highlights
    comp(ell(cx - r * 0.32, cy - r * 0.36, r * 0.17, r * 0.12), (255, 255, 255))
    comp(ell(cx + r * 0.3, cy + r * 0.3, r * 0.07) * 0.7, (255, 255, 255))

def bone_seg(p0, p1, w=2.6):
    a = line([p0, p1], w); shadow(a, (1, 2), 1.2, 0.6)
    comp(a, sphere_shade((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2 - 2, 14, (225, 215, 195), (255, 255, 255)))
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]; L = math.hypot(dx, dy) or 1; nx, ny = -dy / L, dx / L
    for (px, py) in (p0, p1):
        for sg in (-1, 1):
            k = ell(px + nx * sg * 1.3, py + ny * sg * 1.3, 1.6)
            comp(k, sphere_shade(px, py - 1, 3, (230, 220, 200), (255, 255, 255)))
# ---------------------------------------------------------------- reference-board layout, Hell skin
# left wall notch (the board pinches in on the left like the reference)
notch = [(84, 150), (92, 160), (104, 168), (108, 178), (104, 190), (92, 198), (84, 206)]
comp(poly(notch + [(78, 206), (78, 150)]) * pmask, (28, 22, 40))
# a red inverted cross in the ledge's hollow (background only, steady glow)
if os.environ.get('NOCROSS', '0') != '1':
    CR = float(os.environ.get('CROSS', '0.6'))
    cx_, cy_ = 92.5, 177
    xm = mask(lambda d, s: (d.rectangle(s(cx_ - 1.3, cy_ - 10.5, cx_ + 1.3, cy_ + 10.5), fill=255),
                            d.rectangle(s(cx_ - 5, cy_ + 3, cx_ + 5, cy_ + 5.6), fill=255)))
    add_glow(xm, (255, 20, 10), 4, 0.5 + 1.6 * CR)
    comp(xm, C((120, 8, 10)) * (1 - CR) + C((255, 60, 40)) * CR)
    if CR > 0.5: add_glow(xm, (255, 160, 120), 1.2, (CR - 0.5) * 1.2)
for i in range(len(notch) - 1):
    bone_seg(notch[i], notch[i + 1])
# little skull on the point of the ledge
sx_, sy_ = 109, 178
comp(ell(sx_, sy_ - 1, 4, 3.6), sphere_shade(sx_ - 1, sy_ - 2, 5, (235, 228, 215), (255, 255, 255)))
comp(poly([(sx_ - 2.6, sy_ + 1.5), (sx_ + 2.6, sy_ + 1.5), (sx_ + 1.8, sy_ + 4), (sx_ - 1.8, sy_ + 4)]), (220, 210, 195))
for sg in (-1, 1):
    comp(ell(sx_ + sg * 1.6, sy_ - 0.6, 1.1, 1.2), (20, 0, 0)); add_glow(ell(sx_ + sg * 1.6, sy_ - 0.6, 0.6), (255, 0, 0), 1.5, 0.8)
comp(line([(sx_ - 1.6, sy_ + 3.2), (sx_ + 1.6, sy_ + 3.2)], 0.4), (90, 70, 60))
# plunger lane wall + chevrons
wall([(PL0 - 1, 320), (PL0 - 1, 70)], 3)
lane = mask(lambda d, s: d.rectangle(s(PL0 + 1, 64, PL1 - 1, 320), fill=255))
comp(lane * 0.85, (12, 10, 22))
for k in range(11):
    y = 84 + k * 13
    a = line([(PL0 + 3, y + 3), ((PL0 + PL1) / 2, y), (PL1 - 3, y + 3)], 1.4)
    comp(a * 0.8, (170, 80, 255)); add_glow(a, (150, 60, 255), 1.5, 0.4)

# top cups (horseshoe saucers) with multiplier lamps
def cup(x, y, txt, col):
    u = mask(lambda d, s: d.arc(s(x - 12, y - 9.5, x + 12, y + 9.5), 0, 180, fill=255, width=int(4 * SS)))
    shadow(u, (1, 2), 1.2, 0.6)
    comp(u, (22, 20, 26)); comp(mask(lambda d, s: d.arc(s(x - 11, y - 8.5, x + 11, y + 8.5), 20, 160, fill=255, width=SS)) * 0.7, (150, 150, 165))
    hole = ell(x, y + 1.5, 5.5, 3.4); comp(hole, (6, 0, 4)); add_glow(hole, col, 2, 0.3)
    lamp(x, y - 16, 8.5, col, LV(True))
    small(txt, x, y - 18, (30, 10, 0), g=0, shadow=False)
cup(147, 78, "3X", (210, 60, 255))
cup(211, 78, "5X", (60, 190, 255))

# big starburst bumpers
def bigpop(cx, cy, r, col):
    pop(cx, cy, r)
    pts = []
    for i in range(32):
        a = i / 32 * math.tau
        rr = (r - 3.5) if i % 2 else (r - 6)
        pts.append((cx + rr * math.cos(a), cy - 1 + rr * math.sin(a)))
    st = poly(pts); comp(st, col); add_glow(st, col, 2, 0.5)
    comp(ell(cx, cy - 1, r - 7.5), sphere_shade(cx, cy - 1, r - 7.5, (240, 245, 255), (255, 255, 255)))
    comp(ell(cx, cy - 1, 2.2), (255, 60, 30)); add_glow(ell(cx, cy - 1, 2.2), (255, 60, 30), 2, 1.0)
eyeball(117, 117, 11, (60, 200, 170), 4.8, 'round', 11, lid=(70, 40, 90), glow=(60, 220, 200))
# all-seeing pyramid eye bumper
PX, PY = int(os.environ.get("PYRX", "243")), 98
tri = [(PX, PY - 17), (PX + 17, PY + 11), (PX - 17, PY + 11)]
tm = poly(tri); shadow(tm, (2, 3), 2, 0.75)
add_glow(tm, (40, 220, 230), 5, 0.7)
comp(tm, (14, 12, 22))
rg = random.Random(5)
for k in range(45):
    gx_, gy_ = PX + rg.uniform(-15, 15), PY + rg.uniform(-14, 10)
    comp(ell(gx_, gy_, 0.35) * tm * rg.uniform(0.3, 1), (255, 255, 255))
for k in range(16):
    ang = k / 16 * math.tau
    ray = line([(PX + 6 * math.cos(ang), PY + 1 + 4 * math.sin(ang)), (PX + 22 * math.cos(ang), PY + 1 + 22 * math.sin(ang))], 0.9)
    comp(ray * tm * 0.85, (210, 215, 225))
edge = mask(lambda d, s: d.polygon([tuple(s(*p)) for p in tri], outline=255, width=int(1.6 * SS)))
comp(edge, (200, 205, 215)); comp(edge * 0.4, (255, 255, 255))
lens = mask(lambda d, s: (d.chord(s(PX - 10, PY - 8, PX + 10, PY + 10), 200, 340, fill=255), d.chord(s(PX - 10, PY - 8 + 0, PX + 10, PY + 10), 20, 160, fill=255)))
lens = poly([(PX - 10, PY + 1)] + [(PX - 10 + 20 * t, PY + 1 - 5.5 * math.sin(math.pi * t)) for t in [i / 12 for i in range(1, 12)]] + [(PX + 10, PY + 1)] + [(PX + 10 - 20 * t, PY + 1 + 5 * math.sin(math.pi * t)) for t in [i / 12 for i in range(1, 12)]])
comp(lens, sphere_shade(PX, PY + 1, 12, (240, 238, 232), (255, 255, 255)))
vx, vy = BALLPOS[0] - PX, BALLPOS[1] - PY; vl = math.hypot(vx, vy) or 1
ix, iy = PX + vx / vl * 2.5, PY + 1 + vy / vl * 1.2
iris = ell(ix, iy, 3.6)
ig2 = np.clip(np.hypot(xx - ix, yy - iy) / 3.6, 0, 1)[..., None]
comp(iris * lens, C((20, 200, 190)) * (1.1 - 0.5 * ig2))
comp(ell(ix, iy, 1.5) * lens, (5, 10, 12))
comp(ell(ix - 1, iy - 1.2, 0.6), (255, 255, 255))
add_glow(iris * lens, (40, 230, 220), 2, 0.5)
# big red snake-eyed demon eyeball bumper, top left
eyeball(113, 47, 16.5, (230, 20, 20), 10, 'slit', 13, lid=(90, 10, 20), sclera=(255, 205, 150), glow=(255, 20, 20))
FX = 179
GDY = int(os.environ.get("GDY", "-18"))
# gate (open): glowing portal in the chest
go = mask(lambda d, s: d.rounded_rectangle(s(FX - 13, 44 + GDY, FX + 13, 66 + GDY), radius=9 * SS, fill=255))
gi = mask(lambda d, s: d.rounded_rectangle(s(FX - 9, 47 + GDY, FX + 9, 66 + GDY), radius=7 * SS, fill=255))
comp(go, sphere_shade(FX, 54 + GDY, 16, (110, 60, 70), (255, 200, 160)))
gy = np.clip((yy - 47 - GDY) / 19, 0, 1)[..., None]
comp(gi, C((255, 250, 215)) * (1 - gy) + C((255, 110, 20)) * gy)
add_glow(gi, (255, 120, 20), 7, 1.5); add_glow(gi, (255, 210, 90), 2, 0.8)
for sgn in (-1, 1):
    comp(poly([(FX + sgn * 9, 48 + GDY), (FX + sgn * 14, 46 + GDY), (FX + sgn * 14, 66 + GDY), (FX + sgn * 9, 66 + GDY)]), (60, 20, 25))
    for k in range(4):
        comp(line([(FX + sgn * 10, 50 + GDY + k * 4), (FX + sgn * 13, 50 + GDY + k * 4)], 1), (255, 90, 30))
if not GATE_OPEN:   # doors shut: iron bars over a dark portal
    comp(gi, sphere_shade(FX, 52 + GDY, 18, (55, 45, 55), (180, 170, 180)))
    for k in range(-2, 3):
        comp(line([(FX + k * 3.6, 48 + GDY), (FX + k * 3.6, 66 + GDY)], 1.2), (25, 20, 28))
    comp(line([(FX - 9, 57 + GDY), (FX + 9, 57 + GDY)], 1.4), (25, 20, 28))
    comp(line([(FX, 47 + GDY), (FX, 66 + GDY)], 0.8), (190, 30, 30))


_before_dome = gfx.img.copy()
DX, DY, DR = 179, 131, 20
EYE = float(os.environ.get('EYE', '1.0'))   # 0..1 pulse level
if not GATE_OPEN: shadow(ell(DX, DY + 2, DR + 1, DR + 1), (3, 5), 3, 0.7)
comp(ell(DX, DY + 17, 22, 6), (110, 40, 35))
comp(ell(DX, DY + 16, 22, 6), (160, 70, 50))
# dark glass with a red rim glow (like the reference's black backdrop + neon edge)
add_glow(ell(DX, DY, DR), (255, 30, 80), 6, 0.3 + 0.3 * EYE)
ig = np.clip(np.hypot(xx - DX, yy - DY) / DR, 0, 1)[..., None] ** 2
comp(ell(DX, DY, DR - 1), C((12, 2, 6)) * (1 - ig) + C((110, 8, 36)) * ig)
BONE = (238, 232, 222)
def bone(cx, cy, r, lx=-0.4, ly=-0.6):
    return sphere_shade(cx, cy, r, BONE, (255, 255, 255), lx, ly)
# small horns
for sg in (-1, 1):
    hp = [(DX + sg * 6.5, DY - 11.7), (DX + sg * 11.05, DY - 19.5), (DX + sg * 10.4, DY - 11.05)]
    comp(poly(hp), bone(DX + sg * 9.1, DY - 14.3, 6))
    comp(line([(DX + sg * 7.15, DY - 12.35), (DX + sg * 10.4, DY - 11.05)], 0.6), (150, 140, 130))
# tall cranium
cran = ell(DX, DY - 5.5, 11, 12.5)
comp(cran, bone(DX - 1.3, DY - 10.4, 17))
# cheekbones + upper jaw
comp(poly([(DX - 11.05, DY - 2.6), (DX + 11.05, DY - 2.6), (DX + 9.75, DY + 3.9), (DX + 6.5, DY + 7.8), (DX - 6.5, DY + 7.8), (DX - 9.75, DY + 3.9)]), bone(DX - 1.3, DY, 16))
# lower jaw, narrower, closed
comp(poly([(DX - 6.5, DY + 7.8), (DX + 6.5, DY + 7.8), (DX + 5.85, DY + 13.0), (DX + 2.6, DY + 16.25), (DX - 2.6, DY + 16.25), (DX - 5.85, DY + 13.0)]), bone(DX, DY + 10.4, 13) * 0.9)
# angry brow + deep sockets
for sg in (-1, 1):
    sock = poly([(DX + sg * 1.69, DY - 3.9), (DX + sg * 7.8, DY - 5.2), (DX + sg * 8.19, DY - 1.3), (DX + sg * 5.85, DY + 0.78), (DX + sg * 2.21, DY - 0.39)])
    comp(sock, (30, 6, 8))
    comp(line([(DX + sg * 1.56, DY - 5.46), (DX + sg * 8.45, DY - 6.76)], 1) * 0.5, (150, 140, 130))
    ex, ey = DX + sg * 5.2, DY - 2.34
    e = ell(ex, ey, 2.4, 1.9)
    k = 0.12 + 0.88 * EYE
    comp(e, (int(120 + 135 * k), int(10 + 50 * k), int(10 + 20 * k)))
    comp(ell(ex, ey, 1.0) * k, (255, 200, 150))
    add_glow(e, (255, 20, 10), 2.5, 0.1 + 1.9 * EYE)
    add_glow(e, (255, 0, 0), 4, 0.1 + 0.6 * EYE)
if JAW and not GATE_OPEN:
    comp(poly([(DX - 6.5, DY + 7.8), (DX + 6.5, DY + 7.8), (DX + 5.85, DY + 13.0), (DX + 2.6, DY + 16.25), (DX - 2.6, DY + 16.25), (DX - 5.85, DY + 13.0)]), (30, 6, 8))
    comp(ell(DX, DY + 11.5, 6.2, 4.6), (4, 0, 2)); add_glow(ell(DX, DY + 11.5, 5, 3.5), (255, 60, 20), 3, 0.9)
    comp(poly([(DX - 6.5, DY + 13.8), (DX + 6.5, DY + 13.8), (DX + 5.85, DY + 18.0), (DX + 2.6, DY + 20.25), (DX - 2.6, DY + 20.25), (DX - 5.85, DY + 18.0)]), bone(DX, DY + 16.4, 13) * 0.9)
# nose cavity
comp(poly([(DX, DY + 0.26), (DX - 2.08, DY + 4.42), (DX, DY + 5.2), (DX + 2.08, DY + 4.42)]), (40, 15, 15))
# teeth + fangs
comp(line([(DX - 5.85, DY + 8.45), (DX + 5.85, DY + 8.45)], 0.7), (90, 70, 60))
for tx in range(-5, 6, 2):
    comp(line([(DX + tx * 1.0, DY + 6.5), (DX + tx * 1.0, DY + 10.4)], 0.5), (120, 100, 90))
for sg in (-1, 1):
    comp(poly([(DX + sg * 4.16, DY + 7.8), (DX + sg * 5.72, DY + 7.8), (DX + sg * 4.68, DY + 12.35)]), (255, 255, 252))
# subtle cracks / temple shading
comp(line([(DX + 2.6, DY - 16.9), (DX + 3.9, DY - 13.0), (DX + 1.95, DY - 10.4)], 0.5), (150, 140, 130))
for sg in (-1, 1):
    comp(ell(DX + sg * 9.36, DY - 3.9, 1.4, 3) * 0.35, (120, 110, 100))
# glass rim + highlight
comp(mask(lambda d, s: d.ellipse(s(DX - DR, DY - DR, DX + DR, DY + DR), outline=255, width=int(1.3 * SS))) * 0.75, (255, 120, 160))
comp(mask(lambda d, s: d.arc(s(DX - DR + 3, DY - DR + 3, DX + DR - 3, DY + DR - 3), 200, 250, fill=255, width=2 * SS)) * 0.8, (255, 255, 255))
if GATE_OPEN:   # dome sunk flush into the floor: dark glass hatch, skull visible below
    hz = ell(DX, DY, DR + 1)
    comp(hz * 0.72, (16, 3, 8))
    for sg in (-1, 1):
        e2 = ell(DX + sg * 5.2, DY - 2.3, 2.2, 1.7)
        add_glow(e2, (255, 20, 10), 2, 0.2 + 1.2 * EYE)
    rim2 = mask(lambda d, s: d.ellipse(s(DX - DR - 1, DY - DR - 1, DX + DR + 1, DY + DR + 1), outline=255, width=int(2.2 * SS)))
    comp(rim2, (120, 120, 135)); comp(rim2 * 0.4, (230, 230, 240))
    for k in range(8):
        a_ = k / 8 * math.tau
        comp(ell(DX + (DR - 0.2) * math.cos(a_), DY + (DR - 0.2) * math.sin(a_), 0.8), (60, 60, 70))
    lane_ = poly([(DX - 5, DY - DR - 8), (DX + 5, DY - DR - 8), (DX + 2, DY - DR - 2), (DX - 2, DY - DR - 2)])
    for k in range(3):
        arrow(DX, DY - DR - 22 - k * 9, (255, 200, 60), True, 3.5) if False else None
DSC = float(os.environ.get('DOMESCALE', '1.2'))
if DSC != 1:
    _after = gfx.img
    R_ = 30
    x0_, y0_ = DX - R_, DY - R_
    crop = Image.fromarray(np.clip(_after[y0_:y0_ + 2 * R_, x0_:x0_ + 2 * R_], 0, 255).astype(np.uint8))
    n_ = int(2 * R_ * DSC)
    big = np.asarray(crop.resize((n_, n_), Image.LANCZOS), np.float32)
    o_ = (n_ - 2 * R_) // 2
    big = big[o_:o_ + 2 * R_, o_:o_ + 2 * R_]
    yy_, xx_ = np.mgrid[0:2 * R_, 0:2 * R_]
    rr_ = np.hypot(xx_ + 0.5 - R_, yy_ + 0.5 - R_)
    m_ = np.clip((DR * DSC + 3.5 - rr_) / 2, 0, 1)[..., None]
    gfx.img = _before_dome.copy()
    gfx.img[y0_:y0_ + 2 * R_, x0_:x0_ + 2 * R_] = gfx.img[y0_:y0_ + 2 * R_, x0_:x0_ + 2 * R_] * (1 - m_) + big * m_
# lock progress: 3 hits drop the jaw open (2 of 3 lit)
for k_, lx_ in enumerate((171, 179, 187)):
    lamp(lx_, 161, 1.8, (255, 140, 40), LV(k_ < 2))

# SPECIAL target (demon eye) under the gate
SPX, SPY, SPR = 179, 82, float(os.environ.get('SPECIALR', '13'))
pent = [(SPX + (SPR - 1) * math.cos(-math.pi / 2 + i * 4 * math.pi / 5), SPY + (SPR - 1) * math.sin(-math.pi / 2 + i * 4 * math.pi / 5)) for i in range(6)]
ring_ = mask(lambda d, s: d.ellipse(s(SPX - SPR - 0.5, SPY - SPR - 0.5, SPX + SPR + 0.5, SPY + SPR + 0.5), outline=255, width=int(1.6 * SS)))
comp(ell(SPX, SPY, SPR + 1), (30, 4, 8)); comp(ring_, (255, 60, 40)); add_glow(ring_, (255, 40, 20), 3.5, 1.1)
pl = line(pent, 1.4); comp(pl, (255, 90, 50)); add_glow(pl, (255, 40, 20), 3.5, 1.3)
sp = None
# rollover lanes with arrows between the bumpers
for x in (154, 204):
    lamp(x, 118, 3, (255, 200, 60), LV(True))
    sl = mask(lambda d, s: d.rounded_rectangle(s(x - 2, 124, x + 2, 144), radius=2 * SS, fill=255))
    comp(sl, (20, 10, 10)); comp(mask(lambda d, s: d.rectangle(s(x - 0.8, 126, x + 0.8, 142), fill=255)), (255, 170, 40))
    arrow(x, 150, (60, 220, 255), True, 4, math.pi)
# left diagonal rubber post + left kick hole
def kickhole(x, y, label):
    h = ell(x, y, 5); comp(ell(x, y, 6.5), (120, 125, 140)); comp(h, (4, 0, 6)); add_glow(h, (150, 60, 255), 2, 0.4)
kickhole(116, 144, "SOUL")
# right kicker: a smaller bone with a glowing red rubber edge
KANG = math.radians(float(os.environ.get('KICKANG', '0')))
_kc = (float(os.environ.get('KICKX', '246')), 166.0)
def _kr(p):
    dx, dy = p[0] - _kc[0], p[1] - _kc[1]
    return (_kc[0] + dx * math.cos(KANG) - dy * math.sin(KANG), _kc[1] + dx * math.sin(KANG) + dy * math.cos(KANG))
kb0, kb1 = _kr((_kc[0] + 14, _kc[1] - 10.5)), _kr((_kc[0] - 14, _kc[1] + 10.5))
_ro = _kr((_kc[0] - 3, _kc[1] + 1)); _ox, _oy = _ro[0] - _kc[0], _ro[1] - _kc[1]
if os.environ.get('NOKICK', '0') != '1':   # the game draws the turning kicker itself
    rub = line([(kb0[0] + _ox, kb0[1] + _oy), (kb1[0] + _ox, kb1[1] + _oy)], 1.4)
    comp(rub, (255, 50, 40)); add_glow(rub, (255, 30, 20), 3, 1.0)
    bone_seg(kb0, kb1, 5.6)
kickhole(256, 220, "EXTRA")
post(246, 208)
# "adds bonus" lanes
MIDUP = int(os.environ.get('MIDUP', '8'))   # the middle lane sits higher, clear of the star under it
for x in (146, 179, 212):
    up = MIDUP if x == 179 else 0
    cut = int(os.environ.get('MIDCUT', '5')) if x == 179 else 0   # the middle lane is a little shorter
    arrow(x, 184 - up, (255, 255, 255), True, 3, math.pi)
    sl = mask(lambda d, s: d.rounded_rectangle(s(x - 2, 189 - up, x + 2, 205 - up - cut), radius=2 * SS, fill=255))
    comp(sl, (20, 10, 10)); comp(mask(lambda d, s: d.rectangle(s(x - 0.8, 191 - up, x + 0.8, 203 - up - cut), fill=255)), (255, 200, 60))
    add_glow(sl, (255, 170, 40), 2, 0.4)
# pentagram star rollovers
def star(x, y, on=True):
    r0 = ell(x, y, 7); shadow(r0, (1, 2), 1.2, 0.5)
    comp(r0, sphere_shade(x, y, 8, (220, 50, 30), (255, 220, 180)))
    comp(ell(x, y, 5.5), sphere_shade(x, y, 7, (255, 245, 230), (255, 255, 255)))
    pts = []
    for i in range(10):
        a = -math.pi / 2 + i * math.pi / 5
        rr = 4.2 if i % 2 == 0 else 1.8
        pts.append((x + rr * math.cos(a), y + rr * math.sin(a)))
    st = poly(pts); comp(st, (255, 170, 20) if on else (150, 110, 60))
    if on: add_glow(st, (255, 150, 20), 3, 0.9)
star(179, int(os.environ.get('STARY', '208')), LV(False))
# two short line bumpers (red rubber between chrome posts) where the side stars were
def line_bumper(p0, p1, lit=False):
    a = line([p0, p1], 3.4); shadow(a, (1, 2), 1.4, 0.7)
    comp(a, (150, 15, 20)); add_glow(line([p0, p1], 2.0), (255, 40, 30), 3, 0.9)
    if lit: add_glow(line([p0, p1], 2.4), (255, 90, 40), 6, 4.0); add_glow(line([p0, p1], 1.2), (255, 220, 160), 2, 2.0)
    comp(line([p0, p1], 2.0), (255, 120, 90) if lit else (235, 45, 40)); comp(line([p0, p1], 0.6), (255, 240, 220) if lit else (255, 170, 150))
    for (x, y) in (p0, p1):
        comp(ell(x, y, 2.4), sphere_shade(x, y, 3, (120, 120, 135), (255, 255, 255)))
LB = [((131, 232), (124, 244)), ((227, 232), (234, 244))]
if os.environ.get('LINEB', '0') == '1':
    for p0_, p1_ in LB: line_bumper(p0_, p1_, os.environ.get('LBLIT', '0') == '1')
elif os.environ.get('SIDESTARS', '0') == '1':
    star(142, 224, LV(True)); star(216, 224, LV(False))
LOW = int(os.environ.get('LOW', '26'))
gfx.OY = LOW

# black inlane rails (gloss black, studs + bolt decal)
for sgn in (1, -1):
    m = lambda x: x if sgn == 1 else 2 * CX - x
    p0, p1 = (m(96), 246), (m(134), 268)
    outer = line([p0, p1], 7.4); shadow(outer, (1, 2), 1.4, 0.65)
    comp(outer, (10, 9, 13))
    comp(line([p0, p1], 5.4), chrome_fill(p0, p1, 5.4) * 0.2 + 6)
    bolt_decal((m(102), 249.5), (m(128), 264.5), 2.2)
    for f in (0.06, 0.94):
        rx, ry = p0[0] + (p1[0] - p0[0]) * f, p0[1] + (p1[1] - p0[1]) * f
        comp(ell(rx, ry, 1.3), sphere_shade(rx, ry, 1.8, (140, 140, 155), (255, 255, 255)))
# outlane guides: narrow lanes between the wall and the rails
for sgn in (1, -1):
    m = lambda x: x if sgn == 1 else 2 * CX - x
    wall([(m(97), 214), (m(97), 247)], 2.6)
    post(m(97), 214)
lamp(90.5, 226, 2, (60, 255, 120), LV(True))
kb_ = mask(lambda d, s: d.rounded_rectangle(s(86.5, 296 - (LOW - 14), 94.5, 300 - (LOW - 14)), radius=SS, fill=255))
comp(kb_, sphere_shade(90.5, 296, 6, (160, 165, 185), (255, 255, 255)))
lamp(2 * CX - 90.5, 226, 2, (60, 255, 120), LV(False))
gfx.OY = 0
# ---------------------------------------------------------------- retro horned devil head (pixel sprite)
HX, HTOP = CX, 236
SW, SH = 66, 54
spr = Image.new('RGBA', (SW, SH), (0, 0, 0, 0))
sd = ImageDraw.Draw(spr)
K = (14, 6, 10, 255); HN1 = (40, 34, 40, 255); HN2 = (78, 70, 78, 255); HR = (150, 30, 45, 255)
R0 = (90, 8, 22, 255); R1 = (150, 20, 35, 255); R2 = (205, 40, 50, 255); R3 = (250, 95, 95, 255)
W1 = (240, 220, 205, 255); W0 = (170, 140, 130, 255)
c = SW // 2
def mir(pts): return [(SW - 1 - x, y) for x, y in pts]
def both(pts, col):
    sd.polygon(pts, fill=col); sd.polygon(mir(pts), fill=col)
# outer ram horns with spikes
for side in (0, 1):
    bb = (2, 11, 24, 33) if side == 0 else (SW - 25, 11, SW - 3, 33)
    a0, a1 = (70, 300) if side == 0 else (240, 470)
    sd.arc(bb, a0, a1, fill=HN1, width=5)
    sd.arc((bb[0] + 1, bb[1] + 1, bb[2] - 1, bb[3] - 1), a0 + 20, a1 - 10, fill=HN2, width=1)
    cx_, cy_ = (bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2
    for ang in range(a0 + 25, a1 - 5, 22):
        r_ = math.radians(ang)
        x0, y0 = cx_ + 9.5 * math.cos(r_), cy_ + 9.5 * math.sin(r_)
        x1, y1 = cx_ + 12.5 * math.cos(r_), cy_ + 12.5 * math.sin(r_)
        sd.line((x0, y0, x1, y1), fill=HR, width=1)
    for ang in (a0 + 60, a0 + 120, a0 + 180):
        r_ = math.radians(ang)
        sd.polygon([(cx_ + 12 * math.cos(r_ - 0.12), cy_ + 12 * math.sin(r_ - 0.12)),
                    (cx_ + 17 * math.cos(r_), cy_ + 17 * math.sin(r_)),
                    (cx_ + 12 * math.cos(r_ + 0.12), cy_ + 12 * math.sin(r_ + 0.12))], fill=HN1)
# bat ears
ear = [(22, 24), (2, 21), (6, 26), (4, 31), (9, 31), (8, 37), (13, 35), (14, 41), (19, 37), (22, 34)]
both(ear, R0)
both([(21, 26), (7, 24), (10, 29), (13, 33), (20, 32)], R1)
# inner crescent horns
ih = [(25, 15), (21, 9), (22, 3), (28, 0), (25, 4), (25, 9), (30, 13)]
both(ih, HN1)
both([(23, 11), (22, 7), (23, 3), (24, 7)], HN2)
# head
hd = [(25, 13), (c, 11), (SW - 26, 13), (SW - 21, 20), (SW - 20, 31), (SW - 24, 40), (SW - 28, 48), (c, 53), (27, 48), (23, 40), (19, 31), (20, 20)]
sd.polygon(hd, fill=R1)
sd.polygon([(25, 13), (c, 11), (SW - 26, 13), (SW - 23, 18), (c, 17), (22, 19)], fill=R2)   # lit crown
sd.polygon([(20, 22), (24, 21), (24, 36), (21, 33)], fill=R2)                              # lit cheek
sd.polygon([(SW - 21, 22), (SW - 24, 22), (SW - 25, 38), (SW - 22, 34)], fill=R0)           # shaded cheek
for x, y in ((29, 15), (c + 3, 14), (c - 1, 18)):
    sd.point((x, y), fill=R3)
sd.line((c, 13, c - 1, 19), fill=R0)
# brows
both([(23, 22), (c - 1, 25), (c - 1, 27), (24, 25)], R2)
both([(24, 22), (c - 2, 24)], R3) if False else None
sd.line((24, 22, c - 2, 24), fill=R3); sd.line((SW - 25, 22, c + 1, 24), fill=R3)
# eyes
for ex in ((c - 6, c + 5) if not LAUGH else ()):
    sd.rectangle((ex - 2, 27, ex + 2, 29), fill=K)
    sd.rectangle((ex - 1, 27, ex + 1, 29), fill=(255, 220, 60, 255))
    sd.point((ex, 28), fill=K)
if LAUGH:
    for ex in (c - 6, c + 5):
        sd.line((ex - 2, 29, ex, 27, ex + 2, 29), fill=(255, 220, 60, 255), width=1)
# nose
sd.polygon([(c - 1, 27), (c + 1, 27), (c + 2, 33), (c, 35), (c - 3, 33)], fill=R2)
sd.point((c - 2, 34), fill=K); sd.point((c + 1, 34), fill=K)
# open mouth
sd.polygon([(c - 7, 37), (c + 7, 37), (c + 6, 46), (c, 49), (c - 6, 46)] if not LAUGH else [(c - 9, 36), (c + 9, 36), (c + 8, 48), (c, 53), (c - 8, 48)], fill=K)
sd.polygon([(c - 4, 44), (c + 4, 44), (c + 3, 47), (c - 3, 47)] if not LAUGH else [(c - 5, 46), (c + 5, 46), (c + 3, 52), (c - 3, 52)], fill=R2)   # tongue
for tx in range(c - 6, c + 7, 2):
    sd.polygon([(tx, 37), (tx + 1, 37), (tx, 39)], fill=W1)
for fx in (c - 6, c + 5):
    sd.polygon([(fx, 37), (fx + 2, 37), (fx + 1, 42)], fill=W1)
for tx in range(c - 4, c + 5, 2):
    sd.point((tx, 47), fill=W0)
# 1px dark outline (retro sprite look)
alpha = np.asarray(spr)[..., 3] > 0
grow = np.zeros_like(alpha)
for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
    grow |= np.roll(np.roll(alpha, dy, 0), dx, 1)
arr = np.asarray(spr).copy()
ol = grow & ~alpha
arr[ol] = K
HSC = float(os.environ.get('HEADSCALE', '1.3'))
if HSC != 1:
    arr = np.asarray(Image.fromarray(arr).resize((int(SW * HSC), int(SH * HSC)), Image.NEAREST))
SW0, SH0 = SW, SH
SH, SW = arr.shape[0], arr.shape[1]
HTOP = 232
sprA = arr.astype(np.float32)
x0 = int(HX - SW // 2); y0 = HTOP
a = np.zeros((H, W, 1), np.float32); col = np.zeros((H, W, 3), np.float32)
a[y0:y0 + SH, x0:x0 + SW, 0] = sprA[..., 3] / 255
col[y0:y0 + SH, x0:x0 + SW] = sprA[..., :3]
shadow(a, (3, 4), 2.2, 0.7)
add_glow(a, (255, 40, 40), 4, 0.35)
comp(a, col)
# glowing eyes
for ex in (c - 6, c + 5):
    e = ell(x0 + (ex + 0.5) * HSC, y0 + 28.5 * HSC, 1.6 * HSC, HSC) * (0.5 if LAUGH else 1)
    add_glow(e, (255, 200, 40), 2.5, 1.3)
gfx.OY = LOW
FLIP = os.environ.get('FLIP', '')
if not NOFLIP:
    flipper(138, 272, 168.5, 258) if FLIP == 'L' else flipper(138, 272, 169, 285)
    flipper(2 * CX - 138, 272, 2 * CX - 168.5, 258) if FLIP == 'R' else flipper(2 * CX - 138, 272, 2 * CX - 169, 285)
gfx.OY = 0
# ---------------------------------------------------------------- plunger
if not NOFLIP:
    cap = mask(lambda d, s: d.rounded_rectangle(s(PL0 + 2, 272, PL1 - 2, 286), radius=3 * SS, fill=255))
    comp(cap, sphere_shade((PL0 + PL1) / 2, 279, 9, (70, 160, 255), (255, 255, 255)))
    add_glow(cap, (40, 150, 255), 4, 1.0)
    for k in range(9):
        comp(line([(PL0 + 3, 288 + k * 3), (PL1 - 3, 289.5 + k * 3)], 1.2), (200, 210, 225))
for k in range(3):
    arrow((PL0 + PL1) / 2, 240 - k * 14, (90, 220, 255), k < 2, 4)

# ---------------------------------------------------------------- lightning
def bolt(p0, p1, seed, w=1.0, col=(200, 120, 255)):
    r = random.Random(seed)
    pts = [p0]
    for i in range(1, 8):
        tt = i / 8
        pts.append((p0[0] + (p1[0] - p0[0]) * tt + r.uniform(-4, 4), p0[1] + (p1[1] - p0[1]) * tt + r.uniform(-3, 3)))
    pts.append(p1)
    a = line(pts, w)
    add_glow(a, col, 3, 1.2); add_glow(a, (255, 255, 255), 0.8, 0.5)
    comp(a, (245, 225, 255))


bolt((128, 119), (159, 128), 1, 0.8, (120, 200, 255))
bolt((214, 108), (196, 122), 4, 0.8, (120, 200, 255))
gfx.OY = 14
gfx.OY = 0

if not LAUGH and not NOBALL:
    # ---------------------------------------------------------------- ball (dark glass orb) heading for the gate ramp
    BX, BY = map(float, os.environ.get('BALL', '197,176').split(','))
    # fading neon trail (shown only while the gate is open)
    trail = [] if not GATE_OPEN else [(BX - 2.2 * t + 0.03 * t * t, BY + 4.2 * t) for t in range(0, 12)]
    for i in range(len(trail) - 1, 0, -1):
        f = 1 - i / len(trail)
        seg = line([trail[i], trail[i - 1]], 1 + 5.5 * f)
        col = (255, int(60 + 120 * f), int(200 - 150 * f))
        comp(seg * (0.35 + 0.65 * f), col)
        comp(line([trail[i], trail[i - 1]], 0.4 + 1.6 * f) * f, (255, 235, 250))
        add_glow(seg, col, 3.5, 1.1 * f)
    BR = 4.6
    ball = ell(BX, BY, BR)
    shadow(ball, (2, 3), 1.5, 0.75)
def silver(cx, cy, r):
    dx = (xx + 0.5 - cx) / r; dy = (yy + 0.5 - cy) / r
    dz = np.sqrt(np.clip(1 - dx * dx - dy * dy, 0, 1))
    # environment: bright sky above, dark band at the horizon, red playfield reflected below
    up = np.clip(-dy, 0, 1)[..., None]; dn = np.clip(dy, 0, 1)[..., None]
    env = C((250, 252, 255)) * up + C((190, 130, 125)) * dn + C((150, 155, 172)) * (1 - up - dn).clip(0, 1)
    env = env * (0.75 + 0.25 * dz[..., None]) + C((255, 140, 60)) * (np.clip(dx, 0, 1) ** 3)[..., None] * 0.5
    spec = np.clip(dx * -0.5 + dy * -0.6 + dz * 0.7, 0, 1) ** 20
    return env + C((255, 255, 255)) * spec[..., None]
if not LAUGH and not NOBALL: comp(ball, silver(BX, BY, BR))
if not LAUGH and not NOBALL: comp(mask(lambda d, s: d.ellipse(s(BX - BR, BY - BR, BX + BR, BY + BR), outline=255, width=SS)) * 0.35, (40, 40, 50))

# score popups: numbers float up off whatever the ball hits
gfx.FONT['+'] = ["00000", "00100", "00100", "11111", "00100", "00100", "00000"]
def popup(txt, x, y, ph, col):
    if ph < 0 or ph >= 1: return
    a = (1 - ph ** 2)
    yy_ = int(round(y - 12 * ph))
    comp(np.roll(np.roll(txtmask(txt, x, yy_ - 4, 20), 1, 0), 1, 1) * a, (0, 0, 0))
    m_ = txtmask(txt, x, yy_ - 4, 20) * a
    comp(m_, col); add_glow(m_, col, 2, 1.0 * a)
for spec in os.environ.get('POPS', '').split(';'):
    if spec:
        t_, x_, y_, ph_ = spec.split(',')
        popup(t_, float(x_), float(y_), float(ph_), (255, 235, 120))
# closed gate: barred door sparks when the ball hits it
SPARK = float(os.environ.get('SPARK', '-1'))
if not GATE_OPEN and 0 <= SPARK < 1:
    r_ = random.Random(7)
    sx_, sy_ = FX + 4, 66 + GDY
    for k in range(22):
        ang = math.radians(r_.uniform(-20, 200))
        sp = r_.uniform(10, 26)
        d0 = sp * SPARK; d1 = sp * min(1.0, SPARK + 0.25)
        p0 = (sx_ + d0 * math.cos(ang), sy_ + d0 * math.sin(ang) + 10 * SPARK * SPARK)
        p1 = (sx_ + d1 * math.cos(ang), sy_ + d1 * math.sin(ang) + 10 * min(1, SPARK + 0.25) ** 2)
        a_ = line([p0, p1], 1.1) * (1 - SPARK) ** 0.7
        add_glow(a_, (255, 140, 30), 2, 1.8); comp(a_, (255, 248, 200))
    fl = ell(sx_, sy_, 6) * max(0, 1 - SPARK * 2.5)
    add_glow(fl, (255, 160, 60), 5, 1.6); comp(ell(sx_, sy_, 2.2) * max(0, 1 - SPARK * 3), (255, 255, 230))

# table rim
o = mask(lambda d, s: d.rounded_rectangle(s(TL, 0, TR, H + 40), radius=TOPR * SS, outline=255, width=int(1.2 * SS)))
comp(o, (200, 220, 255)); add_glow(o, (90, 80, 255), 3, 0.5)

# ---------------------------------------------------------------- HUD
def hud(s, x, y, col, sx=1, sy=1, g=1.0, center=True):
    if center: x = int(x - text_w(s, sx) / 2)
    comp(text_mask(s, x + 1, y + 1, sx, sy), (0, 0, 0))
    m = text_mask(s, x, y, sx, sy)
    vg = np.clip((yy - y) / (7 * sy), 0, 1)[..., None]
    comp(m, np.clip(C(col) * (1.15 - 0.4 * vg), 0, 255))
    if g: add_glow(m, col, 2.2, g)

def box(x0, y0, x1, y1, edge):
    a = mask(lambda d, s: d.rounded_rectangle(s(x0, y0, x1, y1), radius=4 * SS, fill=255))
    comp(a * 0.8, (6, 4, 14))
    o = mask(lambda d, s: d.rounded_rectangle(s(x0, y0, x1, y1), radius=4 * SS, outline=255, width=SS))
    comp(o, edge); add_glow(o, edge, 2, 0.5)


LX = 41
S1, S2 = 20, 22   # caps about 14 and 18 px tall: no smaller than PRESS PLAY
box(8, 18, 76, 64, (60, 200, 255))
thud("SCORE", LX + 1, 23, (90, 220, 255), S1)
if not NOVALS: thud("104,350", LX + 1, 41, (255, 170, 50), S2, 1.2, maxw=60)
box(6, 70, 76, 104, (255, 80, 40))
thud("LOCKS", LX, 74, (255, 120, 60), S1)
for k in range(3):
    sx_ = LX - 14 + k * 14
    lit = LV(k < 2)
    lamp(sx_, 95, 3.5, (255, 140, 40), lit)
    comp(ell(sx_ - 1.3, 94.5, 0.8), (60, 0, 0) if lit else (20, 10, 10)); comp(ell(sx_ + 1.3, 94.5, 0.8), (60, 0, 0) if lit else (20, 10, 10))
box(6, 206, 76, 240, (255, 200, 60))
thud("TILT", LX, 210, (255, 210, 80), S1, 0.5)
for k in range(3):
    lamp(LX - 10 + k * 10, 231, 2.8, (255, 60, 40), LV(k < 1))
box(6, 246, 78, 296, (255, 80, 40))
thud("LEVEL 1", LX + 1, 251, (255, 120, 60), S1)
thud("INFERNO", LX + 1, 273, (255, 60, 40), S2, 1.0, maxw=64)
if os.environ.get('CALLOUT'):
    l1, l2 = os.environ['CALLOUT'].split('/')
    thud(l1, LX, 124, (255, 60, 40), 30, 1.0, maxw=60)
    thud(l2, LX, 160, (255, 215, 90), S2, 1.3)

RXc = 334
box(TR + 5, 18, W - 10, 64, (60, 200, 255))
thud("HIGH", RXc - 2, 23, (90, 220, 255), S1)
if not NOVALS: thud("150,000", RXc - 2, 43, (220, 220, 255), S1, 0.6, maxw=62)
cy_ = 136
if GATE_OPEN:
    box(TR + 5, 70, W - 6, 160, (255, 120, 30))
    if GATE_ON: thud("GATE", RXc, 75, (255, 190, 60), S2, 1.0); thud("OPEN", RXc, 96, (255, 190, 60), S2, 1.0)
    comp(mask(lambda d, s: d.ellipse(s(RXc - 21, cy_ - 21, RXc + 21, cy_ + 21), outline=255, width=3 * SS)), (60, 25, 20))
    ring = mask(lambda d, s: d.arc(s(RXc - 21, cy_ - 21, RXc + 21, cy_ + 21), -90, -90 + 360 * 24 / 30, fill=255, width=3 * SS))
    if not NOVALS: comp(ring, (255, 140, 30)); add_glow(ring, (255, 100, 20), 3, 1.2)
    if not NOVALS: thud("24", RXc, cy_ - 9, (255, 240, 200), S2, 1.3)
else:
    box(TR + 5, 70, W - 6, 160, (200, 20, 20))
    thud("GATE", RXc, 75, (235, 20, 20), S2, 0.6)
    thud("CLOSED", RXc, 96, (235, 20, 20), S2, 0.6)
    pc, pr = (RXc, 136), 17
    cm = mask(lambda d, s: d.ellipse(s(pc[0] - pr, pc[1] - pr, pc[0] + pr, pc[1] + pr), outline=255, width=int(1.8 * SS)))
    pts = [(pc[0] + (pr - 1) * math.cos(math.pi / 2 + i * 4 * math.pi / 5), pc[1] + (pr - 1) * math.sin(math.pi / 2 + i * 4 * math.pi / 5)) for i in range(6)]
    st = line(pts, 1.8)
    comp(cm, (245, 245, 245)); comp(st, (245, 245, 245))
    add_glow(np.maximum(cm, st), (255, 255, 255), 1.5, 0.3)
box(TR + 5, 166, W - 6, 214, (180, 90, 255))
thud("BONUS", RXc, 170, (210, 150, 255), S1, 0.6)
if not NOVALS: thud("2X", RXc, 191, (210, 150, 255), S1, 0.6)
box(TR + 5, 246, W - 10, 296, (60, 200, 255))
if not NOVALS: thud("BALL 2", RXc - 2, 251, (90, 220, 255), S1)
for k in range(3):
    bx = RXc - 16 + k * 14
    a = ell(bx, 282, 4.5)
    if (not NOVALS or LAMPS == 'on') and k < (3 if NOVALS else 1 if LAUGH else 2):
        comp(a, silver(bx, 282, 4.5))
    else:
        comp(a, (30, 25, 40)); comp(mask(lambda d, s: d.ellipse(s(bx - 4.5, 277.5, bx + 4.5, 286.5), outline=255, width=SS)), (70, 60, 90))
if LAUGH:
    for (tx, ty, sz) in ((146, 228, 20), (212, 222, 20), (179, 206, 26)):
        thud("HA", tx, ty, (255, 40, 40), sz, 1.2)

# ---------------------------------------------------------------- finish
out = 330 * np.tanh(gfx.img / 330.0) * 1.08
out = np.clip(out, 0, 255)
corner = Image.new('L', (W * SS, H * SS), 0)
ImageDraw.Draw(corner).rounded_rectangle((0, 0, W * SS - 1, H * SS - 1), radius=22 * SS, fill=255)
out = out * (np.asarray(corner.resize((W, H), Image.BOX), np.float32)[..., None] / 255)
np.save(OUT, out.astype(np.uint8))
