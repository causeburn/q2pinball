# Bakes everything the game shows and plays: build/assets.bin (embedded in the binary),
# build/assets.h (where each piece is), build/music.raw (streamed from the card).
# Needs python3 with numpy + Pillow, and ffmpeg for the sounds.
import os, sys, subprocess, struct
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
B = os.path.join(ROOT, 'build'); os.makedirs(B, exist_ok=True)
W, H = 375, 320

# ---------------------------------------------------------------- table layers
LAYERS = {  # name: env
    'closed': dict(STATE='closed'), 'open': dict(STATE='open'),
    'closed_on': dict(STATE='closed', LAMPS='on'), 'open_on': dict(STATE='open', LAMPS='on'),
    'closed_eye': dict(STATE='closed', EYE='1'), 'open_eye': dict(STATE='open', EYE='1'),
    'jaw': dict(STATE='closed', JAW='1'), 'tagoff': dict(STATE='open', TAG='off'),
    'laugh': dict(STATE='closed', LAUGH='1'), 'pulse': dict(STATE='closed', PULSE='1'),
}
base_env = dict(NOKICK='1', CUPHIT='', CALLOUT='', EYE='0', PULSE='0', LAUGH='0', TAG='on', LAMPS='off', NOBALL='1', NOFLIP='1', NOVALS='1', JAW='0', POPS='', SPARK='-1')
procs = []
for name, e in LAYERS.items():
    out = os.path.join(B, 'L_%s.npy' % name)
    if os.path.exists(out) and os.path.getmtime(out) > os.path.getmtime(os.path.join(HERE, 'table.py')): continue
    env = dict(os.environ, **base_env); env.update(e); env['OUT'] = out
    procs.append(subprocess.Popen(['python3', '-I', os.path.join(HERE, 'table.py')], env=env, cwd=HERE))
    if len(procs) >= 4:
        for p in procs: assert p.wait() == 0
        procs = []
# Heaven's layers: the stairs light one by one, the seraph turns, the harp's strings shake
HF = 10
HL = {'closed': dict(STATE='closed'), 'open': dict(STATE='open'), 'closed_on': dict(STATE='closed', LAMPS='on'), 'open_on': dict(STATE='open', LAMPS='on'),
      'closed_down': dict(STATE='closed', GLASS='0'), 'open_down': dict(STATE='open', GLASS='0'), 'tagoff': dict(STATE='open', TAG='off'),
      'sad': dict(STATE='closed', SAD='1'), 'harp0': dict(STATE='closed', FRH='.1'), 'harp1': dict(STATE='closed', FRH='.6')}
for k in range(1, 14): HL['stair%02d' % k] = dict(STATE='closed', LIT=str(k))
for k in range(1, HF): HL['wheel%02d' % k] = dict(STATE='closed', FRS=str(k / HF)); HL['owheel%02d' % k] = dict(STATE='open', FRS=str(k / HF))
hbase = dict(TAG='on', LAMPS='off', LIT='0', GLASS='1', FRS='0', FRH='-1', SAD='0', GAME='1')
for name, e in HL.items():
    out = os.path.join(B, 'HL_%s.npy' % name)
    if os.path.exists(out) and os.path.getmtime(out) > os.path.getmtime(os.path.join(HERE, 'heaven.py')): continue
    env = dict(os.environ, **hbase); env.update(e); env['OUT'] = out
    procs.append(subprocess.Popen(['python3', '-I', os.path.join(HERE, 'heaven.py')], env=env, cwd=HERE))
    if len(procs) >= 4:
        for p in procs: assert p.wait() == 0
        procs = []
# Canada's layers: water and northern lights that move, the goal light's beam, the falls once CANADA is spelled, and so on
CWF, CBF = 12, 16
CL = {'closed': dict(STATE='closed'), 'open': dict(STATE='open'), 'closed_on': dict(STATE='closed', LAMPS='on'), 'open_on': dict(STATE='open', LAMPS='on'),
      'tagoff': dict(STATE='open', TAG='off'), 'shootoff': dict(STATE='closed', SPELL='1', TAG='off'), 'sorry': dict(STATE='closed', SORRY='1')}
