# Full-screen backgrounds for the title, thank-you and game-over screens (text that changes is
# drawn by the game). Usage: screens.py OUTDIR. Writes title.npy, thanks.npy, over.npy (uint8 RGB).
import os, sys, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
HERE = os.path.dirname(os.path.abspath(__file__))
OUTD = sys.argv[1]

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

# ---- title: skull wall, dark vignette, the logo
ns = header('open'); g = ns['gfx']; np_ = np; W, H = ns['W'], ns['H']; xx, yy, C = ns['xx'], ns['yy'], ns['C']
bg = wall(ns, 3)
vx = (xx + 0.5 - W / 2) / 150; vy = (yy + 0.5 - 125) / 135
v = np.clip(1.15 - np.sqrt(vx ** 2 + vy ** 2), 0, 1)[..., None]
bg = bg * (1 - 0.85 * v) + C((40, 6, 6)) * 0.85 * v * 0.6
tb = np.clip(1 - np.abs(yy + 0.5 - 276) / 34, 0, 1)[..., None] * np.clip(1.25 - np.abs(xx + 0.5 - W / 2) / 120, 0, 1)[..., None]
bg = bg * (1 - 0.8 * np.clip(tb * 1.6, 0, 1))
env = dict(os.environ, LOGO_OUT=os.path.join(OUTD, 'logo.png'))
subprocess.run(['python3', '-I', os.path.join(HERE, 'logo3.py'), '250', '230'], check=True, env=env, capture_output=True)
lgA = np.asarray(Image.open(os.path.join(OUTD, 'logo.png')), np.float32)
LW, LH = lgA.shape[1], lgA.shape[0]; la = lgA[..., :3]; fa = lgA[..., 3:] / 255
shd = np.asarray(Image.fromarray((fa[..., 0] * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(10)), np.float32)[..., None] / 255
X0, Y0 = (W - LW) // 2, 6
bg[Y0:Y0 + LH, X0:X0 + LW] *= (1 - 0.88 * np.clip(shd * 1.4, 0, 1))
bg[Y0:Y0 + LH, X0:X0 + LW] = bg[Y0:Y0 + LH, X0:X0 + LW] * (1 - fa) + la * fa
np.save(os.path.join(OUTD, 'title.npy'), finish(ns, bg))

# ---- thank-you: skull wall, warm glow, the user's grinning skull, the fixed lines
ns = header('open'); g = ns['gfx']; xx, yy, C = ns['xx'], ns['yy'], ns['C']
comp, add_glow, text_mask, text_w = ns['comp'], ns['add_glow'], ns['text_mask'], ns['text_w']
bg = wall(ns, 11) * 0.45
vx = (xx + 0.5 - W / 2) / 170; vy = (yy + 0.5 - 100) / 150
glow = np.clip(1 - np.sqrt(vx ** 2 + vy ** 2), 0, 1)[..., None] ** 1.6
tb = np.clip(1 - np.abs(yy + 0.5 - 222) / 70, 0, 1)[..., None] * np.clip(1.3 - np.abs(xx + 0.5 - W / 2) / 130, 0, 1)[..., None]
bg = bg * (1 - 0.85 * np.clip(tb * 1.5, 0, 1))
g.img = bg + glow * (C((255, 120, 30)) * 0.45)
def txt(t, y, col, sx=1, sy=1, gg=0.8):
    x = int(W / 2 - text_w(t, sx) / 2)
    comp(text_mask(t, x + 1, y + 1, sx, sy), (0, 0, 0))
    m = text_mask(t, x, y, sx, sy)
    comp(m, col); add_glow(m, col, 2, gg)
sk = Image.open(os.path.join(HERE, 'art', 'thanks_skull.jpg')).convert('L')
sk = sk.crop(Image.eval(sk, lambda v: 255 if v > 128 else 0).getbbox())
SKH = 104
sk = sk.resize((int(sk.width * SKH / sk.height), SKH), Image.LANCZOS)
SKA = np.asarray(sk, np.float32) / 255
fl = Image.eval(sk, lambda v: 255 if v > 100 else 0).convert('L')
fl = Image.fromarray(np.pad(np.asarray(fl), 12)).filter(ImageFilter.MaxFilter(15)).filter(ImageFilter.MinFilter(15)).copy()
ImageDraw.floodfill(fl, (0, 0), 128)
SKF = (np.asarray(fl)[12:-12, 12:-12] != 128).astype(np.float32)
h, w = SKA.shape; cx, cy = W / 2, 100
x0, y0 = int(cx - w / 2), int(cy - h / 2)
a = np.zeros((H, W), np.float32); a[y0:y0 + h, x0:x0 + w] = SKA; a = a[..., None]
f_ = np.zeros((H, W), np.float32); f_[y0:y0 + h, x0:x0 + w] = SKF
sh = np.roll(np.roll(a, 4, 0), 3, 1)
comp(np.asarray(Image.fromarray((sh[..., 0] * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(3)), np.float32)[..., None] / 255 * 0.7, (0, 0, 0))
comp(f_[..., None], (8, 4, 6))
comp(a, ns['sphere_shade'](cx - 14, cy - 22, 95, (232, 226, 212), (255, 255, 250)))
F = g.FONT
txt("THANKS FOR PLAYING!", 22, (255, 215, 90), 2, 2, 1.2)
txt("YOU ESCAPED THE INFERNO", 168, (255, 120, 70), gg=0.6)
txt("WANT TO MAKE A BOARD OR", 188, (225, 225, 240))
txt("SEE SOMETHING CHANGED?", 200, (225, 225, 240))
txt("ADD YOUR COMMENTS TO THE", 212, (225, 225, 240))
txt("CAUSEBURN GITHUB!", 224, (90, 220, 255), gg=1.0)
np.save(os.path.join(OUTD, 'thanks.npy'), finish(ns, g.img))

# ---- game over / high-score entry: a dark skull wall with a red underglow
ns = header('closed'); C = ns['C']; xx, yy = ns['xx'], ns['yy']
bg = wall(ns, 21) * 0.38
vy = np.clip((yy - 120) / 200, 0, 1)[..., None]
bg = bg + C((90, 8, 4)) * vy ** 2 * 0.9
vx = (xx + 0.5 - W / 2) / 150; v2 = (yy + 0.5 - 160) / 150
v = np.clip(1.1 - np.sqrt(vx ** 2 + v2 ** 2), 0, 1)[..., None]
bg = bg * (1 - 0.75 * v)
np.save(os.path.join(OUTD, 'over.npy'), finish(ns, bg))
print('screens ok')
