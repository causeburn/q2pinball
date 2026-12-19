# Derives tools/table.py (the layer renderer) from the approved mockup script mockups/hell20.py.
import re, sys
s = open(sys.argv[1]).read()
def rep(a, b, n=1):
    global s
    c = s.count(a)
    assert c == n, (c, a[:70])
    s = s.replace(a, b)
rep("import os\n", """import os
NOBALL = os.environ.get('NOBALL', '1') == '1'
NOFLIP = os.environ.get('NOFLIP', '1') == '1'
NOVALS = os.environ.get('NOVALS', '1') == '1'
LAMPS = os.environ.get('LAMPS', 'off')       # off | on | default (the mockup's)
JAW = os.environ.get('JAW', '0') == '1'
OUT = os.environ.get('OUT', '/tmp/layer.npy')
def LV(d): return d if LAMPS == 'default' else LAMPS == 'on'
""")
rep("sys.path.insert(0, '/home/user/mock')", "sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))")
rep("    lamp(x, y - 16, 6.5, col, True)", "    lamp(x, y - 16, 6.5, col, LV(True))")
rep("    lamp(lx_, 156.5, 1.8, (255, 140, 40), k_ < 2)", "    lamp(lx_, 156.5, 1.8, (255, 140, 40), LV(k_ < 2))")
rep("    lamp(x, 118, 3, (255, 200, 60), True)", "    lamp(x, 118, 3, (255, 200, 60), LV(True))")
rep("star(179, 218, False)\nstar(116, 240); star(242, 240, False)", "star(179, 218, LV(False))\nstar(116, 240, LV(True)); star(242, 240, LV(False))")
rep("lamp(90.5, 226, 2, (60, 255, 120), True)", "lamp(90.5, 226, 2, (60, 255, 120), LV(True))")
rep("lamp(2 * CX - 90.5, 226, 2, (255, 60, 60), False)", "lamp(2 * CX - 90.5, 226, 2, (60, 255, 120), LV(False)); small(\"KICK\", 2 * CX - 91, 231, (90, 255, 140), g=0.4)")
rep("flipper(138, 272, 168.5, 258) if FLIP == 'L' else flipper(138, 272, 169, 285)\nflipper(2 * CX - 138, 272, 2 * CX - 168.5, 258) if FLIP == 'R' else flipper(2 * CX - 138, 272, 2 * CX - 169, 285)",
    "if not NOFLIP:\n    flipper(138, 272, 168.5, 258) if FLIP == 'L' else flipper(138, 272, 169, 285)\n    flipper(2 * CX - 138, 272, 2 * CX - 168.5, 258) if FLIP == 'R' else flipper(2 * CX - 138, 272, 2 * CX - 169, 285)")
# plunger cap and spring are drawn by the game
i0 = s.index("cap = mask(lambda d, s: d.rounded_rectangle(s(PL0 + 2, 272"); i1 = s.index("for k in range(3):\n    arrow((PL0 + PL1) / 2")
s = s[:i0] + "if not NOFLIP:\n" + "\n".join("    " + l for l in s[i0:i1].rstrip("\n").split("\n")) + "\n" + s[i1:]
rep("if not LAUGH:\n", "if not LAUGH and not NOBALL:\n")
rep("if not LAUGH: comp(ball", "if not LAUGH and not NOBALL: comp(ball")
rep("if not LAUGH: comp(mask(lambda d, s: d.ellipse(s(BX - BR", "if not LAUGH and not NOBALL: comp(mask(lambda d, s: d.ellipse(s(BX - BR")
# HUD values
rep('hud("104,350", LX + 2, 37, (255, 170, 50), sy=2, g=1.2)', 'if not NOVALS: hud("104,350", LX + 2, 37, (255, 170, 50), sy=2, g=1.2)')
rep("    lit = k < 2\n    lamp(sx_, 85, 3.5, (255, 140, 40), lit)", "    lit = LV(k < 2)\n    lamp(sx_, 85, 3.5, (255, 140, 40), lit)")
rep("    lamp(LX - 10 + k * 10, 236, 2.8, (255, 60, 40), k < 1)", "    lamp(LX - 10 + k * 10, 236, 2.8, (255, 60, 40), LV(k < 1))")
rep('hud("2,875,400", RXc - 2, 36, (220, 220, 255), g=0.6)', 'if not NOVALS: hud("2,875,400", RXc - 2, 36, (220, 220, 255), g=0.6)')
rep("    comp(ring, (255, 140, 30)); add_glow(ring, (255, 100, 20), 3, 1.2)\n    hud(\":24\"", "    if not NOVALS: comp(ring, (255, 140, 30)); add_glow(ring, (255, 100, 20), 3, 1.2)\n    if not NOVALS: hud(\":24\"")
rep('hud("BONUS 2X", RXc, 165, (210, 150, 255), g=0.6)', 'hud("BONUS", RXc - 10, 165, (210, 150, 255), g=0.6)\nif not NOVALS: hud("2X", RXc + 18, 165, (210, 150, 255), g=0.6)')
rep('hud("BALL 3" if LAUGH else "BALL 2", RXc - 2, 256, (90, 220, 255))', 'hud("BALL", RXc - 6, 256, (90, 220, 255))\nif not NOVALS: hud("3" if LAUGH else "2", RXc + 14, 256, (90, 220, 255))')
rep("    if k < (1 if LAUGH else 2):\n        comp(a, silver(bx, 276, 4.5))", "    if (not NOVALS or LAMPS == 'on') and k < (3 if NOVALS else 1 if LAUGH else 2):\n        comp(a, silver(bx, 276, 4.5))")
# the jaw of the dome skull hangs open (lock ready)
rep("# nose cavity\n", """if JAW and not GATE_OPEN:
    comp(poly([(DX - 6.5, DY + 7.8), (DX + 6.5, DY + 7.8), (DX + 5.85, DY + 13.0), (DX + 2.6, DY + 16.25), (DX - 2.6, DY + 16.25), (DX - 5.85, DY + 13.0)]), (30, 6, 8))
    comp(ell(DX, DY + 11.5, 6.2, 4.6), (4, 0, 2)); add_glow(ell(DX, DY + 11.5, 5, 3.5), (255, 60, 20), 3, 0.9)
    comp(poly([(DX - 6.5, DY + 13.8), (DX + 6.5, DY + 13.8), (DX + 5.85, DY + 18.0), (DX + 2.6, DY + 20.25), (DX - 2.6, DY + 20.25), (DX - 5.85, DY + 18.0)]), bone(DX, DY + 16.4, 13) * 0.9)
# nose cavity
""")
# output: the tonemapped float image, uncornered, as .npy
i0 = s.index("out = 330 * np.tanh(gfx.img / 330.0) * 1.08")
s = s[:i0] + """out = 330 * np.tanh(gfx.img / 330.0) * 1.08
out = np.clip(out, 0, 255)
corner = Image.new('L', (W * SS, H * SS), 0)
ImageDraw.Draw(corner).rounded_rectangle((0, 0, W * SS - 1, H * SS - 1), radius=22 * SS, fill=255)
out = out * (np.asarray(corner.resize((W, H), Image.BOX), np.float32)[..., None] / 255)
np.save(OUT, out.astype(np.uint8))
"""
open(sys.argv[2], 'w').write(s)
print('ok')
