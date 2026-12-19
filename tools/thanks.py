import os
os.environ['STATE'] = 'open'
src = open('/home/user/mock/hell20.py').read()
src = src[:src.index('skull_wall(0, TL - 2, 1)')]
exec(src)
from PIL import ImageFilter, ImageEnhance
F = gfx.FONT
F['Y'] = ['10001','10001','01010','00100','00100','00100','00100']
F['M'] = ['10001','11011','10101','10101','10001','10001','10001']
F['W'] = ['10001','10001','10001','10101','10101','11011','10001']
F['!'] = ['00100','00100','00100','00100','00100','00000','00100']
F['?'] = ['01110','10001','00001','00110','00100','00000','00100']
F['J'] = ['00111','00010','00010','00010','00010','10010','01100']
TL, TR = -1000, 2000
for k in range(5): skull_wall(k * 75, k * 75 + 74, 11 + k)
bg = gfx.img * 0.45
# portal light pouring from behind the logo
vx = (xx + 0.5 - W / 2) / 170; vy = (yy + 0.5 - 100) / 150
rr = np.sqrt(vx ** 2 + vy ** 2)
glow = np.clip(1 - rr, 0, 1)[..., None] ** 1.6
tb = np.clip(1 - np.abs(yy + 0.5 - 222) / 70, 0, 1)[..., None] * np.clip(1.3 - np.abs(xx + 0.5 - W / 2) / 130, 0, 1)[..., None]
bg = bg * (1 - 0.85 * np.clip(tb * 1.5, 0, 1))
def txt(t, y, col, sx=1, sy=1, g=0.8, a=1.0):
    x = int(W / 2 - text_w(t, sx) / 2)
    comp(text_mask(t, x + 1, y + 1, sx, sy) * a, (0, 0, 0))
    m = text_mask(t, x, y, sx, sy) * a
    comp(m, col); add_glow(m, col, 2, g * a)
_sk = Image.open('/home/user/mock/ref_in/skull.jpg').convert('L')
_sk = _sk.crop(Image.eval(_sk, lambda v: 255 if v > 128 else 0).getbbox())
SKH = 104
_sk = _sk.resize((int(_sk.width * SKH / _sk.height), SKH), Image.LANCZOS)
SKA = np.asarray(_sk, np.float32) / 255
from PIL import ImageDraw as _ID
_fl = Image.eval(_sk, lambda v: 255 if v > 100 else 0).convert('L')
_fl = Image.fromarray(np.pad(np.asarray(_fl), 12)).filter(ImageFilter.MaxFilter(15)).filter(ImageFilter.MinFilter(15)).copy()
_ID.floodfill(_fl, (0, 0), 128)
SKF = (np.asarray(_fl)[12:-12, 12:-12] != 128).astype(np.float32)   # skull silhouette with holes filled
def skull(cx, cy, ph):
    # user's grinning skull, as a lit bone-white shape (static, no pulsing)
    h, w = SKA.shape
    x0, y0 = int(cx - w / 2), int(cy - h / 2)
    a = np.zeros((H, W), np.float32); a[y0:y0 + h, x0:x0 + w] = SKA
    a = a[..., None]
    shadow_ = np.roll(np.roll(np.maximum(a, 0), 4, 0), 3, 1)
    comp(np.asarray(Image.fromarray((shadow_[..., 0] * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(3)), np.float32)[..., None] / 255 * 0.7, (0, 0, 0))
    f_ = np.zeros((H, W), np.float32); f_[y0:y0 + h, x0:x0 + w] = SKF
    comp(f_[..., None], (8, 4, 6))
    comp(a, sphere_shade(cx - 14, cy - 22, 95, (232, 226, 212), (255, 255, 250)))

def frame(i, n):
    ph = 0.5 - 0.5 * np.cos(2 * np.pi * i / n)
    img = bg + glow * (C((255, 120, 30)) * 0.45)
    gfx.img = img
    skull(W / 2, 100, ph)
    txt("THANKS FOR PLAYING!", 22, (255, 215, 90), 2, 2, 1.2)
    txt("YOU ESCAPED THE INFERNO", 168, (255, 120, 70), g=0.6)
    txt("WANT TO MAKE A BOARD OR", 188, (225, 225, 240))
    txt("SEE SOMETHING CHANGED?", 200, (225, 225, 240))
    txt("ADD YOUR COMMENTS TO THE", 212, (225, 225, 240))
    txt("CAUSEBURN GITHUB!", 224, (90, 220, 255), g=1.0)
    txt("MORE BOARDS COMING!", 246, (255, 60, 40), 1, 2, 1.3, 0.55 + 0.45 * ph)
    txt("FINAL SCORE 104,350", 280, (200, 200, 220), g=0.4)
    out = np.clip(330 * np.tanh(gfx.img / 330.0) * 1.08, 0, 255)
    corner = Image.new('L', (W * SS, H * SS), 0)
    ImageDraw.Draw(corner).rounded_rectangle((0, 0, W * SS - 1, H * SS - 1), radius=22 * SS, fill=255)
    out = out * (np.asarray(corner.resize((W, H), Image.BOX), np.float32)[..., None] / 255)
    return Image.fromarray(out.astype(np.uint8))
N = 12
frs = [frame(i, N) for i in range(N)]
frs[6].save('/home/user/mock/thanks_375x320.png')
frs[6].resize((W * 3, H * 3), Image.BICUBIC).save('/home/user/mock/thanks_3x.png')
big = [f.resize((W * 3, H * 3), Image.BICUBIC) for f in frs]
pal = big[6].quantize(colors=255, method=Image.MEDIANCUT)
q = [b.quantize(palette=pal, dither=Image.FLOYDSTEINBERG) for b in big]
q[0].save('/home/user/mock/thanks_anim_3x.gif', save_all=True, append_images=q[1:], duration=170, loop=0)
print('ok')