for k in range(1, CWF): CL['move%02d' % k] = dict(STATE='closed', FRA=str(k / CWF), FRW=str(k / CWF))
for k in range(1, CBF): CL['beam%02d' % k] = dict(STATE='open', FRB=str(k / CBF))
for k in range(3): CL['spell%d' % k] = dict(STATE='closed', SPELL='1', ARROW=str(k), TAIL=str(k / 2))
for name, e in CL.items():
    out = os.path.join(B, 'CL_%s.npy' % name)
    if os.path.exists(out) and os.path.getmtime(out) > os.path.getmtime(os.path.join(HERE, 'canada.py')): continue
    env = dict(os.environ); env.update(e); env['OUT'] = out
    procs.append(subprocess.Popen(['python3', '-I', os.path.join(HERE, 'canada.py')], env=env, cwd=HERE))
    if len(procs) >= 4:
        for p in procs: assert p.wait() == 0
        procs = []
# Cyberpunk's layers: one loop of everything that moves (the street, the cube, the mainframe, the lane, the open portal), the hack's
# progress, HACK spelled; 'over' is System Overload's map
YF = 12
YL = {'closed': dict(STATE='closed'), 'open': dict(STATE='open'), 'closed_on': dict(STATE='closed', LAMPS='on'), 'open_on': dict(STATE='open', LAMPS='on'),
      'tagoff': dict(STATE='open', TAG='off'), 'spell': dict(STATE='closed', SPELL='1'), 'shootoff': dict(STATE='closed', SPELL='1', TAG='off'), 'over.map': dict(STATE='closed')}
for k in range(1, YF): YL['move%02d' % k] = dict(STATE='closed', FR=str(k / YF)); YL['omove%02d' % k] = dict(STATE='open', FR=str(k / YF))
for k in range(1, 4): YL['bars%d' % k] = dict(STATE='closed', BARS=str((0, 3, 5, 8)[k]))
for name, e in YL.items():
    out = os.path.join(B, 'YL_%s.npy' % name)
    if os.path.exists(out) and os.path.getmtime(out) > os.path.getmtime(os.path.join(HERE, 'cyber.py')): continue
    env = dict(os.environ); env.update(e); env['OUT'] = out
    procs.append(subprocess.Popen(['python3', '-I', os.path.join(HERE, 'cyber.py')], env=env, cwd=HERE))
    if len(procs) >= 4:
        for p in procs: assert p.wait() == 0
        procs = []
for p in procs: assert p.wait() == 0
for script in ('screens.py', 'sprites.py'):
    subprocess.run(['python3', '-I', os.path.join(HERE, script), B], check=True, cwd=HERE)
L = {n: np.load(os.path.join(B, 'L_%s.npy' % n)) for n in LAYERS}
L.update({'h_' + n: np.load(os.path.join(B, 'HL_%s.npy' % n)) for n in HL})
L.update({'c_' + n: np.load(os.path.join(B, 'CL_%s.npy' % n)) for n in CL})
L.update({'y_' + n: np.load(os.path.join(B, 'YL_%s.npy' % n)) for n in YL})

blob = []          # list of uint32 arrays
off = [0]
def add(words):
    words = np.ascontiguousarray(words, np.uint32).ravel()
    o = off[0]; blob.append(words); off[0] += len(words); return o
def rgb(a): a = a.astype(np.uint32); return (a[..., 0] << 16) | (a[..., 1] << 8) | a[..., 2]
def argb(a): a = a.astype(np.uint32); return (a[..., 3] << 24) | (a[..., 0] << 16) | (a[..., 1] << 8) | a[..., 2]
hdr = ['/* generated by tools/gen_assets.py */', '#ifndef ASSETS_H', '#define ASSETS_H',
       'typedef struct { short x, y, w, h; int off; } pic_t;']
# full screens
full = {'TABLE_CLOSED': L['closed'], 'TABLE_OPEN': L['open'], 'HEAVEN_CLOSED': L['h_closed'], 'HEAVEN_OPEN': L['h_open'],
        'CANADA_CLOSED': L['c_closed'], 'CANADA_OPEN': L['c_open'], 'CYBER_CLOSED': L['y_closed'], 'CYBER_OPEN': L['y_open']}
