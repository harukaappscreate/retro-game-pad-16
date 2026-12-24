"""RETRO GAME PAD 16 - sound maker (NumPy).

Every sound is calculated here at start-up. There are no sample files.
main.py only sees the class Player at the end of this file. On the board
another dsp.py takes its place: the same Player, but Rust does the mixing.
"""
import tempfile

import numpy as np
import pyxel

SR = 22050                      # same rate as Pyxel's mixer
_rng = np.random.default_rng(16)


# ---- small tools ---------------------------------------------------------
def _t(sec):
    return np.arange(int(sec * SR), dtype=np.float64) / SR


def _noise(sec):
    return _rng.uniform(-1, 1, int(sec * SR))


def _band(x, lo, hi, soft=0.35):
    """Keep lo..hi Hz, with gentle edges."""
    f = np.fft.rfft(x)
    hz = np.maximum(np.fft.rfftfreq(len(x), 1 / SR), 1.0)
    g = np.ones(len(hz))
    if lo:
        g *= np.clip(1 + np.log2(hz / lo) / soft / 2, 0, 1)
    if hi:
        g *= np.clip(1 - np.log2(hz / hi) / soft / 2, 0, 1)
    return np.fft.irfft(f * g, len(x))


def _sweep(freq):
    """Phase (in turns) of a frequency curve."""
    return np.cumsum(freq) / SR


def _sq(phase, duty=0.5):
    return np.where(phase % 1 < duty, 1.0, -1.0)


def _tri(phase):
    return 4 * np.abs(phase % 1 - 0.5) - 1


def _sin(phase):
    return np.sin(2 * np.pi * phase)


def _done(x, peak=0.9, tail=0.004):
    n = min(int(tail * SR), len(x))
    x = np.array(x, dtype=np.float32)
    x[-n:] *= np.linspace(1, 0, n, dtype=np.float32)
    return x * (peak / max(1e-6, float(np.abs(x).max())))


# ---- bank A: drums -------------------------------------------------------
def _kick(sec, base, top, fall, amp, drive, click):
    t = _t(sec)
    x = _sin(_sweep(base + top * np.exp(-t * fall))) * np.exp(-t * amp)
    x += click * _band(_noise(sec), 1500, 6000) * np.exp(-t * 180)
    return np.tanh(x * drive)


def _metal(sec, base, lo):
    t = _t(sec)
    x = sum(_sq(t * base * r) for r in (1, 1.342, 1.2312, 1.6532, 1.9523, 2.1523))
    return _band(x + 1.5 * _noise(sec), lo, 0)


def _clap():
    t = _t(0.28)
    e = np.exp(-t * 22) * 0.75
    for d in (0.0, 0.011, 0.023):
        e += np.where(t >= d, np.exp(-(t - d) * 260), 0)
    return _band(_noise(0.28), 900, 3600) * e


def _tom(hz):
    t = _t(0.34)
    x = _sin(_sweep(hz * (1 + 0.55 * np.exp(-t * 26)))) * np.exp(-t * 9)
    return np.tanh(1.5 * x) + 0.12 * _band(_noise(0.34), 600, 3000) * np.exp(-t * 40)


def _snare():
    t = _t(0.26)
    body = _sin(_sweep(182 + 90 * np.exp(-t * 60))) + 0.6 * _sin(t * 331)
    return np.tanh(0.8 * body * np.exp(-t * 24) + 1.05 * _band(_noise(0.26), 1400, 9000) * np.exp(-t * 17))


def _rim():
    t = _t(0.07)
    return (_sin(t * 1720) + 0.7 * _sin(t * 890)) * np.exp(-t * 95) + 0.25 * _noise(0.07) * np.exp(-t * 300)


def _bell():
    t = _t(0.34)
    return _band(_sq(t * 587) + _sq(t * 868), 500, 5200) * (0.35 * np.exp(-t * 9) + np.exp(-t * 55))


def _shaker():
    t = _t(0.1)
    return _band(_noise(0.1), 4200, 0) * np.minimum(t / 0.022, 1) * np.exp(-np.maximum(t - 0.022, 0) * 55)


def _riser():
    t = _t(0.9)
    x = _band(_noise(0.9), 700, 0) * (t / 0.9) ** 2.2
    return x + 0.35 * _tri(_sweep(180 * 2 ** (t / 0.9 * 2.6))) * (t / 0.9) ** 1.6


