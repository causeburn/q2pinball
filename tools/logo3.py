# Q2 PINBALL logo v3: brushed-silver italic wordmark, glossy orange swoosh, chrome ball (after user's reference)
import math, sys, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

S = 4
OW = int(sys.argv[1]) if len(sys.argv) > 1 else 250
OH = int(sys.argv[2]) if len(sys.argv) > 2 else 230
W, H = OW * S, OH * S
u = S * OW / 250.0
F32 = lambda a: np.asarray(a, np.float32)
def blur(m, r): return F32(Image.fromarray(np.clip(m * 255, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(r))) / 255
def ero(m, r): return F32(Image.fromarray((np.clip(m, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(int(r) * 2 + 1))) / 255
def dil(m, r): return F32(Image.fromarray((np.clip(m, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(int(r) * 2 + 1))) / 255
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
img = np.zeros((H, W, 3), np.float32); alpha = np.zeros((H, W), np.float32)
def comp(a, col):
    global img, alpha
    col = np.asarray(col, np.float32)
    img = img * (1 - a[..., None]) + col * a[..., None]
    alpha = alpha + (1 - alpha) * a
def shade_shadow(a, dx, dy, r, k):
    global img, alpha
    b = np.roll(np.roll(blur(a, r), int(dy), 0), int(dx), 1) * k
    img = img * (1 - b[..., None]); alpha = alpha + (1 - alpha) * b
def glow(a, col, r, k):
    global img, alpha
    b = blur(a, r) * k
    img = img + b[..., None] * np.asarray(col, np.float32); alpha = np.clip(alpha + b, 0, 1)

def text_mask(txt, font, size, cx, top, maxw, track=0, squash=1.0):
    f = ImageFont.truetype(font, int(size))
    im = Image.new('L', (int(size * len(txt) * 1.2 + size), int(size * 1.8)), 0); d = ImageDraw.Draw(im)
    x = size * 0.3
    for c in txt:
        d.text((x, size * 0.2), c, font=f, fill=255)
        x += f.getlength(c) + track
    im = im.crop(im.getbbox())
    sh = 0.22
    im = im.transform((int(im.width + im.height * sh), im.height), Image.AFFINE, (1, sh, -im.height * sh, 0, 1, 0), Image.BICUBIC)
    im = im.crop(im.getbbox())
    im = im.resize((im.width, int(im.height * squash)), Image.LANCZOS)
    if im.width > maxw: im = im.resize((int(maxw), int(im.height * maxw / im.width)), Image.LANCZOS)
    m = np.zeros((H, W), np.float32); x0 = int(cx - im.width / 2); y0 = int(top)
    m[y0:y0 + im.height, x0:x0 + im.width] = F32(im) / 255
    return m, (x0, y0, x0 + im.width, y0 + im.height)

def rot_ell(cx, cy, rx, ry, ang):
    a = math.radians(ang); c, s = math.cos(a), math.sin(a)
    X = (xx - cx) * c + (yy - cy) * s; Y = -(xx - cx) * s + (yy - cy) * c
    r = np.sqrt((X / rx) ** 2 + (Y / ry) ** 2)
    return np.clip((1 - r) * min(rx, ry) / 1.0 + 0.5, 0, 1)

def bevel_light(m, r, lx=-0.55, ly=-0.85):
    b = blur(m, r); gy, gx = np.gradient(b)
    return -(gx * lx + gy * ly) * r * 2.2

rng = np.random.default_rng(5)
# brushed metal streaks
streak = rng.normal(0, 1, (H, W // 8 + 2)).astype(np.float32)
streak = F32(Image.fromarray(((streak * 30 + 128).clip(0, 255)).astype(np.uint8)).resize((W, H), Image.BICUBIC)) / 255 - 0.5
streak = blur(streak + 0.5, 0.6) - 0.5

def brushed_silver(m, top, bot):
    t = np.clip((yy - top) / max(1, bot - top), 0, 1)
    base = np.interp(t, [0, 0.12, 0.5, 0.56, 0.85, 1], [252, 240, 214, 196, 178, 158])
    base = base + streak * 22
    sheen = 18 * np.exp(-(((xx * 0.55 + yy) - (top + (bot - top) * 0.2 + W * 0.28)) / (40 * u)) ** 2)
    v = base + sheen + np.clip(bevel_light(m, 2.2 * u), -1, 1) * 70
    v = v[..., None] * np.array([0.985, 0.99, 1.0], np.float32)
    rim = (m - ero(m, 0.9 * u)) * (1 - np.clip((yy - top) / max(1, bot - top), 0, 1))
    return np.clip(v + rim[..., None] * 40, 0, 255)

# ---- layout (logo units, 250 wide)
Q, P = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fonts', 'Orbitron900.ttf'), os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fonts', 'Orbitron900.ttf')
q2, qb = text_mask("Q2", Q, 200 * u, 124 * u, 50 * u, 170 * u, track=6 * u, squash=0.95)
print("q2", [v / u for v in qb])
# Q tail: a slanted bar through the bottom-right of the Q's ring
_t = Image.new('L', (W, H), 0)
ImageDraw.Draw(_t).polygon([(p[0] * u, p[1] * u) for p in [(93, 99), (106, 99), (131, 118), (116, 118)]], fill=255)
_t = F32(_t) / 255
_gap = dil(_t, 2.2 * u) - _t
q2 = np.clip(np.maximum(q2 * (1 - _gap), _t), 0, 1)
qb = (qb[0], qb[1], qb[2], max(qb[3], int(118 * u)))
pin, pb = text_mask("PINBALL", P, 70 * u, 122 * u, qb[3] + 7 * u, 206 * u, track=3 * u, squash=1.0)
print("pin", [v / u for v in pb])

# ---- swoosh: crescent between two rotated ellipses
cx, cy = 126 * u, 116 * u
outer = rot_ell(cx, cy, 124 * u, 98 * u, -36)
inner = rot_ell(cx + 2 * u, cy - 2 * u, 118 * u, 92 * u, 20)
sw = np.clip(outer - inner, 0, 1)
# cut the gap on the right where the ball sits and open the left side a little
sw *= np.clip((np.hypot(xx - 188 * u, yy - 192 * u) - 30 * u) / (6 * u), 0, 1)
sw *= np.clip(((xx - 8 * u) * 0.8 + (yy - 104 * u) * 0.0 + 80 * u) / (6 * u), 0, 1) * 0 + 1
glow(sw, (255, 110, 10), 5 * u, 0.25)
t = np.clip(yy / H, 0, 1)[..., None]
orange = np.array([255, 148, 28], np.float32) * (1 - t * 0.25) + np.array([0, 0, 0], np.float32)
bl = np.clip(bevel_light(sw, 2.5 * u), -1, 1)[..., None]
swc = orange + bl * np.where(bl > 0, np.array([40, 95, 150], np.float32), np.array([110, 70, 20], np.float32))
inner_edge = (sw - ero(sw, 1.2 * u))
comp(sw, np.clip(swc, 0, 255))
comp(inner_edge * 0.35 * np.clip(-np.gradient(blur(sw, 2 * u))[0] * 40 * u, 0, 1), (255, 235, 190))

# ---- wordmark
for m, (x0, y0, x1, y1) in ((q2, qb), (pin, pb)):
    shade_shadow(dil(m, 1.2 * u), 2 * u, 4 * u, 4 * u, 0.85)
    comp(dil(m, 0.9 * u), (38, 40, 46))
    comp(m, brushed_silver(m, y0, y1))

# ---- chrome ball
bx, by, br = 190 * u, 192 * u, 25 * u
dxn = (xx - bx) / br; dyn = (yy - by) / br
rr = np.sqrt(dxn ** 2 + dyn ** 2)
ballm = np.clip((1 - rr) * br + 0.5, 0, 1)
shade_shadow(ballm, 2 * u, 4 * u, 4 * u, 0.7)
dz = np.sqrt(np.clip(1 - rr ** 2, 0, 1))
# reflection vector of a view straight on: (2*dz*n) - v -> use normal components
ry_ = dyn
env = np.interp(ry_, [-1, -0.4, -0.08, 0.06, 0.5, 1], [240, 215, 165, 95, 125, 80])
env = env + 18 * np.cos(dxn * 3.0)
win = np.exp(-(((dxn + 0.35) / 0.22) ** 2 + ((dyn + 0.42) / 0.15) ** 2))
env = env + 70 * win
env = env * (0.7 + 0.3 * dz) + 60 * np.clip(rr - 0.75, 0, 1) / 0.25
col = np.stack([env, env, env * 1.04], -1)
orr = np.exp(-(((dxn + 0.7) / 0.25) ** 2 + ((dyn - 0.35) / 0.3) ** 2))
col = col + orr[..., None] * np.array([150, 70, 0], np.float32)
spec = np.exp(-(((dxn + 0.38) / 0.08) ** 2 + ((dyn + 0.44) / 0.06) ** 2))
col = col + spec[..., None] * 255
col = F32(Image.fromarray(np.clip(col, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(2.0 * u)))
comp(ballm, np.clip(col, 0, 255))
ring = np.clip(1 - np.abs(rr - 1) * br / (1.0 * u), 0, 1) * ballm
comp(ring * 0.6, (235, 235, 240))

rgba = np.dstack([np.clip(img, 0, 255), np.clip(alpha, 0, 1) * 255]).astype(np.uint8)
im = Image.fromarray(rgba, 'RGBA')
pass
im.resize((OW, OH), Image.LANCZOS).save(os.environ.get('LOGO_OUT', '/tmp/logo3.png'))
print('ok')
