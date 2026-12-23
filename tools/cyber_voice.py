"""Cyberpunk's robot voice: sounds/cyber/overload.wav, granted.wav, denied.wav and intro.wav. espeak-ng says the words, the rest is
done here. Not part of the build: run it only to make the voices again. Needs espeak-ng, ffmpeg and numpy."""
import os, subprocess, numpy as np
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'sounds', 'cyber'))
SR = 44100; rng = np.random.default_rng(4)
def say(text, voice, speed, pitch):
    d = subprocess.run(['espeak-ng', '-v', voice, '-s', str(speed), '-p', str(pitch), '--stdout', text], check=True, capture_output=True).stdout
    d = subprocess.run(['ffmpeg', '-v', 'error', '-i', '-', '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-'], input=d, check=True, capture_output=True).stdout
    a = np.frombuffer(d, '<f4').copy(); on = np.nonzero(np.abs(a) > .012)[0]; a = a[on[0]:on[-1] + 800]; return a / np.abs(a).max()
def robot(a, hz):
    """every slice of the voice gets the same phase, so it drones on one note"""
    n = 1024; w = np.hanning(n); hop = lambda i: SR / (hz(i / len(a)) if callable(hz) else hz)
    o = np.zeros(len(a) + n); a = np.pad(a, (0, n)); i = 0.
    while i < len(o) - n: s = int(i); o[s:s + n] += np.fft.fftshift(np.fft.irfft(np.abs(np.fft.rfft(a[s:s + n] * w)))) * w; i += hop(i)
    return o / np.abs(o).max()
def echo(a, ms, k, times=3):
    d = int(SR * ms / 1000); o = np.pad(a, (0, d * times)).copy()
    for j in range(1, times + 1): o[j * d:j * d + len(a)] += a * k ** j
    return o
def tone(n, f, shape=np.sin): return shape(2 * np.pi * np.cumsum(np.broadcast_to(f, n)) / SR)
def finish(o, name):
    o = np.tanh(1.5 * o / np.abs(o).max()) * .92; o[-2000:] *= np.linspace(1, 0, 2000)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', '1', '-i', '-', name], input=o.astype('<f4').tobytes(), check=True); print(name, '%.2f s' % (len(o) / SR))
def mix(*p):
    o = np.zeros(max(s + len(a) for s, a in p))
    for s, a in p: o[s:s + len(a)] += a
    return o
sy, ov = say('system', 'en-us', 125, 30), say('overload', 'en-us', 115, 30)
gap = int(.10 * SR); at = len(sy) + gap
# system overload: the machine is breaking: power-up, stutter, and the last word sags as it dies
up = int(.38 * SR); t = np.linspace(0, 1, up); rise = tone(up, 60 * 12 ** t, lambda x: np.sign(np.sin(x)) * .5 + np.sin(x)) * t ** 1.6 * .30
st = robot(sy, 104); bit = st[:int(.085 * SR)] * np.hanning(int(.085 * SR)) ** .25; head = np.concatenate([bit, bit, st])
e = robot(ov, lambda u: 104 if u < .62 else 104 - 58 * (u - .62) / .38); e = e + .4 * np.pad(robot(ov, 52), (0, 0))[:len(e)]
b = mix((0, head + .2 * np.concatenate([bit * 0, bit * 0, np.pad(sy, (0, len(st) - len(sy)))])), (len(head) - 1024 + gap, e + .15 * np.pad(ov, (0, len(e) - len(ov)))))
b = b * (1 + .22 * np.sign(tone(len(b), 31))); zn = int(.45 * SR); q = np.linspace(1, 0, zn); zap = (rng.standard_normal(zn) * .5 + tone(zn, 900 * q ** 2 + 50)) * q ** 2 * (rng.random(zn // 600 + 1).repeat(600)[:zn] > .35) * .45
hum = tone(len(b), 52) * .10
finish(echo(mix((0, rise), (up - 1200, b + hum), (up + len(b) - 9000, zap)), 58, .28), 'overload.wav')
def word(a, hz=104): v = robot(a, hz); return mix((0, v), (0, .35 * robot(a, 52)), (0, 0.8 * a))
def bad(b): return b * (1 + 0.12 * np.sign(tone(len(b), 31)))
# access granted / denied: "access" stutters once; denied sinks at the end, under a buzzer
ac, gr, de = say('access', 'en-us', 110, 30), say('granted', 'en-us', 110, 30), say('denied', 'en-us', 110, 30)
a_ = word(ac); bit = a_[:int(.08 * SR)] * np.hanning(int(.08 * SR)) ** .25;  at = len(a_) - 1024 + int(.05 * SR)
yes = mix((0, a_), (at, word(gr))); no = mix((0, a_), (at, word(de, lambda u: 104 if u < .5 else 104 - 50 * (u - .5) / .5)))
k = int(.09 * SR); env = np.linspace(1, 0, k) ** 1.5
beep = np.concatenate([tone(k, f) * env for f in (660, 880, 1320)]) * .35
buzz = np.sign(tone(int(.34 * SR), 92)) * .16 * np.repeat((1, 0, 1), int(.34 * SR) // 3 + 1)[:int(.34 * SR)]
finish(echo(mix((0, beep), (int(.16 * SR), bad(yes))), 58, .28), 'granted.wav')
finish(echo(mix((0, buzz), (int(.22 * SR), bad(no))), 58, .28), 'denied.wav')
# the board loads: power up, a zap, access granted
up = int(1.1 * SR); t = np.linspace(0, 1, up); rise = tone(up, 45 * 16 ** t, lambda x: np.sign(np.sin(x)) * .4 + np.sin(x)) * t ** 1.3 * .3 + tone(up, 90 * 16 ** t) * t * .15
hum = tone(len(yes), 52) * .1
finish(echo(mix((0, rise), (up - 900, zap * .8), (up + int(.12 * SR), bad(yes) + hum), (up + int(.12 * SR) + len(yes), beep * .6)), 58, .28), 'intro.wav')