# ---- bank B: chip tones --------------------------------------------------
def _over(fn, sec, k=8):
    """Draw a wave at k times the rate, then cut what does not fit."""
    n = int(sec * SR)
    x = fn(np.arange(n * k) / (SR * k))
    f = np.fft.rfft(x)[:n // 2 + 1]
    return np.fft.irfft(f, n) / k


def _lead(hz):
    s = 0.42
    t = _t(s)
    vib = lambda u: u * hz + 0.012 * hz / 40 * np.sin(2 * np.pi * 5.6 * u) * np.minimum(u / 0.2, 1)
    x = _over(lambda u: _sq(vib(u), 0.25), s)
    x = x - x.mean()
    return x * np.minimum(t / 0.002, 1) * (0.72 * np.exp(-t * 9) + 0.28 * np.exp(-t * 2.4))


def _bass(hz):
    s = 0.46
    t = _t(s)
    x = 0.75 * _tri(t * hz) + 0.5 * _over(lambda u: _sq(u * hz, 0.5), s)
    x = _band(x, 0, min(2600, hz * 14))
    return np.tanh(1.4 * x) * np.minimum(t / 0.002, 1) * np.exp(-t * 3.4)


# ---- bank C: game sounds -------------------------------------------------
def _notes(seq, duty=0.5, fall=0.0, wave=_sq):
    """[(Hz, seconds), ...] played one after another."""
    freq = np.concatenate([np.full(int(d * SR), f, dtype=np.float64) for f, d in seq])
    ph = _sweep(freq)
    x = wave(ph, duty) if wave is _sq else wave(ph)
    t = np.arange(len(x)) / SR
    return x * np.exp(-t * fall)


def _slide(sec, a, b, duty=0.5, fall=0.0, curve=1.0, vib=0.0, rate=20.0):
    t = _t(sec)
    f = a * (b / a) ** ((t / sec) ** curve) * (1 + vib * np.sin(2 * np.pi * rate * t))
    return _sq(_sweep(f), duty) * np.exp(-t * fall)


def _boom():
    t = _t(0.85)
    hold = np.repeat(_noise(0.85)[::5], 5)[:len(t)]
    hold = np.pad(hold, (0, len(t) - len(hold)))
    return _band(hold, 0, 2600) * np.exp(-t * 4.2) + 0.7 * _sin(_sweep(38 + 60 * np.exp(-t * 7))) * np.exp(-t * 3.6)


def _hit():
    t = _t(0.16)
    return _noise(0.16) * np.exp(-t * 26) + 0.8 * _sq(_sweep(520 * np.exp(-t * 14))) * np.exp(-t * 20)


def _warp():
    t = _t(0.55)
    return _sq(_sweep(300 + 900 * (np.sin(2 * np.pi * 7 * t * (1 + t)) * 0.5 + 0.5)), 0.25) * np.exp(-t * 2.2)


def _splash():
    t = _t(0.5)
    return _band(_noise(0.5), 500, 4200) * np.exp(-t * 8) + 0.5 * _sin(_sweep(900 * np.exp(-t * 6) + 180)) * np.exp(-t * 9)


def _talk(seq):
    """A tiny robot voice: a buzzy tone through two moving formants."""
    out = []
    for hz, f1, f2, d in seq:
        t = _t(d)
        b = _over(lambda u, h=hz: _sq(u * h, 0.12), d)
        out.append((_band(b, f1 * 0.8, f1 * 1.2) + 0.7 * _band(b, f2 * 0.85, f2 * 1.15)) * np.minimum(np.minimum(t / 0.01, (d - t) / 0.02), 1))
    return np.concatenate(out)


# D minor pentatonic on top, D natural minor for the bass
LEAD = [293.66, 349.23, 392.0, 440.0, 523.25, 587.33, 698.46, 783.99]
BASS = [73.42, 82.41, 87.31, 98.0, 110.0, 116.54, 130.81, 146.83]

_A = [
    ("KICK", 0, lambda: _kick(0.34, 47, 150, 34, 8.5, 2.0, 0.5)),
    ("BOOM", 0, lambda: _kick(0.75, 40, 75, 22, 3.6, 2.2, 0.2)),
    ("SNARE", 1, _snare),
    ("CLAP", 1, _clap),
    ("HAT", 2, lambda: _metal(0.07, 540, 7200) * np.exp(-_t(0.07) * 62)),
    ("OPEN HAT", 2, lambda: _metal(0.34, 540, 6600) * np.exp(-_t(0.34) * 10)),
    ("RIM", 1, _rim),
    ("BELL", 2, _bell),
    ("TOM 1", 0, lambda: _tom(92)),
    ("TOM 2", 0, lambda: _tom(128)),
    ("TOM 3", 0, lambda: _tom(178)),
    ("SHAKER", 2, _shaker),
    ("CRASH", 2, lambda: _metal(1.1, 410, 3600) * np.exp(-_t(1.1) * 3.4)),
    ("ZAP", 5, lambda: _slide(0.22, 3400, 70, 0.5, 9, 0.5)),
    ("ROBOT", 5, lambda: _talk([(110, 700, 1150, 0.13), (123, 320, 2200, 0.16)])),
    ("RISER", 5, _riser),
]
_C = [
    ("GEM", 5, lambda: _notes([(1174.7, 0.06), (1760.0, 0.26)], 0.5, 6)),
    ("JUMP", 5, lambda: _slide(0.24, 180, 760, 0.25, 4, 0.8)),
    ("LASER", 5, lambda: _slide(0.26, 2100, 160, 0.25, 6, 0.7)),
    ("HIT", 5, _hit),
    ("BLAST", 5, _boom),
    ("POWER UP", 5, lambda: _notes([(f, 0.055) for f in (293.7, 349.2, 440, 587.3, 698.5, 880)], 0.25, 1.5)),
    ("LEVEL UP", 5, lambda: _notes([(587.3, 0.08), (698.5, 0.08), (880, 0.08), (1174.7, 0.3)], 0.5, 2.2)),
    ("WARP", 5, _warp),
    ("DASH", 5, lambda: _band(_noise(0.24), 1200, 8000) * np.exp(-((_t(0.24) - 0.06) / 0.07) ** 2)),
    ("MENU", 5, lambda: _notes([(880, 0.035), (1318.5, 0.06)], 0.5, 8)),
    ("CANCEL", 5, lambda: _notes([(523.3, 0.05), (349.2, 0.09)], 0.5, 7)),
    ("ALARM", 5, lambda: _notes([(932.3, 0.09), (698.5, 0.09)] * 2, 0.5)),
    ("BLIP", 5, lambda: _notes([(1396.9, 0.045)], 0.5, 18)),
    ("GAME OVER", 5, lambda: _notes([(587.3, 0.13), (523.3, 0.13), (466.2, 0.13), (440, 0.34)], 0.25, 1.4)),
    ("SPLASH", 5, _splash),
    ("HELLO", 5, lambda: _talk([(146.8, 560, 1800, 0.1), (174.6, 480, 900, 0.17), (130.8, 430, 760, 0.12)])),
]
NOTE = "D4 F4 G4 A4 C5 D5 F5 G5".split()
NOTE_B = "D2 E2 F2 G2 A2 A#2 C3 D3".split()

# (name, creature, maker) for banks A, B, C. Bank D is what you record.
BANKS = [
    _A,
    [(f"LEAD {n}", 4, lambda h=h: _lead(h)) for n, h in zip(NOTE, LEAD)]
    + [(f"BASS {n}", 3, lambda h=h: _bass(h)) for n, h in zip(NOTE_B, BASS)],
    _C,
]


# what main.py shows: (name, creature)
NAMES = [[m[:2] for m in bank] for bank in BANKS]


# target loudness of each creature: kick, snare, hat, bass, lead, voice
LOUD = [0.42, 0.21, 0.09, 0.26, 0.13, 0.2]


def make(bank, pad):
    """Calculate one sound, at about the same loudness as the others."""
    x = _done(BANKS[bank][pad][2]())
    loud = float(np.sqrt((x[:4000] ** 2).mean()))
    want = LOUD[BANKS[bank][pad][1]]
    return x * min(1.0, want / loud)


# ---- effects -------------------------------------------------------------
def pitch(x, semitones):
    """Like a sampler: higher is also shorter."""
    if not semitones:
        return x
    r = 2 ** (semitones / 12)
    p = np.arange(int(len(x) / r)) * r
    return np.interp(p, np.arange(len(x)), x).astype(np.float32)


class Tone:
    """One knob: left cuts the highs, middle is off, right cuts the lows."""

    def __init__(self):
        self.value, self.fir = 0, None

    def set(self, v):                       # v = -16 .. 16
        if v == self.value:
            return
        self.value = v
        if abs(v) < 1:
            self.fir = None
            return
        low = v < 0
        hz = 9000 * (180 / 9000) ** (-v / 16) if low else 40 * (4200 / 40) ** (v / 16)
        w = 2 * np.pi * hz / SR
        q = 1.25
        al, c = np.sin(w) / (2 * q), np.cos(w)
        b = ((1 - c) / 2, 1 - c, (1 - c) / 2) if low else ((1 + c) / 2, -(1 + c), (1 + c) / 2)
        a0, a1, a2 = 1 + al, -2 * c, 1 - al
        h, x1, x2, y1, y2 = [], 0.0, 0.0, 0.0, 0.0
        for i in range(384):
            x0 = 1.0 if i == 0 else 0.0
            y0 = (b[0] * x0 + b[1] * x1 + b[2] * x2 - a1 * y1 - a2 * y2) / a0
            h.append(y0)
            x1, x2, y1, y2 = x0, x1, y0, y1
        h = np.array(h)
        h[-64:] *= np.linspace(1, 0, 64)
        self.fir = np.convolve(h, h)[:512]  # twice = steeper

    def run(self, x):
        """Filter a whole sound (its tail is added at the end)."""
        if self.fir is None:
            return x
        n = len(x) + len(self.fir) - 1
        m = 1 << (n - 1).bit_length()
        return np.fft.irfft(np.fft.rfft(x, m) * np.fft.rfft(self.fir, m), m)[:n].astype(np.float32)


class Mixer:
    """Mixes the pattern one step at a time. Timing is exact to the sample."""

    def __init__(self, tone):
        self.tone, self.voices, self.line = tone, [], []
        self.tail = np.zeros(0, dtype=np.float32)

    def reset(self):
        self.voices, self.line = [], []
        self.tail = np.zeros(0, dtype=np.float32)

    def step(self, n, hits, echo):
        """n samples. hits = [(data, gain, group)]. echo = 0..1."""
        out = np.zeros(n, dtype=np.float32)
        for data, gain, group in hits:
            if group:                        # a new bass note stops the old one
                for v in self.voices:
                    if v[3] == group and v[1]:
                        m = min(110, len(v[0]) - v[1], n)
                        if m > 0:
                            out[:m] += v[0][v[1]:v[1] + m] * v[2] * np.linspace(1, 0, m, dtype=np.float32)
                        v[1] = len(v[0])
            self.voices.append([data, 0, gain, group])
        for v in self.voices:
            m = min(n, len(v[0]) - v[1])
            if m > 0:
                out[:m] += v[0][v[1]:v[1] + m] * v[2]
                v[1] += m
        self.voices = [v for v in self.voices if v[1] < len(v[0])]
        y = self.tone.run(out)
        if len(self.tail):
            m = min(len(self.tail), len(y))
            y = y.copy() if y is out else y
            y[:m] += self.tail[:m]
        self.tail, y = y[n:], y[:n]
        # echo: three steps late, and again, and again
        wet = self.line[-3] if len(self.line) >= 3 else None
        dry = y
        if wet is not None and echo:
            w = np.zeros(n, dtype=np.float32)
            m = min(n, len(wet))
            w[:m] = wet[:m]
            y = y + w * echo * 0.75
            self.line.append(dry + w * echo * 0.7)
        else:
            self.line.append(dry)
        del self.line[:-3]
        return np.tanh(y * 0.8)


def save(path, x, gain=1.0):
    """Write a 16-bit WAV that Sound.pcm() can load."""
    d = (np.clip(x * gain, -1, 1) * 32000).astype("<i2").tobytes()
    n = len(d)
    head = b"RIFF" + (36 + n).to_bytes(4, "little") + b"WAVEfmt " + (16).to_bytes(4, "little") \
        + b"\x01\x00\x01\x00" + SR.to_bytes(4, "little") + (SR * 2).to_bytes(4, "little") + b"\x02\x00\x10\x00" \
        + b"data" + n.to_bytes(4, "little")
    with open(path, "wb") as f:
        f.write(head + d)


def recorded(raw):
    """16-bit mono bytes from the microphone -> trimmed, evened out."""
    x = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768
    if len(x) < 400:
        return None
    x = x - x.mean()
    k = 220
    e = np.abs(x[:len(x) // k * k]).reshape(-1, k).max(1)
    loud = np.flatnonzero(e > max(0.012, e.max() * 0.09))
    if not len(loud):
        return None
    x = x[max(0, loud[0] * k - 60):min(len(x), (loud[-1] + 3) * k)].copy()
    n = min(60, len(x) // 4)
    x[:n] *= np.linspace(0, 1, n, dtype=np.float32)
    return _done(x, 0.9, 0.01)


# ---- what main.py plays on ------------------------------------------------
class Player:
    """The pattern, pads that are hit, and what you record.

    A sound is a key: (bank, pad, semitones). A hit in a pattern is
    (key, gain, 1 if it stops the note before).
    """
    ECHOES = False                      # main.py makes the echo of live hits

    def __init__(self):
        while len(pyxel.channels) < 12:
            pyxel.channels.append(pyxel.Channel())
        self.raw = {}                   # (bank, pad) -> samples
        self.made, self.live = {}, {}   # caches
        self.fx, self.fx_v = Tone(), 0
        self.mix = Mixer(self.fx)
        self.ring = [pyxel.Sound() for _ in range(3)]
        self.tmp = tempfile.gettempdir()
        self.waves, self.now, self.voice, self.volume = {}, 0, 0, 1.0

    # sounds
    def make(self, i):
        """Calculate sound 0 to 47."""
        self.raw[divmod(i, 16)] = make(*divmod(i, 16))

    def has(self, bank, pad):
        return (bank, pad) in self.raw

    def record(self, pad, raw):
        """Bytes from the microphone become a sound of bank D."""
        x = recorded(raw)
        if x is not None:
            self.drop(pad)
            self.raw[(3, pad)] = x
        return x is not None

    def drop(self, pad):
        self.raw.pop((3, pad), None)
        for d in (self.made, self.live):
            for k in [k for k in d if k[:2] == (3, pad)]:
                del d[k]

    def samples(self, key):
        if key not in self.made:
            if len(self.made) > 160:
                self.made.clear()
            self.made[key] = pitch(self.raw[key[:2]], key[2])
        return self.made[key]

    def seconds(self, key):
        return len(self.samples(key)) / SR

    # one hit
    def arm(self, keys):
        """The board plays these 16 by itself (None: nothing on this pad)."""

    def play(self, key, gain, mono, echo=False):
        mark, snd = self.live.get(key, (None, None))
        if mark != self.fx_v:
            if snd is None:
                if len(self.live) > 96:
                    self.live.clear()
                snd = pyxel.Sound()
            path = f"{self.tmp}/live.wav"
            save(path, self.fx.run(self.samples(key)), 0.8)
            snd.pcm(path)
            self.live[key] = (self.fx_v, snd)
        ch = 8 + self.voice % 4 if echo else 1 if mono else 2 + self.voice % 6
        self.voice += 1
        pyxel.channels[ch].gain = self.gain(gain)
        pyxel.channels[ch].play(snd)

    # the pattern: three steps wait in a ring of sounds
    def gain(self, g):
        return max(0.0, 0.75 * g * self.volume ** 1.6)

    def start(self):
        self.mix.reset()
        self.waves, self.now = {}, 0

    def go(self):
        pyxel.channels[0].gain = self.gain(1)
        pyxel.channels[0].play(self.ring, loop=True)

    def stop(self):
        for c in pyxel.channels:
            c.stop()

    def step(self, n, length, hits, echo):
        """Mix step n (it must be the next one)."""
        x = self.mix.step(length, [(self.samples(k), g, m) for k, g, m in hits], echo)
        self.waves[n] = [float(v) for v in x[::max(1, len(x) // 80)][:80]]
        self.waves.pop(n - 24, None)
        path = f"{self.tmp}/ring{n % 3}.wav"
        save(path, x)
        self.ring[n % 3].pcm(path)

    def where(self):
        """(step that is heard, seconds into it) or None."""
        pos = pyxel.channels[0].play_pos()
        if pos is None:
            return None
        self.now += (pos[0] - self.now) % 3
        return self.now, pos[1]

    def wave(self, n):
        return self.waves.get(n)

    def tone(self, v):                  # -16 .. 16
        self.fx_v = v
        self.fx.set(v)

    def level(self, volume, quiet, echo, step):
        """quiet: no pattern while something is recorded."""
        self.volume = volume
        pyxel.channels[0].gain = 0.0 if quiet else self.gain(1)
