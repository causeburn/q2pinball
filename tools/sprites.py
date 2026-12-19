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
    if isinstance(node, ast.FunctionDef) and node.name in ('chrome_fill', 'bolt_decal', 'flipper', 'silver'):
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
PIV = (138.0, 286.0); L = 33.6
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

# ---- the plunger's cap (the spring is drawn by the game)
PL0, PL1 = 279, 292
cap = gfx.mask(lambda d, s: d.rounded_rectangle(s(PL0 + 2, 286, PL1 - 2, 300), radius=3 * SS, fill=255))
comp(cap, gfx.sphere_shade((PL0 + PL1) / 2, 293, 9, (70, 160, 255), (255, 255, 255)))
add_glow(cap, (40, 150, 255), 4, 1.0)
put('pcap', take())

# ---- the gate timer's ring, 0..30 s lit
RXc, cy_ = 334, 122
for k in range(31):
    if k:
        ring = gfx.mask(lambda d, s: d.arc(s(RXc - 20, cy_ - 20, RXc + 20, cy_ + 20), -90, -90 + 360 * k / 30, fill=255, width=3 * SS))
        comp(ring, (255, 140, 30)); add_glow(ring, (255, 100, 20), 3, 1.2)
    put('ring%02d' % k, take())

# ---- text styles: one sprite per glyph (shadow and glow included), drawn as the mockup's hud()
STYLES = [  # colour, sx, sy, glow
    ((255, 170, 50), 1, 2, 1.2),   # 0 score
    ((220, 220, 255), 1, 1, 0.6),  # 1 high score, small white
    ((255, 240, 200), 2, 2, 1.3),  # 2 gate timer
    ((90, 220, 255), 1, 1, 1.0),   # 3 cyan
    ((210, 150, 255), 1, 1, 0.6),  # 4 purple (bonus)
    ((255, 235, 120), 1, 1, 1.0),  # 5 score popups
    ((225, 225, 240), 1, 1, 0.8),  # 6 white text
    ((255, 215, 90), 2, 2, 1.3),   # 7 big yellow
    ((255, 60, 40), 2, 2, 1.3),    # 8 big red
    ((255, 60, 40), 1, 2, 1.3),    # 9 tall red (MORE BOARDS COMING!)
    ((255, 120, 60), 1, 1, 0.8),   # 10 orange
    ((90, 255, 140), 2, 2, 1.2),   # 11 big green
    ((90, 220, 255), 2, 2, 1.2),   # 12 big cyan
]
CHARS = [chr(c) for c in range(32, 127)]
for si, (col, sx, sy, g) in enumerate(STYLES):
    for ch in CHARS:
        if ch not in gfx.FONT: continue
        x, y = 20, 20
        comp(gfx.text_mask(ch, x + 1, y + 1, sx, sy), (0, 0, 0))
        m = gfx.text_mask(ch, x, y, sx, sy)
        vg = np.clip((yy - y) / (7 * sy), 0, 1)[..., None]
        comp(m, np.clip(np.asarray(col, np.float32) * (1.15 - 0.4 * vg), 0, 255))
        if g: add_glow(m, col, 2.2, g)
        t = take()
        name = 'g%02d_%03d' % (si, ord(ch))
        out[name] = t[2]; out[name + '_xy'] = np.array([t[0] - x, t[1] - y, len(gfx.FONT[ch][0])], np.int32)
out['styles'] = np.array([[s[1], s[2]] for s in STYLES], np.int32)
np.savez_compressed(os.path.join(sys.argv[1], 'sprites.npz'), **out)
print('sprites ok', len(out))