for n in ('title', 'sel', 'thanks', 'over', 'init'): full[n.upper()] = np.load(os.path.join(B, n + '.npy'))
for n, a in full.items(): hdr.append('#define IMG_%s %d' % (n, add(rgb(a))))
hdr.append('#define MAP_OVERLOAD %d' % add(L['y_over.map']))
# patches: (name, layer, rect x0 y0 x1 y1)
def box(cx, cy, r): return (int(cx - r), int(cy - r), int(cx + r + 1), int(cy + r + 1))
def diff_box(la, lb, region, thr=3):
    """the part of region where two layers differ (a lamp's light, its glow included)"""
    x0, y0, x1, y1 = region
    d = np.abs(L[la][y0:y1, x0:x1].astype(int) - L[lb][y0:y1, x0:x1].astype(int)).max(-1) > thr
    ys, xs = np.nonzero(d)
    if len(xs) == 0: raise SystemExit('no difference for %s in %s' % (la, region))
    return (x0 + int(xs.min()), y0 + int(ys.min()), x0 + int(xs.max()) + 1, y0 + int(ys.max()) + 1)
P = []
for st in ('closed', 'open'):
    S = st.upper(); on = st + '_on'
    lamps = [('CUP3', (127, 40, 166, 82)), ('CUP5', (192, 40, 231, 82))]
    lamps += [('LOCK%d' % k, (int(x - 5), 155, int(x + 6), 168)) for k, x in enumerate((171, 179, 187))]
    lamps += [('LANE%d' % k, box(x, 118, 10)) for k, x in enumerate((154, 204))]
    lamps += [('STAR%d' % k, box(x, y, 14)) for k, (x, y) in enumerate(((179, 208),))]
    lamps += [('KICK%d' % k, box(x, 252, 10)) for k, x in enumerate((90.5, 267.5))]
    lamps += [('HLOCK%d' % k, box(x, 95, 7)) for k, x in enumerate((27, 41, 55))]
    lamps += [('HTILT%d' % k, box(x, 231, 5)) for k, x in enumerate((31, 41, 51))]
    lamps += [('ORB%d' % k, box(x, 282, 6)) for k, x in enumerate((318, 332, 346))]
    for n, reg in lamps:
        P.append(('%s_%s' % (S, n), on, diff_box(on, st, reg)))
P += [('CLOSED_EYE', 'closed_eye', diff_box('closed_eye', 'closed', (140, 92, 219, 172))),
      ('OPEN_EYE', 'open_eye', diff_box('open_eye', 'open', (140, 92, 219, 172))),
      ('JAW', 'jaw', diff_box('jaw', 'closed', (140, 92, 219, 172))),
      ('TAGOFF', 'tagoff', diff_box('tagoff', 'open', (296, 66, 372, 118))),
      ('LAUGH', 'laugh', diff_box('laugh', 'closed', (110, 190, 250, 318))),
      ('PULSE', 'pulse', diff_box('pulse', 'closed', (200, 0, 300, 90)))]
for n, la, r in P: print(n, r)
pics = []
def pic(name, x, y, words2d):
    h, w = words2d.shape
    pics.append((name, x, y, w, h, add(words2d)))
for name, layer, (x0, y0, x1, y1) in P:
    pic('P_' + name, x0, y0, rgb(L[layer][y0:y1, x0:x1]))
# Heaven's patches hold only the pixels that change (the rest is 0 and skipped), so they can overlap
def key(name, la, lb, region, thr=2):
    x0, y0, x1, y1 = diff_box(la, lb, region, thr)
    a, b = L[la][y0:y1, x0:x1], L[lb][y0:y1, x0:x1]
    m = np.abs(a.astype(int) - b.astype(int)).max(-1) > thr
    pic('P_' + name, x0, y0, np.where(m, rgb(a) | 0xff000000, 0).astype(np.uint32))
for st in ('closed', 'open'):
    S_, a, b = 'H' + st.upper(), 'h_%s_on' % st, 'h_' + st
    for k, x in enumerate((168, 179, 190)): key('%s_LOCK%d' % (S_, k), a, b, (x - 5, 158, x + 6, 170))
    for k, x in enumerate((90.5, 267.5)): key('%s_KICK%d' % (S_, k), a, b, (int(x - 8), 243, int(x + 9), 261))
    for k, x in enumerate((27, 41, 55)): key('%s_HLOCK%d' % (S_, k), a, b, (x - 7, 88, x + 7, 102))
    for k, x in enumerate((31, 41, 51)): key('%s_HTILT%d' % (S_, k), a, b, (x - 5, 224, x + 5, 238))
    for k, x in enumerate((318, 332, 346)): key('%s_ORB%d' % (S_, k), a, b, (x - 6, 275, x + 7, 289))
    for k, x in enumerate((150, 179, 208)): key('%s_DOWN%d' % (S_, k), 'h_%s_down' % st, b, (x - 14, 166, x + 14, 208))
