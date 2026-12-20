# Mockups of the screens with larger text (not used by the build yet). Usage: mock_screens.py OUTDIR
import os, sys, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
HERE = os.path.dirname(os.path.abspath(__file__))
OUTD = sys.argv[1]
TUNNEL = sys.argv[2]

def header(state):
    os.environ['STATE'] = state
    src = open(os.path.join(HERE, 'mock_big.py')).read()
    src = src[:src.index('skull_wall(0, TL - 2, 1)')]
    ns = {'__file__': os.path.join(HERE, 'mock_big.py')}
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
def save(name, arr): Image.fromarray(arr).save(os.path.join(OUTD, name))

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

# ---- title: the tunnel picture, the logo, bigger text
ns = header('open'); W, H = ns['W'], ns['H']
tun = Image.open(TUNNEL).convert('RGB')
s = W / tun.width; tun = tun.resize((W, int(tun.height * s)), Image.LANCZOS)
top = (tun.height - H) // 2; tun = tun.crop((0, top, W, top + H))
bg = np.asarray(tun, np.float32)
ns['gfx'].img = bg.copy()
lg = Image.open(os.path.join(HERE, '..', 'build', 'logo.png')).convert('RGBA')
lg = lg.resize((int(lg.width * 196 / lg.height), 196), Image.LANCZOS)
lgA = np.asarray(lg, np.float32); la = lgA[..., :3]; fa = lgA[..., 3:] / 255
X0, Y0 = (W - lg.width) // 2, 4
shd = np.asarray(Image.fromarray((fa[..., 0] * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(10)), np.float32)[..., None] / 255
img = ns['gfx'].img
img[Y0:Y0 + lg.height, X0:X0 + lg.width] *= (1 - 0.85 * np.clip(shd * 1.4, 0, 1))
img[Y0:Y0 + lg.height, X0:X0 + lg.width] = img[Y0:Y0 + lg.height, X0:X0 + lg.width] * (1 - fa) + la * fa
# a dark band behind the text so it reads over the dots
yy, xx = ns['yy'], ns['xx']
band = np.clip(1 - np.abs(yy + 0.5 - 254) / 52, 0, 1)[..., None] * np.clip(1.4 - np.abs(xx + 0.5 - W / 2) / 130, 0, 1)[..., None]
ns['gfx'].img = img * (1 - 0.8 * np.clip(band * 1.5, 0, 1))
T(ns, "PRESS PLAY", W / 2, 214, (255, 210, 80), 28, 1.0)
T(ns, "HIGH SCORE", W / 2, 252, (90, 220, 255), 20, 0.6)
T(ns, "CBN  150,000", W / 2, 276, (225, 225, 255), 20, 0.5)
save('title_big.png', finish(ns, ns['gfx'].img))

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
T(ns, "YOU ESCAPED THE INFERNO", W / 2, 124, (255, 120, 70), 20, 0.6)
for i, t in enumerate(("WANT TO MAKE A BOARD OR", "SEE SOMETHING CHANGED?", "ADD YOUR COMMENTS TO THE")):
    T(ns, t, W / 2, 152 + 20 * i, (225, 225, 240), 20, 0.3)
T(ns, "CAUSEBURN GITHUB!", W / 2, 212, (90, 220, 255), 20, 0.8)
T(ns, "MORE BOARDS COMING!", W / 2, 242, (255, 60, 40), 26, 1.0)
T(ns, "FINAL SCORE  104,350", W / 2, 278, (200, 200, 220), 20, 0.4)
save('thanks_big.png', finish(ns, ns['gfx'].img))

# ---- game over: the same skull wall and skull
ns = header('open'); warm(ns, 21, 80)
T(ns, "GAME OVER", W / 2, 10, (255, 60, 40), 34, 1.0)
skull(ns, W / 2, 96, 84)
T(ns, "FINAL SCORE", W / 2, 156, (90, 220, 255), 20, 0.6)
T(ns, "88,450", W / 2, 180, (255, 215, 90), 34, 1.0)
T(ns, "NEW HIGH SCORE!", W / 2, 228, (90, 255, 140), 26, 0.9)
T(ns, "PRESS PLAY", W / 2, 270, (225, 225, 240), 20, 0.3)
save('over_big.png', finish(ns, ns['gfx'].img))

# ---- initials
ns = header('open'); warm(ns, 31, 120)
T(ns, "NEW HIGH SCORE!", W / 2, 8, (255, 215, 90), 26, 1.0)
T(ns, "88,450", W / 2, 36, (255, 170, 50), 22, 0.8)
T(ns, "ENTER YOUR INITIALS", W / 2, 64, (90, 220, 255), 20, 0.6)
for i, c in enumerate("CBA"):
    T(ns, c, W / 2 + (i - 1) * 36, 86, (255, 215, 90) if i == 1 else (90, 220, 255), 40, 1.0)
ns['comp'](ns['mask'](lambda d, s: d.rectangle(s(W / 2 - 10, 120, W / 2 + 10, 122), fill=255)), (255, 215, 90))
T(ns, "WHEEL: LETTER   CENTRE: NEXT", W / 2, 132, (225, 225, 240), 20, 0.3)
T(ns, "HIGH SCORES", W / 2, 160, (90, 220, 255), 20, 0.6)
for i, (n, v) in enumerate((("CBN", "150,000"), ("DMN", "100,000"), ("CBA", "88,450"), ("IMP", "75,000"), ("BAT", "50,000"))):
    col = (255, 215, 90) if n == "CBA" else (225, 225, 255)
    T(ns, n, W / 2 - 50, 182 + 22 * i, col, 20, 0.3, center=False)
    T(ns, v, W / 2 + 60, 182 + 22 * i, col, 20, 0.3)
save('initials_big.png', finish(ns, ns['gfx'].img))
print('mock screens ok')
