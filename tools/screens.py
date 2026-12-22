# Full-screen backgrounds for the title, board select, thank-you, game-over and initials screens, with
# their fixed text; text that changes is drawn by the game.
# Usage: screens.py OUTDIR -> title/sel0/sel1/thanks/over/init.npy (the table layers must be in OUTDIR already)
import os, sys, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
HERE = os.path.dirname(os.path.abspath(__file__))
OUTD = sys.argv[1]
TUNNEL = os.path.join(HERE, 'art', 'tunnel.png')

def header(state):
    os.environ['STATE'] = state
    src = open(os.path.join(HERE, 'table.py')).read()
    src = src[:src.index('skull_wall(0, TL - 2, 1)')]
    ns = {'__file__': os.path.join(HERE, 'table.py')}
    exec(src, ns)
    ns['TL'], ns['TR'] = -1000, 2000
    return ns
def finish(ns, img):
    W, H, SS = ns['W'], ns['H'], ns['SS']
    out = np.clip(330 * np.tanh(img / 330.0) * 1.08, 0, 255)
    corner = Image.new('L', (W * SS, H * SS), 0)
    ImageDraw.Draw(corner).rounded_rectangle((0, 0, W * SS - 1, H * SS - 1), radius=22 * SS, fill=255)
    return (out * (np.asarray(corner.resize((W, H), Image.BOX), np.float32)[..., None] / 255)).astype(np.uint8)
def wall(ns, seed):
    for k in range(5): ns['skull_wall'](k * 75, k * 75 + 74, seed + k)
    return ns['gfx'].img.copy()
def save(name, arr): np.save(os.path.join(OUTD, name.replace('_big.png', '.npy')), arr)

# the grinning skull, bone white, as a mask
def skull(ns, cx, cy, h):
    g = ns['gfx']; W, H = ns['W'], ns['H']
    sk = Image.open(os.path.join(HERE, 'art', 'thanks_skull.jpg')).convert('L')
    sk = sk.crop(Image.eval(sk, lambda v: 255 if v > 128 else 0).getbbox())
    sk = sk.resize((int(sk.width * h / sk.height), h), Image.LANCZOS)
    A = np.asarray(sk, np.float32) / 255
    fl = Image.eval(sk, lambda v: 255 if v > 100 else 0).convert('L')
    fl = Image.fromarray(np.pad(np.asarray(fl), 12)).filter(ImageFilter.MaxFilter(15)).filter(ImageFilter.MinFilter(15)).copy()
    ImageDraw.floodfill(fl, (0, 0), 128)
    F = (np.asarray(fl)[12:-12, 12:-12] != 128).astype(np.float32)
    hh, w = A.shape; x0, y0 = int(cx - w / 2), int(cy - hh / 2)
    a = np.zeros((H, W), np.float32); a[y0:y0 + hh, x0:x0 + w] = A; a = a[..., None]
    f_ = np.zeros((H, W), np.float32); f_[y0:y0 + hh, x0:x0 + w] = F
    sh = np.roll(np.roll(a, 3, 0), 3, 1)
    ns['comp'](np.asarray(Image.fromarray((sh[..., 0] * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(3)), np.float32)[..., None] / 255 * 0.7, (0, 0, 0))
    ns['comp'](f_[..., None], (8, 4, 6))
    ns['comp'](a, ns['sphere_shade'](cx - 10, cy - 16, h * 0.9, (232, 226, 212), (255, 255, 250)))

T = lambda ns, *a, **k: ns['thud'](*a, **k)

# ---- the tunnel screens: title, game over, board select
tun = Image.open(TUNNEL).convert('RGB').resize((375, 375), Image.LANCZOS).crop((0, 27, 375, 347))
def tunnel():
    ns = header('open'); ns['gfx'].img = np.asarray(tun, np.float32).copy(); return ns
def band(ns, cx, cy, rx, ry, k=.8):
    """a soft dark patch behind text so it reads over the dots"""
    b = np.clip(1.5 - np.hypot((ns['xx'] - cx) / rx, (ns['yy'] - cy) / ry) * 1.2, 0, 1)[..., None]
    ns['gfx'].img *= 1 - k * b
def logo(ns, script, h=196, y0=4):
    """a logo with a dark halo that fades out softly on every side"""
    png = os.path.join(OUTD, script + '.png')
    subprocess.run(['python3', '-I', os.path.join(HERE, script + '.py'), '250', '230'], check=True, env=dict(os.environ, LOGO_OUT=png), capture_output=True)
    W, H, g = ns['W'], ns['H'], ns['gfx']
    lg = Image.open(png).convert('RGBA'); lg = lg.resize((int(lg.width * h / lg.height), h), Image.LANCZOS)
    A = np.asarray(lg, np.float32); a = A[..., 3:] / 255; x0 = (W - lg.width) // 2
    full = np.zeros((H, W), np.uint8); full[y0:y0 + h, x0:x0 + lg.width] = A[..., 3]
    sh = np.asarray(Image.fromarray(full).filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(10)), np.float32)[..., None] / 255
    g.img *= 1 - .85 * np.clip(sh * 1.4, 0, 1)
    v = g.img[y0:y0 + h, x0:x0 + lg.width]; v[:] = v * (1 - a) + A[..., :3] * a