for k in range(1, 14): key('STAIR%02d' % k, 'h_stair%02d' % k, 'h_closed', (180, 45, 290, 225))
for k in range(1, HF): key('WHEEL%02d' % k, 'h_wheel%02d' % k, 'h_closed', (130, 76, 228, 172))
for k in range(1, HF): key('OWHEEL%02d' % k, 'h_owheel%02d' % k, 'h_open', (130, 76, 228, 172))
for k in (0, 1): key('HARP%d' % k, 'h_harp%d' % k, 'h_closed', (82, 105, 120, 190))
key('HSAD', 'h_sad', 'h_closed', (120, 225, 240, 319)); key('HTAGOFF', 'h_tagoff', 'h_open', (296, 66, 372, 118))
hdr.append('#define WHEEL_FRAMES %d' % HF)
# Canada's patches (the pucks' places as in canada.py)
PUCKS = ((112, 168), (119, 180), (126, 192), (222, 196), (229, 184), (236, 172))
from PIL import ImageFont
_w = [ImageFont.truetype(os.path.join(HERE, 'fonts', 'BarlowCondensed-ExtraBold.ttf'), 20).getlength(q) for q in 'CANADA']
LET = [round(41 - sum(_w) / 2 + sum(_w[:k])) for k in range(7)]; LET[0] -= 3; LET[6] += 3     # where each letter of SPELL CANADA starts
for st in ('closed', 'open'):
    S_, a, b = 'C' + st.upper(), 'c_%s_on' % st, 'c_' + st
    for k, x in enumerate((90.5, 267.5)): key('%s_KICK%d' % (S_, k), a, b, (int(x - 8), 243, int(x + 9), 261))
    for k, x in enumerate((31, 41, 51)): key('%s_HTILT%d' % (S_, k), a, b, (x - 5, 224, x + 5, 238))
    for k, x in enumerate((318, 332, 346)): key('%s_ORB%d' % (S_, k), a, b, (x - 6, 275, x + 7, 289))
    for k, (x, y) in enumerate(PUCKS): key('%s_PUCK%d' % (S_, k), a, b, (x - 13, y - 6 if k in (1, 2, 3, 4) else y - 13, x + 14, y + 14 if k in (2, 3) else y + 6))
    ys = (92, 116)
    for k in range(6): key('%s_LET%d' % (S_, k), a, b, (LET[k], ys[0], LET[k + 1], ys[1]))
for k in range(1, CWF):
    key('WATER%02d' % k, 'c_move%02d' % k, 'c_closed', (84, 36, 142, 134)); key('LIGHTS%02d' % k, 'c_move%02d' % k, 'c_closed', (142, 0, 292, 134))
    key('LIGHTL%02d' % k, 'c_move%02d' % k, 'c_closed', (84, 0, 142, 36))
for k in range(1, CBF): key('BEAM%02d' % k, 'c_beam%02d' % k, 'c_open', (84, 0, 290, 110))
for k in range(3):
    key('ARROW%d' % k, 'c_spell%d' % k, 'c_closed', (84, 100, 142, 160))
    if k: key('TAIL%d' % k, 'c_spell%d' % k, 'c_closed', (236, 118, 277, 176))
key('SHOOT', 'c_spell0', 'c_closed', (0, 64, 81, 122)); key('SHOOTOFF', 'c_shootoff', 'c_closed', (0, 64, 81, 122))
key('SORRY', 'c_sorry', 'c_closed', (120, 190, 277, 319)); key('CTAGOFF', 'c_tagoff', 'c_open', (296, 66, 372, 118))
hdr.append('#define WATER_FRAMES %d\n#define BEAM_FRAMES %d' % (CWF, CBF))
# Cyberpunk's patches (the keys' places as in cyber.py)
KEYS = ((216, 155), (228, 161), (260, 161), (271, 155))
_w = [ImageFont.truetype(os.path.join(HERE, 'fonts', 'BarlowCondensed-ExtraBold.ttf'), 22).getlength(q) for q in 'HACK']
LET = [round(41 - (sum(_w) + 9) / 2 + sum(_w[:k]) + 3 * k - 1.5) for k in range(5)]; LET[0] -= 3; LET[4] += 3
for st in ('closed', 'open'):
    S_, a, b = 'Y' + st.upper(), 'y_%s_on' % st, 'y_' + st
    for k, x in enumerate((90.5, 267.5)): key('%s_KICK%d' % (S_, k), a, b, (int(x - 6), 243, int(x + 7), 261))
    for k, x in enumerate((31, 41, 51)): key('%s_HTILT%d' % (S_, k), a, b, (x - 5, 224, x + 5, 238))
    for k, x in enumerate((318, 332, 346)): key('%s_ORB%d' % (S_, k), a, b, (x - 6, 275, x + 7, 289))
    for k in range(4): key('%s_LET%d' % (S_, k), a, b, (LET[k], 90, LET[k + 1], 114))
    key('%s_SHOOT' % S_, 'y_spell', b, (3, 66, 80, 119)); key('%s_SHOOTOFF' % S_, 'y_shootoff', b, (3, 66, 80, 119))
