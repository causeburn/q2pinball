# Sprites with alpha (premultiplied 0..255 RGBA float arrays) for what the game moves or changes:
# the flippers at every angle, the ball, the plunger, the timer ring, and glyphs of the game's text
# styles. Drawn with the mockup's own functions (lifted from table.py) on a transparent canvas.
# Usage: sprites.py OUTDIR  ->  OUTDIR/sprites.npz
import ast, math, os, sys
import numpy as np
from PIL import Image, ImageFilter
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gfx
W, H, SS = gfx.W, gfx.H, gfx.SS
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)

class Canvas:
    def __init__(s): s.c = np.zeros((H, W, 3), np.float32); s.a = np.zeros((H, W, 1), np.float32)
cv = Canvas()
def comp(a, col):
    col = np.asarray(col, np.float32)
    cv.c = cv.c * (1 - a) + col * a
    cv.a = cv.a * (1 - a) + a
def add_glow(a, col, r, k=1.0):
    m = Image.fromarray(np.clip(a[..., 0] * 255, 0, 255).astype(np.uint8))
    b = np.asarray(m.filter(ImageFilter.GaussianBlur(r)), np.float32)[..., None] / 255.0
    cv.c = cv.c + b * np.asarray(col, np.float32) * k
def shadow(a, off=(2, 3), blur=1.8, k=0.6):
    m = Image.fromarray(np.clip(a[..., 0] * 255, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(blur))
    b = np.roll(np.roll(np.asarray(m, np.float32) / 255, off[1], 0), off[0], 1)[..., None] * k
    cv.c = cv.c * (1 - b); cv.a = cv.a + (1 - cv.a) * b

ns = dict(np=np, math=math, gfx=gfx, W=W, H=H, SS=SS, xx=xx, yy=yy, C=gfx.C, mask=gfx.mask, ell=gfx.ell,
          poly=gfx.poly, line=gfx.line, sphere_shade=gfx.sphere_shade, text_mask=gfx.text_mask, text_w=gfx.text_w,
          comp=comp, add_glow=add_glow, shadow=shadow, pmask=np.ones((H, W, 1), np.float32), Image=Image)
src = open(os.path.join(HERE, 'table.py')).read()
for node in ast.parse(src).body:
    if isinstance(node, ast.FunctionDef) and node.name in ('chrome_fill', 'bolt_decal', 'flipper', 'silver', 'bone_seg'):
        exec(ast.get_source_segment(src, node), ns)

def take(pad=0):
    """crop the canvas to what was drawn; tonemap as the table is; return (x0, y0, premult RGBA uint8)"""
    c = 330 * np.tanh(cv.c / 330.0) * 1.08
    a = cv.a[..., 0]
    vis = (a > 0.004) | (c.max(-1) > 1.5)
    ys, xs = np.nonzero(vis)
    if len(xs) == 0: return (0, 0, np.zeros((1, 1, 4), np.uint8))
    x0, x1, y0, y1 = xs.min() - pad, xs.max() + 1 + pad, ys.min() - pad, ys.max() + 1 + pad
    x0, y0 = max(0, x0), max(0, y0)
    rgba = np.dstack([np.clip(c, 0, 255), np.clip(a, 0, 1)[..., None] * 255])[y0:y1, x0:x1]
    cv.__init__()
    return (int(x0), int(y0), np.round(rgba).astype(np.uint8))

out = {}
def put(name, t):
    out[name + '_xy'] = np.array(t[:2], np.int32); out[name] = t[2]

# ---- flippers: NF frames from up (0) to down (NF-1); the pivots and the angles match the game's
NF = 16
PIV = (138.0, 298.0); L = 33.6
A_UP, A_DN = math.atan2(-14, 30.5), math.atan2(13, 31)
for side in (0, 1):
    for k in range(NF):
        t = A_UP + (A_DN - A_UP) * k / (NF - 1)
        px = PIV[0] if side == 0 else 2 * 179 - PIV[0]
        sx = 1 if side == 0 else -1
        ns['flipper'](px, PIV[1], px + sx * L * math.cos(t), PIV[1] + L * math.sin(t))
        put('flip%d_%02d' % (side, k), take())
out['flip_meta'] = np.array([NF, A_UP * 1e6, A_DN * 1e6, L * 1000], np.int64)

# ---- the ball, its shadow under it
BX, BY, BR = 40.0, 40.0, 4.6
ball = gfx.ell(BX, BY, BR)
shadow(ball, (2, 3), 1.5, 0.75)
comp(ball, ns['silver'](BX, BY, BR))
comp(gfx.mask(lambda d, s: d.ellipse(s(BX - BR, BY - BR, BX + BR, BY + BR), outline=255, width=SS)) * 0.35, (40, 40, 50))
t = take(); out['ball'] = t[2]; out['ball_xy'] = np.array([t[0] - 40, t[1] - 40], np.int32)  # offset from the centre

# ---- the skull drop target (from the user's cream skull), up, and its slot when it's down
_sk = Image.open(os.path.join(HERE, 'art', 'drop_skull.png')).convert('RGB').crop((120, 104, 328, 328))
DW, DH = 12, 13
_big = _sk.resize((DW * 8, DH * 8), Image.LANCZOS)
_l = np.asarray(_big.convert('L'), np.float32)
_am = np.clip((_l - 25) / 50, 0, 1)
_am = np.asarray(Image.fromarray((_am * 255).astype(np.uint8)).resize((DW, DH), Image.BOX), np.float32)[..., None] / 255
_rgb = np.asarray(_big.resize((DW, DH), Image.BOX), np.float32)
_rgb = np.clip(_rgb / np.maximum(_am, 0.05) * 1.1, 0, 255)  # undo the black background's darkening at the edges
DX0, DY0 = 40 - DW // 2, 40 - DH // 2
m = np.zeros((H, W, 1), np.float32); m[DY0:DY0 + DH, DX0:DX0 + DW] = _am
colr = np.zeros((H, W, 3), np.float32); colr[DY0:DY0 + DH, DX0:DX0 + DW] = _rgb
shadow(m, (1, 2), 1.2, 0.8)
comp(m, colr)
t = take(); out['drop_up'] = t[2]; out['drop_up_xy'] = np.array([t[0] - 40, t[1] - 40], np.int32)
slot = gfx.mask(lambda d, s: d.rounded_rectangle(s(34, 41, 46, 45), radius=2 * SS, fill=255))
comp(slot, (70, 62, 66))
comp(gfx.mask(lambda d, s: d.rounded_rectangle(s(35, 42, 45, 44.5), radius=1 * SS, fill=255)), (8, 4, 6))
t = take(); out['drop_dn'] = t[2]; out['drop_dn_xy'] = np.array([t[0] - 40, t[1] - 40], np.int32)

# ---- the plunger's cap (the spring is drawn by the game)
PL0, PL1 = 279, 292
cap = gfx.mask(lambda d, s: d.rounded_rectangle(s(PL0 + 2, 286, PL1 - 2, 300), radius=3 * SS, fill=255))
comp(cap, gfx.sphere_shade((PL0 + PL1) / 2, 293, 9, (70, 160, 255), (255, 255, 255)))
add_glow(cap, (40, 150, 255), 4, 1.0)
put('pcap', take())

# ---- the gate timer's ring, 0..30 s lit
RXc, cy_ = 334, 136
for k in range(31):
    if k:
        ring = gfx.mask(lambda d, s: d.arc(s(RXc - 21, cy_ - 21, RXc + 21, cy_ + 21), -90, -90 + 360 * k / 30, fill=255, width=3 * SS))
        comp(ring, (255, 140, 30)); add_glow(ring, (255, 100, 20), 3, 1.2)
    put('ring%02d' % k, take())

# ---- the right bone kicker, turning slowly: KF frames over a full turn about its centre
KF, KC, KH = 72, (246.0, 166.0), (14.0, -10.5)
for k in range(KF):
    t = 2 * math.pi * k / KF
    def rot(dx, dy): return (KC[0] + dx * math.cos(t) - dy * math.sin(t), KC[1] + dx * math.sin(t) + dy * math.cos(t))
    kb0, kb1 = rot(*KH), rot(-KH[0], -KH[1])
    o = rot(-3, 1); ox, oy = o[0] - KC[0], o[1] - KC[1]
    rub = gfx.line([(kb0[0] + ox, kb0[1] + oy), (kb1[0] + ox, kb1[1] + oy)], 1.4)
    comp(rub, (255, 50, 40)); add_glow(rub, (255, 30, 20), 3, 1.0)
    ns['bone_seg'](kb0, kb1, 5.6)
    put('kick%02d' % k, take())
out['kick_meta'] = np.array([KF], np.int32)

# ---- Heaven's own flippers, plunger cap and the seraph's iris, drawn with heaven.py's functions on
# black and on white: what differs between the two is how much shows through (the alpha)
hs = dict(np=np, math=math, gfx=gfx, W=W, H=H, SS=SS, xx=xx, yy=yy, C=gfx.C, mask=gfx.mask, ell=gfx.ell, poly=gfx.poly,
          line=gfx.line, sphere_shade=gfx.sphere_shade, comp=gfx.comp, add_glow=gfx.add_glow, Image=Image, ImageFilter=ImageFilter,
          pmask=np.ones((H, W, 1), np.float32), PL0=PL0, PL1=PL1, GOLD=(232, 176, 62), GOLDHI=(255, 244, 190), GOLDLO=(120, 72, 18))
hsrc = open(os.path.join(HERE, 'heaven.py')).read()
for node in ast.parse(hsrc).body:
    if isinstance(node, ast.FunctionDef) and node.name in ('blur', 'emboss', 'solid', 'gold', 'shadow', 'ring', 'flipper', 'plunger'):
        exec(ast.get_source_segment(hsrc, node), hs)
def both(draw):
    r = []
    for bg in (0.0, 255.0):
        gfx.img = np.full((H, W, 3), bg, np.float32); draw(); r.append(gfx.img)
    cv.c = r[0]; cv.a = np.clip(1 - (r[1] - r[0]).mean(-1, keepdims=True) / 255.0, 0, 1)
    faint = (cv.a[..., 0] < .012) & (cv.c.max(-1) < 3); cv.a[faint] = 0; cv.c[faint] = 0   # no far-off specks in the crop
    return take()
for side in (0, 1):
    for k in range(NF):
        t = A_UP + (A_DN - A_UP) * k / (NF - 1)
        px = PIV[0] if side == 0 else 2 * 179 - PIV[0]; sx = 1 if side == 0 else -1
        put('hflip%d_%02d' % (side, k), both(lambda: hs['flipper'](px, PIV[1], px + sx * L * math.cos(t), PIV[1] + L * math.sin(t))))
put('hpcap', both(hs['plunger']))
def iris():
    r = 5.4; q = np.clip(np.hypot(xx + .5 - 40, yy + .5 - 40) / r, 0, 1)[..., None]
    gfx.comp(gfx.ell(40, 40, r), gfx.C((40, 150, 255)) * (1.25 - .75 * q) + gfx.C((255, 250, 200)) * np.clip(.55 - q, 0, 1))
    gfx.comp(hs['ring'](40, 40, r, .8) * .8, (16, 24, 70)); gfx.comp(gfx.ell(40, 40, r * .4), (8, 8, 26)); gfx.comp(gfx.ell(38.1, 37.6, 1.1), (255, 255, 255))
t = both(iris); out['iris'] = t[2]; out['iris_xy'] = np.array([t[0] - 40, t[1] - 40], np.int32)

# ---- Canada's flippers (and locked ones), plunger cap, goalie, net frame, ice resurfacer, loonie, barrel, hats and banners
cs = {'__file__': os.path.join(HERE, 'canada.py')}
csrc = open(cs['__file__']).read()
exec(csrc[:csrc.index('# ------------------------------------------------------------------ side walls')], cs)
cs['pmask'] = np.ones((H, W, 1), np.float32)
for node in ast.parse(csrc).body:
    if isinstance(node, ast.FunctionDef): exec(ast.get_source_segment(csrc, node), cs)
cs.update(GX=179, GT=32, GB=71)
def spr(name, ox, oy, draw):
    """a sprite placed by the point (ox, oy) it was drawn round"""
    t = both(draw); out[name] = t[2]; out[name + '_xy'] = np.array([t[0] - ox, t[1] - oy], np.int32)
for side in (0, 1):
    for k in range(NF):
        t = A_UP + (A_DN - A_UP) * k / (NF - 1)
        px = PIV[0] if side == 0 else 2 * 179 - PIV[0]; sx = 1 if side == 0 else -1
        spr('cflip%d_%02d' % (side, k), 0, 0, lambda: cs['flipper'](px, PIV[1], px + sx * L * math.cos(t), PIV[1] + L * math.sin(t)))
    spr('cgrey%d' % side, 0, 0, lambda: cs['grey_flipper'](side))
spr('cpcap', 0, 0, cs['plunger'])
spr('goalie', 100, 100, lambda: cs['goalie'](100, 100))
spr('netframe', 0, 0, cs['netframe'])
RF = 6                                          # wheel frames; 0-5 facing right, 6-11 facing left
for d, sg in enumerate((1, -1)):
    for k in range(RF): spr('resurf%02d' % (d * RF + k), 150, 150, lambda: cs['resurfacer'](150, 150, sg, k / RF))
def squeeze(a, xy, q):                          # seen part way through a turn
    w = max(1, round(a.shape[1] * q)); return np.asarray(Image.fromarray(a, 'RGBa').resize((w, a.shape[0]), Image.BOX)), np.array([round(xy[0] * q), xy[1]], np.int32)
for d in (0, 1):
    for j, q in enumerate((.72, .34)):
        n = 'resurf%02d' % (2 * RF + 2 * d + j); out[n], out[n + '_xy'] = squeeze(out['resurf%02d' % (d * RF)], out['resurf%02d_xy' % (d * RF)], q)
for k in range(12): spr('loonie%02d' % k, 100, 100, lambda: cs['loonie'](100, 100, 10, k / 12))
for k in range(5): spr('barrel%d' % k, 100, 100, lambda: cs['barrel'](100, 100, (0, .12, .8, 1.57, 2.35)[k]))
for k in range(6):
    for j, a in enumerate((-.4, 0, .4)): spr('hat%02d' % (k * 3 + j), 100, 100, lambda: cs['hat_at'](100, 100, k, a))
for k in range(3): spr('banner%d' % k, 0, 0, lambda: cs['banner'](k))

# ---- Cyberpunk's flippers, plunger cap, glass ramp (a chevron lit at a time, or all), robot girl, speech bubble, banners,
# and the ball as it is drawn over System Overload's colours
ys_ = {'__file__': os.path.join(HERE, 'cyber.py')}
ysrc = open(ys_['__file__']).read()
exec(ysrc[:ysrc.index('# ------------------------------------------------------------------ side walls')], ys_)
ys_.update(pmask=np.ones((H, W, 1), np.float32), _F={})
for node in ast.parse(ysrc).body:
    if isinstance(node, ast.FunctionDef): exec(ast.get_source_segment(ysrc, node), ys_)
for side in (0, 1):
    for k in range(NF):
        t = A_UP + (A_DN - A_UP) * k / (NF - 1)
        px = PIV[0] if side == 0 else 2 * 179 - PIV[0]; sx = 1 if side == 0 else -1
        spr('yflip%d_%02d' % (side, k), 0, 0, lambda: ys_['flipper'](px, PIV[1], px + sx * L * math.cos(t), PIV[1] + L * math.sin(t), ys_['CY'] if side == 0 else ys_['MG']))
spr('ypcap', 0, 0, ys_['plunger'])
for k in range(6): spr('ramp%d' % k, 0, 0, lambda: ys_['ramp'](k))
spr('girl', 0, 0, ys_['girl'])
spr('lost', 0, 0, lambda: ys_['bubble'](['CONNECTION', 'LOST'], 189, 191, 270, 232, (199, 252)))
for k in range(4): spr('ybanner%d' % k, 0, 0, lambda: ys_['banner'](k))
spr('yball', 40, 40, lambda: ys_['ball_over'](40, 40))

# ---- text styles: one sprite per glyph (shadow and glow included), in the HUD's condensed font
from PIL import ImageDraw, ImageFont
FD = os.path.join(HERE, 'fonts')
STYLES = [  # colour, size (px), glow
    ((255, 170, 50), 22, 1.2),   # 0 score
    ((220, 220, 255), 20, 0.6),  # 1 high score
    ((255, 240, 200), 22, 1.3),  # 2 gate timer
    ((90, 220, 255), 20, 0.6),   # 3 cyan
    ((210, 150, 255), 20, 0.6),  # 4 purple (bonus)
    ((255, 235, 120), 20, 0.8),  # 5 score popups
    ((225, 225, 240), 20, 0.3),  # 6 white
    ((255, 215, 90), 28, 1.0),   # 7 big yellow
    ((255, 60, 40), 34, 1.0),    # 8 huge red (GAME OVER)
    ((255, 60, 40), 26, 1.0),    # 9 red (MORE BOARDS COMING!)
    ((255, 120, 60), 20, 0.8),   # 10 orange
    ((90, 255, 140), 26, 0.9),   # 11 green
    ((90, 220, 255), 40, 1.0),   # 12 huge cyan (initials)
    ((255, 60, 40), 22, 1.0),    # 13 callout red
    ((255, 215, 90), 22, 1.3),   # 14 callout yellow
    ((90, 255, 140), 22, 1.0),   # 15 callout green
    ((90, 220, 255), 22, 1.0),   # 16 callout cyan
    ((255, 170, 50), 18, 1.2),   # 17 score, for long numbers
    ((255, 40, 30), 26, 1.4),    # 18 cup flash red
    ((255, 215, 90), 40, 1.0),   # 19 huge yellow (initials)
    ((255, 215, 90), 34, 1.0),   # 20 huge yellow (final score)
    ((220, 220, 255), 17, 0.6),  # 21 high score, for long numbers
    ((210, 150, 255), 22, 1.0),  # 22 callout purple
    ((255, 60, 40), 20, 1.0),    # 23 red
    ((255, 215, 90), 20, 1.0),   # 24 yellow
    ((90, 255, 140), 20, 0.9),   # 25 green
    ((255, 225, 90), 30, 1.0),   # 26 final score
]
CHARS = [chr(c) for c in range(32, 127)]
for si, (col, size, g) in enumerate(STYLES):
    f = ImageFont.truetype(os.path.join(FD, 'BarlowCondensed-ExtraBold.ttf'), size)
    f4 = ImageFont.truetype(os.path.join(FD, 'BarlowCondensed-ExtraBold.ttf'), size * 4)
    cap = f.getbbox('H')[1]
    for ch in CHARS:
        adv = int(round(f.getlength(ch)))
        name = 'g%02d_%03d' % (si, ord(ch))
        if ch == ' ':
            out[name + '_xy'] = np.array([0, 0, adv], np.int32); out[name] = np.zeros((1, 1, 4), np.uint8); continue
        x, y = 30, 30
        mm = Image.new('L', (W * 4, H * 4), 0)
        ImageDraw.Draw(mm).text((x * 4, (y - cap) * 4), ch, font=f4, fill=255)
        m = np.asarray(mm.resize((W, H), Image.BOX), np.float32)[..., None] / 255.0
        comp(np.roll(np.roll(m, 1, 0), 1, 1) * 0.9, (0, 0, 0))
        vg = np.clip((yy - y) / (size * 0.75), 0, 1)[..., None]
        comp(m, np.clip(np.asarray(col, np.float32) * (1.15 - 0.4 * vg), 0, 255))
        if g: add_glow(m, col, 1.8, g * 0.45)
        t = take()
        out[name] = t[2]; out[name + '_xy'] = np.array([t[0] - x, t[1] - y, adv], np.int32)
out['styles'] = np.array([[1, s[1]] for s in STYLES], np.int32)
np.savez_compressed(os.path.join(sys.argv[1], 'sprites.npz'), **out)
print('sprites ok', len(out))