def right(ns, s, xr, y, col, size=20, glow=.6):
    w = sum(ns['_font'](size).getlength(c) for c in s); T(ns, s, xr - w / 2, y, col, size, glow)
CYAN, YELLOW, WHITE = (90, 220, 255), (255, 225, 90), (228, 228, 242)

ns = tunnel(); W, H = ns['W'], ns['H']
logo(ns, 'logo3'); band(ns, 187, 225, 90, 26); band(ns, 296, 266, 84, 34)
right(ns, "HIGH SCORE", 347, 246, CYAN)          # lower right, clear of the rounded corner
save('title_big.png', finish(ns, ns['gfx'].img))

ns = tunnel(); logo(ns, 'logo_over'); band(ns, 187, 250, 130, 62)
T(ns, "FINAL SCORE", 187, 207, CYAN, 20, 0.6)
save('over_big.png', finish(ns, ns['gfx'].img))

BOARDS = (('INFERNO', 'L_closed.npy', (255, 90, 50)), ('HEAVEN', 'HL_closed.npy', (255, 214, 100)))
for sel in range(len(BOARDS)):
    ns = tunnel(); g = ns['gfx']; SS = ns['SS']; g.img *= .5
    T(ns, "SELECT A BOARD", 187, 14, YELLOW, 28, 1.0)
    for i, (name, layer, col) in enumerate(BOARDS):
        on = i == sel; h = 192 if on else 160
        t = Image.fromarray(np.load(os.path.join(OUTD, layer))).crop((81, 0, 294, 320)).resize((round(213 * h / 320), h), Image.LANCZOS)
        cx = 112 if i == 0 else 263; x0, y0 = cx - t.width // 2, 142 - h // 2
        rr = lambda q, **k: ns['mask'](lambda d, s: d.rounded_rectangle(s(x0 - q, y0 - q, x0 + t.width + q, y0 + h + q), radius=int((h * .16 + q) * SS), **k))
        if on: ns['add_glow'](rr(3, fill=255), col, 9, .9)
        a = np.zeros((H, W, 3), np.float32); a[y0:y0 + h, x0:x0 + t.width] = np.asarray(t, np.float32)
        ns['comp'](rr(0, fill=255), a * (1 if on else .42))
        ns['comp'](rr(2, outline=255, width=int((3 if on else 1.5) * SS)), col if on else (110, 112, 130))
        T(ns, name, cx, 246, col if on else (150, 152, 170), 26 if on else 22, 1.0 if on else 0.1)
    for sg, x in ((-1, 32), (1, 343)):
        m = ns['poly']([(x + sg * 7, 142), (x - sg * 5, 131), (x - sg * 5, 153)]); ns['comp'](m, CYAN); ns['add_glow'](m, CYAN, 2.5, .8)
    T(ns, "PREV / NEXT: CHOOSE    PLAY: START", 187, 280, WHITE, 20, 0.3)
    save('sel%d_big.png' % sel, finish(ns, g.img))

# ---- thank-you: skull wall, warm glow, the skull, bigger lines
def warm(ns, seed, cy=100):
    W, H = ns['W'], ns['H']; xx, yy, C = ns['xx'], ns['yy'], ns['C']
    bg = wall(ns, seed) * 0.45
    vx = (xx + 0.5 - W / 2) / 170; vy = (yy + 0.5 - cy) / 150
    glow = np.clip(1 - np.sqrt(vx ** 2 + vy ** 2), 0, 1)[..., None] ** 1.6
    tb = np.clip(1 - np.abs(yy + 0.5 - 200) / 90, 0, 1)[..., None] * np.clip(1.3 - np.abs(xx + 0.5 - W / 2) / 140, 0, 1)[..., None]
    bg = bg * (1 - 0.88 * np.clip(tb * 1.5, 0, 1))
    ns['gfx'].img = bg + glow * (C((255, 120, 30)) * 0.4)
ns = header('open'); warm(ns, 11, 70)
T(ns, "THANKS FOR PLAYING!", W / 2, 8, (255, 215, 90), 28, 1.0)
skull(ns, W / 2, 75, 76)
T(ns, "YOU PASSED THE PEARLY GATES", W / 2, 124, (255, 120, 70), 20, 0.6)
for i, t in enumerate(("WANT TO MAKE A BOARD OR", "SEE SOMETHING CHANGED?", "ADD YOUR COMMENTS TO THE")):
    T(ns, t, W / 2, 152 + 20 * i, (225, 225, 240), 20, 0.3)
T(ns, "CAUSEBURN GITHUB!", W / 2, 212, (90, 220, 255), 20, 0.8)
save('thanks_big.png', finish(ns, ns['gfx'].img))

# ---- initials
ns = header('open'); warm(ns, 31, 120)
T(ns, "NEW HIGH SCORE!", W / 2, 8, (255, 215, 90), 26, 1.0)
T(ns, "ENTER YOUR INITIALS", W / 2, 64, (90, 220, 255), 20, 0.6)
T(ns, "WHEEL: LETTER   CENTRE: NEXT", W / 2, 132, (225, 225, 240), 20, 0.3)
T(ns, "HIGH SCORES", W / 2, 160, (90, 220, 255), 20, 0.6)
save('init_big.png', finish(ns, ns['gfx'].img))
print('screens ok')