for k, (x, y) in enumerate(KEYS): key('KEY%d' % k, 'y_closed_on', 'y_closed', ((203, 222, 247, 266)[k], y - 11, (222, 241, 266, 277)[k], y + 12))
key('SLOT', 'y_spell', 'y_closed', (222, 114, 268, 152))
for k in range(1, 4): key('BARS%d' % k, 'y_bars%d' % k, 'y_closed', (222, 112, 268, 124))
for k in range(1, YF):
    m = 'y_move%02d' % k
    key('STREET%02d' % k, m, 'y_closed', (84, 222, 277, 320)); key('CUBE%02d' % k, m, 'y_closed', (134, 184, 170, 222))
    key('SCREEN%02d' % k, m, 'y_closed', (222, 94, 268, 132)); key('PORTAL%02d' % k, 'y_o' + m[2:], 'y_open', (98, 18, 158, 80))
for k in range(1, 4): key('LANE%02d' % k, 'y_move%02d' % k, 'y_closed', (278, 64, 294, 236))
key('YTAGOFF', 'y_tagoff', 'y_open', (296, 66, 372, 118))
hdr.append('#define CYBER_FRAMES %d' % YF)
# sprites
S = np.load(os.path.join(B, 'sprites.npz'))
nf = int(S['flip_meta'][0])
for side in (0, 1):
    for k in range(nf):
        n = 'flip%d_%02d' % (side, k); x, y = S[n + '_xy']; pic('S_FLIP%d_%02d' % (side, k), int(x), int(y), argb(S[n]))
x, y = S['ball_xy']; pic('S_BALL', int(x), int(y), argb(S['ball']))
x, y = S['pcap_xy']; pic('S_PCAP', int(x), int(y), argb(S['pcap']))
for side in (0, 1):
    for k in range(nf):
        n = 'hflip%d_%02d' % (side, k); x, y = S[n + '_xy']; pic('S_HFLIP%d_%02d' % (side, k), int(x), int(y), argb(S[n]))
for n in ('hpcap', 'iris'): x, y = S[n + '_xy']; pic('S_' + n.upper(), int(x), int(y), argb(S[n]))
for side in (0, 1):
    for k in range(nf):
        n = 'cflip%d_%02d' % (side, k); x, y = S[n + '_xy']; pic('S_CFLIP%d_%02d' % (side, k), int(x), int(y), argb(S[n]))
for n in ['cgrey0', 'cgrey1', 'cpcap', 'goalie', 'netframe'] + ['resurf%02d' % k for k in range(16)] + ['loonie%02d' % k for k in range(12)] + \
         ['barrel%d' % k for k in range(5)] + ['hat%02d' % k for k in range(18)] + ['banner%d' % k for k in range(3)]:
    x, y = S[n + '_xy']; pic('S_' + n.upper(), int(x), int(y), argb(S[n]))
for side in (0, 1):
    for k in range(nf):
        n = 'yflip%d_%02d' % (side, k); x, y = S[n + '_xy']; pic('S_YFLIP%d_%02d' % (side, k), int(x), int(y), argb(S[n]))
for n in ['ypcap', 'girl', 'lost', 'yball'] + ['ramp%d' % k for k in range(6)] + ['ybanner%d' % k for k in range(4)]:
    x, y = S[n + '_xy']; pic('S_' + n.upper(), int(x), int(y), argb(S[n]))
