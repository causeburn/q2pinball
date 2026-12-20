# Full-screen backgrounds for the title, thank-you, game-over and initials screens, with their fixed
# text; text that changes is drawn by the game. Usage: screens.py OUTDIR -> title/thanks/over/init.npy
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

def warm(ns, seed, cy=100):
    W, H = ns['W'], ns['H']; xx, yy, C = ns['xx'], ns['yy'], ns['C']
    bg = wall(ns, seed) * 0.45
    vx = (xx + 0.5 - W / 2) / 170; vy = (yy + 0.5 - cy) / 150
    glow = np.clip(1 - np.sqrt(vx ** 2 + vy ** 2), 0, 1)[..., None] ** 1.6
    tb = np.clip(1 - np.abs(yy + 0.5 - 200) / 90, 0, 1)[..., None] * np.clip(1.3 - np.abs(xx + 0.5 - W / 2) / 140, 0, 1)[..., None]
    bg = bg * (1 - 0.88 * np.clip(tb * 1.5, 0, 1))
    ns['gfx'].img = bg + glow * (C((255, 120, 30)) * 0.4)

# ---- game over, centred: everything lower, the group balanced top to bottom
ns = header('open'); W, H = ns['W'], ns['H']; warm(ns, 21, 120)
T(ns, "GAME OVER", W / 2, 40, (255, 60, 40), 34, 1.0)
skull(ns, W / 2, 120, 84)
T(ns, "FINAL SCORE", W / 2, 172, (90, 220, 255), 20, 0.6)
bg = finish(ns, ns['gfx'].img)
save('over_centred_bg.png', bg)
if os.environ.get('MOCKTEXT', '1') == '1':
    T(ns, "5,586", W / 2, 194, (255, 215, 90), 34, 1.0)
    if os.environ.get('NEWHI') == '1': T(ns, "NEW HIGH SCORE!", W / 2, 234, (90, 255, 140), 26, 0.9)
    T(ns, "PRESS PLAY", W / 2, 278, (225, 225, 240), 20, 0.3)
    Image.fromarray(finish(ns, ns['gfx'].img)).save(os.path.join(OUTD, os.environ.get('NAME', 'over_mock.png')))
