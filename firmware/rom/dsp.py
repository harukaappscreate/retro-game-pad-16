"""RETRO GAME PAD 16 - the sound on the board.

The same Player as in app/dsp.py, but the firmware does the mixing
(firmware/src/engine.rs). The 48 sounds were calculated by app/dsp.py when the
firmware was built (tools/make_sounds.py).

MIT License (c) 2026 haruka_apps. Unofficial; not affiliated with Pyxel.
"""
import _pad16 as _b
from names import NAMES

SR = 22050


class Player:
    ECHOES = True                       # live hits have their echo, too

    def __init__(self):
        self.got = set()                # (bank, pad)

    def make(self, i):
        if i == 0:
            f = open("sounds.bin", "rb")
            try:
                f = memoryview(f)       # it stays in the flash
            except TypeError:
                f = f.read()            # (from the USB drive)
            _b.load(f)
        self.got.add((i // 16, i % 16))

    def has(self, bank, pad):
        return (bank, pad) in self.got

    def record(self, pad, raw):
        if not _b.mic_keep(48 + pad):
            return False
        self.got.add((3, pad))
        return True

    def drop(self, pad):
        _b.drop(48 + pad)
        self.got.discard((3, pad))

    def seconds(self, key):
        return _b.length(key[0] * 16 + key[1], key[2]) / SR

    def arm(self, keys):
        _b.arm([k and (k[0][0] * 16 + k[0][1], k[0][2], k[1]) for k in keys])

    def play(self, key, gain, mono, echo=False):
        _b.play(key[0] * 16 + key[1], key[2], gain, mono)

    def start(self):
        _b.start()

    def go(self):
        pass

    def stop(self):
        _b.stop()

    def step(self, n, length, hits, echo):
        _b.step(n, length, [(k[0] * 16 + k[1], k[2], g, m) for k, g, m in hits])

    def where(self):
        w = _b.where()
        return w and (w[0], w[1] / SR)

    def wave(self, n):
        return _b.wave(n)

    def tone(self, v):
        _b.tone(v)

    def level(self, volume, quiet, echo, step):
        _b.level(0.0 if quiet else 1.0, echo, int(3 * step))