for n in ('drop_up', 'drop_dn'): x, y = S[n + '_xy']; pic('S_' + n.upper(), int(x), int(y), argb(S[n]))
cards = np.load(os.path.join(B, 'cards.npz'))   # the board select's: dim (0) and lit (1) for each board
for n in ('card00', 'card01', 'card10', 'card11', 'card20', 'card21', 'card30', 'card31'): x, y = cards[n + '_xy']; pic('S_' + n.upper(), int(x), int(y), argb(cards[n]))
nk = int(S['kick_meta'][0])
for k in range(nk):
    n = 'kick%02d' % k; x, y = S[n + '_xy']; pic('S_KICK%02d' % k, int(x), int(y), argb(S[n]))
hdr.append('#define KICK_FRAMES %d' % nk)
for k in range(31):
    n = 'ring%02d' % k; x, y = S[n + '_xy']; pic('S_RING%02d' % k, int(x), int(y), argb(S[n]))
hdr.append('#define FLIP_FRAMES %d' % nf)
hdr.append('#define FLIP_A_UP %.6ff' % (S['flip_meta'][1] / 1e6))
hdr.append('#define FLIP_A_DN %.6ff' % (S['flip_meta'][2] / 1e6))
hdr.append('#define FLIP_LEN %.3ff' % (S['flip_meta'][3] / 1000))
hdr.append('enum {')
for i, p in enumerate(pics): hdr.append('    %s = %d,' % (p[0], i))
hdr.append('    PIC_COUNT };')
hdr.append('static const pic_t PICS[PIC_COUNT] = {')
for p in pics: hdr.append('    { %d, %d, %d, %d, %d },' % p[1:])
hdr.append('};')
# glyphs: per style, the 95 printable characters (w = 0: none)
styles = S['styles']
hdr.append('#define STYLES %d' % len(styles))
hdr.append('typedef struct { signed char ox, oy; unsigned char w, h, adv; int off; } glyph_t;')
hdr.append('static const unsigned char STYLE_S[STYLES][2] = { %s };' % ', '.join('{ %d, %d }' % tuple(s) for s in styles))
hdr.append('static const glyph_t GLYPHS[STYLES][95] = {')
for si in range(len(styles)):
    row = []
    for c in range(32, 127):
        n = 'g%02d_%03d' % (si, c)
        if n in S.files:
            g = S[n]; ox, oy, cw = S[n + '_xy']
            row.append('{ %d, %d, %d, %d, %d, %d }' % (ox, oy, g.shape[1], g.shape[0], cw, add(argb(g))))
        else:
            row.append('{ 0, 0, 0, 0, %d, 0 }' % (4 * styles[si][0]))
    hdr.append('  { ' + ', '.join(row) + ' },')
hdr.append('};')

# ---------------------------------------------------------------- sounds (24 kHz mono s16; music stereo, on the card)
SND = os.path.join(ROOT, 'sounds')
SOUNDS = ['soul.mp3', 'FlipperUp2.wav', 'FlipperUp5.wav', 'Plunger1.wav', 'Plunger2.wav', 'Bumper4.wav', 'Bumper7.wav',
          'Bumper8.wav', 'BallCollision3.wav', 'BallRoll3.wav', 'Drain1.wav', 'Drain7.wav', 'Gate3.wav',
          'KickHoleIn.wav', 'KickHoleEject.wav', 'Kickback.wav', 'SkullHit.wav', 'SkullJawDrop.wav', 'BallLock.wav',
          'MultiballStart.wav', 'Jackpot.wav', 'Rollover.wav', 'StarRollover.wav', 'SpecialTarget.wav', 'CupCapture.wav',
          'ExtraBall.wav', 'DoorClang.wav', 'GateEnter.wav', 'BallSave.wav', 'BonusTick.wav', 'TiltWarning.wav', 'Tilt.wav',
          'GameOver.wav', 'laugh1.mp3', 'esmile.mp3',
          'heaven/intro.mp3', 'heaven/bell.mp3', 'heaven/ding.mp3', 'heaven/harpstring.mp3',
          'canada/intro.m4a', 'canada/multiball.m4a', 'canada/missed.m4a', 'canada/goal.mp3', 'canada/OCanada.wav',
          'cyber/intro.wav', 'cyber/overload.wav', 'cyber/granted.wav', 'cyber/denied.wav']
def pcm(path, ch):
    r = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-ac', str(ch), '-ar', '24000', '-f', 's16le', '-'], check=True, capture_output=True)
    return r.stdout
