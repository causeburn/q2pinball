import os, sys
os.environ['STATE'] = 'open'
src = open('/home/user/mock/hell19.py').read()
src = src[:src.index('skull_wall(0, TL - 2, 1)')]
exec(src)
gfx.FONT['Y'] = ['10001','10001','01010','00100','00100','00100','00100']
TL, TR = -1000, 2000
for k in range(5): skull_wall(k * 75, k * 75 + 74, 3 + k)
bg = gfx.img.copy()
# dark vignette behind the logo
vx = (xx + 0.5 - W / 2) / 150; vy = (yy + 0.5 - 125) / 135
v = np.clip(1.15 - np.sqrt(vx ** 2 + vy ** 2), 0, 1)[..., None]
bg = bg * (1 - 0.85 * v) + C((40, 6, 6)) * 0.85 * v * 0.6
tb = np.clip(1 - np.abs(yy + 0.5 - 276) / 34, 0, 1)[..., None] * np.clip(1.25 - np.abs(xx + 0.5 - W / 2) / 120, 0, 1)[..., None]
bg = bg * (1 - 0.8 * np.clip(tb * 1.6, 0, 1))
# logo with feathered edge
import subprocess
subprocess.run(['python3', '-I', '/home/user/mock/logo3.py', '250', '230'], check=True, capture_output=True)
lgA = np.asarray(Image.open('/home/user/mock/logo3_250x230.png'), np.float32)
LW, LH = lgA.shape[1], lgA.shape[0]
la = lgA[..., :3]; fa = lgA[..., 3:] / 255
from PIL import ImageFilter
_sh = Image.fromarray((fa[..., 0] * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(10))
_shd = np.asarray(_sh, np.float32)[..., None] / 255
X0, Y0 = (W - LW) // 2, 6
red_eyes = gfx.img  # unused
def frame(i, n):
    img = bg.copy()
    sh = 1.0 + 0.06 * np.sin(2 * np.pi * i / n)
    img[Y0:Y0 + LH, X0:X0 + LW] *= (1 - 0.88 * np.clip(_shd * 1.4, 0, 1))
    reg = img[Y0:Y0 + LH, X0:X0 + LW]
    img[Y0:Y0 + LH, X0:X0 + LW] = reg * (1 - fa) + np.clip(la * sh, 0, 255) * fa
    gfx.img = img
    if i % 6 < 4:
        t = "PRESS PLAY"
        x = int(W / 2 - text_w(t, 2) / 2); y = 252
        comp(text_mask(t, x + 1, y + 1, 2, 2), (0, 0, 0))
        m = text_mask(t, x, y, 2, 2)
        comp(m, (255, 210, 80)); add_glow(m, (255, 120, 20), 3, 1.3)
    for t, y, col in (("HIGH SCORE", 280, (90, 220, 255)), ("CBN  2,875,400", 292, (225, 225, 255))):
        x = int(W / 2 - text_w(t) / 2)
        comp(text_mask(t, x + 1, y + 1), (0, 0, 0)); m = text_mask(t, x, y)
        comp(m, col); add_glow(m, col, 1.5, 0.6)
    out = np.clip(330 * np.tanh(gfx.img / 330.0) * 1.08, 0, 255)
    corner = Image.new('L', (W * SS, H * SS), 0)
    ImageDraw.Draw(corner).rounded_rectangle((0, 0, W * SS - 1, H * SS - 1), radius=22 * SS, fill=255)
    out = out * (np.asarray(corner.resize((W, H), Image.BOX), np.float32)[..., None] / 255)
    return Image.fromarray(out.astype(np.uint8))
N = 12
frs = [frame(i, N) for i in range(N)]
frs[0].save('/home/user/mock/title_375x320.png')
frs[0].resize((W * 3, H * 3), Image.BICUBIC).save('/home/user/mock/title_3x.png')
big = [f.resize((W * 3, H * 3), Image.BICUBIC) for f in frs]
pal = big[0].quantize(colors=255, method=Image.MEDIANCUT)
q = [b.quantize(palette=pal, dither=Image.FLOYDSTEINBERG) for b in big]
q[0].save('/home/user/mock/title_anim_3x.gif', save_all=True, append_images=q[1:], duration=170, loop=0)
print('ok')
