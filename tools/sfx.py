# Original synthesized pinball SFX (no third-party samples). 22,050 Hz mono 16-bit.
import numpy as np, wave
SR = 22050
rng = np.random.default_rng(1)
def t(d): return np.arange(int(SR * d)) / SR
def env(n, a=0.002, d=0.2):
    x = np.arange(n) / SR
    return np.minimum(1, x / a) * np.exp(-x / d)
def tone(f, d, dec, wav='sine'):
    x = t(d); ph = 2 * np.pi * np.cumsum(np.broadcast_to(f, x.shape) if np.ndim(f) else np.full(x.shape, f)) / SR
    s = np.sin(ph) if wav == 'sine' else np.sign(np.sin(ph)) * 0.6 if wav == 'sq' else 2 * (ph / (2 * np.pi) % 1) - 1
    return s * env(len(x), 0.002, dec)
def noise(d, dec, lp=0.3):
    n = rng.normal(0, 1, int(SR * d))
    out = np.zeros_like(n); y = 0
    for i, v in enumerate(n): y += lp * (v - y); out[i] = y
    return out * env(len(n), 0.001, dec) / (np.abs(out).max() + 1e-9)
def thunk(d=0.15, f=90):
    return tone(np.linspace(f * 1.8, f, int(SR * d)), d, d / 3) * 0.9 + noise(d, 0.02, 0.5) * 0.4
def mix(*parts):
    n = max(len(p) for p in parts); o = np.zeros(n)
    for p in parts: o[:len(p)] += p
    return o
def at(s, sec):
    return np.concatenate([np.zeros(int(SR * sec)), s])
def save(name, s, gain=0.8):
    s = s / (np.abs(s).max() + 1e-9) * gain
    with wave.open('/mnt/project-files/audio/synth/' + name, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((s * 32767).astype('<i2').tobytes())
def chime(fs, step, dec=0.25, wav='sine'):
    return mix(*[at(tone(f, dec * 3, dec, wav) * 0.6 + tone(f * 2, dec * 3, dec / 2, wav) * 0.25, i * step) for i, f in enumerate(fs)])

save('KickHoleIn.wav', mix(thunk(0.2, 70), at(noise(0.25, 0.08, 0.15) * 0.5, 0.03)))
save('KickHoleEject.wav', mix(noise(0.08, 0.015, 0.6), thunk(0.18, 110)))
save('Kickback.wav', mix(noise(0.1, 0.02, 0.7) * 0.8, thunk(0.25, 60), at(tone(np.linspace(300, 900, int(SR * .15)), .15, .05, 'saw') * .3, .01)))
save('SkullHit.wav', mix(thunk(0.12, 150), tone(np.linspace(420, 380, int(SR * .3)), .3, .07) * .5, noise(.05, .01, .8) * .3))
save('SkullJawDrop.wav', mix(*[at(thunk(.08, 120 - k * 10) * .6, k * .05) for k in range(5)], at(tone(np.linspace(200, 80, int(SR * .4)), .4, .15, 'saw') * .4, .05)))
save('BallLock.wav', mix(thunk(.2, 80), at(chime([392, 494, 587], .07, .2), .12)))
save('MultiballStart.wav', mix(chime([262, 330, 392, 523, 659, 784, 1047], .07, .25, 'sq') * .6, at(noise(.6, .3, .2) * .3, .45)))
save('Jackpot.wav', mix(chime([523, 659, 784, 1047, 784, 1047, 1319], .06, .3, 'sq') * .6, at(tone(1047, 1.0, .35) * .5, .42)))
save('Rollover.wav', mix(noise(.03, .008, .9) * .4, tone(1760, .12, .04) * .6))
save('StarRollover.wav', mix(noise(.03, .008, .9) * .4, chime([1568, 2093], .04, .06)))
save('SpecialTarget.wav', mix(thunk(.1, 140) * .7, at(chime([880, 1175, 1568], .05, .12), .02)))
save('CupCapture.wav', mix(thunk(.18, 90), at(noise(.3, .1, .2) * .3, .02), at(chime([659, 988], .08, .15), .15)))
save('ExtraBall.wav', mix(chime([523, 659, 784, 1047], .1, .3, 'sq') * .5, at(tone(1047, 1.2, .5) * .5, .4), at(tone(1319, 1.2, .5) * .35, .4)))
save('DoorClang.wav', mix(*[tone(f, .9, .25) * a for f, a in ((187, .6), (412, .5), (733, .35), (1190, .25), (1702, .15))], noise(.06, .015, .7) * .5))
save('GateEnter.wav', mix(tone(np.linspace(150, 1400, int(SR * 1.2)), 1.2, .9, 'saw') * .3, noise(1.2, .9, .05) * .5, at(chime([523, 784, 1047, 1568], .12, .4), .8)))
save('BallSave.wav', chime([784, 988, 1175], .08, .15))
save('BonusTick.wav', tone(1320, .06, .02, 'sq') * .6)
save('TiltWarning.wav', mix(tone(220, .25, .12, 'sq') * .5, at(tone(220, .25, .12, 'sq') * .5, .3)))
save('Tilt.wav', mix(tone(110, 1.0, .5, 'sq') * .6, tone(116, 1.0, .5, 'sq') * .4))
save('GameOver.wav', chime([392, 330, 262, 196], .28, .5, 'sq') * .6)
# the first four notes of O Canada (Calixa Lavallee, 1880: public domain), a two-voice chiptune
OC = ((440.0, .55), (523.25, .42), (523.25, .14), (349.23, .85))
save('OCanada.wav', mix(*[at(tone(f, d + .12, d * .9, 'sq') * .5 + tone(f / 2, d + .12, d * .8) * .5 + tone(f * 1.003, d + .12, d * .7, 'sq') * .25, sum(q[1] for q in OC[:i])) for i, (f, d) in enumerate(OC)]))
print('ok')