def trim(d):
    """cut the silence off both ends, with a short fade out"""
    a = np.frombuffer(d, np.int16).astype(np.float32); on = np.nonzero(np.abs(a) > 330)[0]
    a = a[max(0, on[0] - 48):on[-1] + 1200].copy(); n = min(1200, len(a)); a[-n:] *= np.linspace(1, 0, n)
    return a.astype('<i2').tobytes()
hdr.append('enum {')
sinfo = []
for f in SOUNDS:
    d = pcm(os.path.join(SND, f), 1)
    if f.startswith(('heaven/', 'canada/', 'cyber/')): d = trim(d)
    if f == 'heaven/intro.mp3': d = np.clip(np.frombuffer(d, np.int16) * 1.7, -32767, 32767).astype('<i2').tobytes()  # as loud as soul.mp3
    if len(d) % 4: d += b'\0' * (4 - len(d) % 4)
    o = add(np.frombuffer(d, np.uint32))
    n = 'SND_' + os.path.splitext(f)[0].upper().replace('/', '_')
    hdr.append('    %s,' % n); sinfo.append((o, len(d) // 2))
hdr.append('    SND_COUNT };')
hdr.append('static const struct { int off, len; } SOUNDS[SND_COUNT] = { %s };' % ', '.join('{ %d, %d }' % s for s in sinfo))
mus = os.path.join(B, 'music.raw')
if not os.path.exists(mus) or os.path.getmtime(mus) < os.path.getmtime(os.path.join(SND, 'background.mp3')):
    open(mus, 'wb').write(pcm(os.path.join(SND, 'background.mp3'), 2))
# Heaven's music: as loud as Hell's, its end blended over its start so the loop doesn't show
a = np.frombuffer(pcm(os.path.join(SND, 'heaven', 'background.mp3'), 2), np.int16).reshape(-1, 2).astype(np.float32)
hell = np.fromfile(mus, np.int16).astype(np.float32)
lvl = np.sqrt((a[:len(a) // 2400 * 2400].reshape(-1, 2400, 2) ** 2).mean((1, 2))); a = a[:(np.nonzero(lvl > lvl.mean() * .5)[0][-1] + 1) * 2400]
n = 24000; f = np.linspace(0, 1, n)[:, None]
a[:n] = a[:n] * np.sqrt(f) + a[-n:] * np.sqrt(1 - f); a = a[:-n]
a *= np.sqrt((hell ** 2).mean() / (a ** 2).mean())
a = 30000 * np.tanh(a / 30000)
a.astype('<i2').tofile(os.path.join(B, 'music2.raw')); print('heaven music: %.1f s' % (len(a) / 24000))
# Canada's music: as loud as Hell's, cut to 264 beats so it starts over on the beat; what rings past the cut plays over the start
a = np.frombuffer(pcm(os.path.join(SND, 'canada', 'background.mp3'), 2), np.int16).reshape(-1, 2).astype(np.float32)
n = round(264 * .49195 * 24000); tail = a[n:]; a = a[:n].copy(); a[:len(tail)] += tail
a *= np.sqrt((hell ** 2).mean() / (a ** 2).mean())
a = 30000 * np.tanh(a / 30000)
a.astype('<i2').tofile(os.path.join(B, 'music3.raw')); print('canada music: %.1f s' % (len(a) / 24000))
# Cyberpunk's music: as loud as Hell's, its first 24 bars, looped on the beat; the last 6 ms fade into the first
a = np.frombuffer(pcm(os.path.join(SND, 'cyber', 'background.mp3'), 2), np.int16).reshape(-1, 2).astype(np.float32)
s0, n, x = 288, 1355294, 144; o = a[s0:s0 + n].copy(); f = np.linspace(0, 1, x)[:, None]
o[:x] = o[:x] * f + a[s0 + n:s0 + n + x] * (1 - f)
o *= np.sqrt((hell ** 2).mean() / (o ** 2).mean())
o = 30000 * np.tanh(o / 30000)
o.astype('<i2').tofile(os.path.join(B, 'music4.raw')); print('cyberpunk music: %.1f s' % (len(o) / 24000))
hdr.append('#define ASSET_WORDS %d' % off[0])
hdr.append('#endif')
open(os.path.join(B, 'assets.bin'), 'wb').write(b''.join(a.astype('<u4').tobytes() for a in blob))
open(os.path.join(B, 'assets.h'), 'w').write('\n'.join(hdr) + '\n')
print('assets: %.1f MB, %d pictures' % (off[0] * 4 / 1e6, len(pics)))
