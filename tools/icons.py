# The Q2's menu icons (52 and 40 px) and Home's pane (96 px), cut from the logo (build/logo.png).
import os
from PIL import Image
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
B = os.path.join(ROOT, 'build')
logo = Image.open(os.path.join(B, 'logo.png')).convert('RGBA')
bb = logo.getbbox(); logo = logo.crop(bb)
def make(size, path, pad):
    im = Image.new('RGBA', (size, size), (10, 4, 8, 255))
    s = (size - 2 * pad) / max(logo.size)
    l = logo.resize((max(1, int(logo.width * s)), max(1, int(logo.height * s))), Image.LANCZOS)
    im.alpha_composite(l, ((size - l.width) // 2, (size - l.height) // 2))
    im.convert('RGB').save(os.path.join(B, path))
make(52, 'icon.png', 2); make(40, 'icon-40.png', 1); make(96, 'pane.png', 4)
print('icons ok')
