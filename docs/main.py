"""RETRO GAME PAD 16 - a 16-pad music machine made with Pyxel.

This file is the machine. Swap it for another main.py and the same board
is something else. Sounds and effects: dsp.py. Buttons and lights: pad16.py.

MIT License (c) 2026 haruka_apps. Unofficial; not affiliated with Pyxel.
"""
import math

import pyxel

import dsp
import pad16 as hw

W, H = 320, 240
STEPS, PATTERNS = 16, 8
FAMILY = ("KICK", "SNARE", "HAT", "BASS", "LEAD", "VOICE")
COL = (8, 11, 10, 14, 12, 7)                                       # screen colors
LED = (0xE8186C, 0x40D8A0, 0xF0C040, 0xFF7070, 0x5080FF, 0xA868FF)  # pad lights
SCALE = (0, 3, 5, 7, 10, 12, 15, 17, -12, -9, -7, -5, -2, 0, 3, 5)  # KEYS: minor pentatonic
CHAINS = (1, 2, 4, 8)
DISTANCE = [[math.hypot(i % 8 - p % 8, i // 8 - p // 8) for i in range(16)] for p in range(16)]
CIRCLE = [(math.cos(i * math.pi / 40), math.sin(i * math.pi / 40)) for i in range(80)]

# ---- the song that is in the machine when you switch it on ------------------
# bank + pad number: 16 steps
_DRUMS = {"A1": "x...x...x...x...", "A4": "....x.......x...", "A5": "x.x.x.x.x.x.x.xx", "A6": "..x...x...x...x."}
SONG = [
    dict(_DRUMS, A13="x...............", A12=".x.x.x.x.x.x.x.x",
         B9="x..x....x..x....", B16="......x.......x.", B15="............x...",
         B6="x.........x.....", B4="...x........x...", B5="......x.........", B3=".........x....x."),
    dict(_DRUMS, A12=".x.x.x.x.x.x.x.x",
         B14="x..x....x..x....", B16="......x.........", B15="............x.x.",
         B7="...x............", B6="x.....x.........", B5=".........x......", B4="............x...", C10="..............x."),
    dict(_DRUMS, A12=".x.x.x.x.x.x.x.x",
         B12="x..x....x..x....", B16="......x.........", B11="............x...", B13="..............x.",
         B8="x...............", B7="...x............", B6="......x...x.....", B5=".........x......", B1="............x..."),
    dict(_DRUMS, A1="x...x...x...x.x.", A4="....x.......x..x", A16="........x.......", A11="............xx..", A10="..............x.",
         A9="...............x",
         B15="x..x....x.......", B12="......x.........", B13="..........x.x.x.",
         B5="x.....x.........", B6="...x............", B4=".........x......", B3="............x...", B2="..............x."),
]


def load_song():
    pats = [[set() for _ in range(STEPS)] for _ in range(PATTERNS)]
    for p, rows in enumerate(SONG):
        for name, line in rows.items():
            key = ("ABCD".index(name[0]), int(name[1:]) - 1, 0)
            for s, c in enumerate(line):
                if c == "x":
                    pats[p][s].add(key)
    return pats


class Pad16:
    def __init__(self):
        pyxel.init(W, H, title="RETRO GAME PAD 16", fps=hw.FPS, quit_key=pyxel.KEY_NONE)
        self.font = pyxel.Font("haruka_apps_8.bdf")
        self.k, self.f = 60 // hw.FPS, 0    # time is counted in 1/60 seconds
        self.player = dsp.Player()
        self.pats = load_song()
        self.pat, self.cur, self.chain, self.queued = 0, 0, 2, False
        self.bank, self.last = 0, (0, 0, 0)
        self.mode, self.loop, self.keys = "LIVE", False, False
        self.bpm, self.echo, self.tone_v = 122, 0, 0
        self.pitch = {}                     # semitones: (bank, pad), and "B" for the whole chip bank
        self.knob = [0, 0]                  # FX 1: pitch / tone    FX 2: tempo / echo
        self.playing, self.rec, self.armed = False, False, False
        self.abs = self.next = 0
        self.info, self.skip = {}, set()
        self.armed_with, self.changes, self.edits, self.note = None, 0, 0, ""
        self.base_of, self.shown, self.column = None, [None] * 3, None  # what is on the screen already
        self.stutter = None
        self.echoes, self.repeat = [], {}
        self.fam_t = [99] * 6
        self.led_t = {}
        self.ripples, self.sparks = [], []
        self.view, self.msg, self.msg_t = 0, "", 0
        self.taking, self.take_t, self.take_wave = None, 0, []
        self.boot, self.idle, self.del_t = 0, 0, 0
        self.draw_back()
        pyxel.run(self.update, self.draw)

    # ---- sounds -----------------------------------------------------------
    def info_of(self, key):
        """(name, creature)"""
        b, p, _ = key
        return (f"MY SOUND {p + 1}", 5) if b == 3 else dsp.NAMES[b][p]

    def tuned(self, key):
        """The key with the pitch knob."""
        b, p, n = key
        return b, p, self.pitch.get("B" if b == 1 else (b, p), 0) + n

    def has(self, key):
        return self.player.has(key[0], key[1])

    def play_live(self, key, gain=1.0, echo=False):
        if self.has(key):
            self.player.play(self.tuned(key), gain, self.info_of(key)[1] == 3, echo)

    def hit_pad(self, pad, key, human=True):
        """A pad was hit: sound, light, creature and (when recording) the pattern."""
        if not self.has(key):
            return False
        if not (human and hw.pads_heard >> pad & 1):   # (the board is quicker than Python)
            self.play_live(key)
        fam = self.info_of(key)[1]
        self.flash(key, fam, pad)
        if human:
            self.ripples.append((pad, self.f, fam))
            self.last = key
            if self.echo and not self.player.ECHOES:
                step = 60 / self.bpm / 4 * 60
                for i in range(1, 6):
                    g = 0.75 * (self.echo / 16) * (0.7 * self.echo / 16) ** (i - 1)
                    if g > 0.03:
                        self.echoes.append((self.f + step * 3 * i, key, g))
            if self.armed and not self.playing:
                self.start()
                self.rec, self.armed = True, False
                self.pats[self.cur][0].add(key)
                self.edits += 1
            elif self.rec and self.playing:
                self.write(key)
        return True

    def flash(self, key, fam, pad=None):
        self.fam_t[fam] = 0
        if pad is None and not self.keys and key[0] == self.bank:
            pad = key[1]
        if pad is not None:
            self.led_t[pad] = self.f

    # ---- pattern player ------------------------------------------------------
    def step_len(self, n):
        base = 60 / self.bpm / 4 * dsp.SR
        return int(base * (1.06 if n % 2 == 0 else 0.94))

    def start(self):
        self.playing = True
        self.abs = self.next = 0
        self.info = {}
        self.skip.clear()
        self.sec = 0.0
        self.cur, self.queued, self.stutter = self.pat, False, None
        self.player.start()
        for _ in range(3):
            self.render()
        self.player.go()

    def stop(self):
        self.playing = self.rec = self.armed = False
        self.stutter = None
        self.player.stop()
        self.echoes, self.repeat = [], {}

    def render(self):
        """Hand the next step to the player."""
        n = self.next
        s = n % STEPS
        if s == 0 and n:
            if self.queued or self.mode == "EDIT":
                self.cur = self.pat
            else:
                k = CHAINS[self.chain]
                first = self.cur // k * k
                self.cur = self.pat = first + (self.cur - first + 1) % k
            self.queued = False
        pat = self.cur
        if self.stutter is not None:
            pat, s = self.info.get(self.stutter + (n - self.stutter) % 2, (pat, s))[:2]
        hits, keys = [], []
        for key in self.pats[pat][s]:
            if (n, key) in self.skip:
                self.skip.discard((n, key))
                continue
            if not self.has(key):
                continue
            fam = self.info_of(key)[1]
            hits.append((self.tuned(key), 0.72 if fam == 2 and s % 4 else 1.0, 1 if fam == 3 else 0))
            keys.append(key)
        self.player.step(n, self.step_len(n), hits, self.echo / 16)
        self.info[n] = (pat, s, keys)
        self.info.pop(n - 24, None)
        self.next += 1

    def follow(self):
        """See where the sound is and mix ahead."""
        where = self.player.where()
        if where is None:
            self.start()
            return
        now, self.sec = where
        while self.abs < now:
            self.abs += 1
            pat, s, keys = self.info.get(self.abs, (0, 0, ()))
            for key in keys:
                self.flash(key, self.info_of(key)[1])
        while self.next <= self.abs + 2:
            self.render()

    def write(self, key):
        """Put a live hit on the nearest step."""
        now = self.abs + (self.sec - hw.LATENCY) / (60 / self.bpm / 4)
        n = max(0, int(now + 0.5))
        pat, s = self.info[n][:2] if n in self.info else (self.cur, n % STEPS)
        if key in self.pats[pat][s]:
            return
        self.pats[pat][s].add(key)
        self.edits += 1
        if n >= self.next:
            self.skip.add((n, key))          # you just heard it: do not play it twice

    # ---- every frame -----------------------------------------------------------
    def say(self, text, frames=110):
        self.msg, self.msg_t = text, frames

    def update(self):
        if self.boot < 48:                   # calculate the sounds, one or more per frame
            for _ in range(2 * self.k):
                if self.boot < 48:
                    self.player.make(self.boot)
                    self.boot += 1
            n = self.boot // 3
            hw.leds([LED[i % 6] if i < n else 0 for i in range(16)])
            hw.update()
            return
        hw.update()
        self.f = pyxel.frame_count * self.k
        self.idle = 0 if hw.pads_held or hw.held() or self.playing else self.idle + self.k
        self.msg_t = max(0, self.msg_t - self.k)
        self.buttons()
        self.knobs()
        self.do_pads()
        note = hw.power_note() if pyxel.frame_count % 64 == 0 else None
        if note and note != self.note:
            self.say(note, 300)
        self.note = self.note if note is None else note
        self.player.level(hw.volume, self.taking is not None, self.echo / 16, 60 / self.bpm / 4 * dsp.SR)
        if self.playing:
            self.follow()
        due = [e for e in self.echoes if e[0] <= self.f]
        if due:
            self.echoes = [e for e in self.echoes if e[0] > self.f]
            for _, key, g in due:
                self.play_live(key, g, True)
        self.fam_t = [t + self.k for t in self.fam_t]
        self.arm()
        self.lights()

    def arm(self):
        """Tell the board what a pad plays, so that it need not wait for us."""
        now = self.mode, self.bank, self.keys, self.last, self.changes
        if now == self.armed_with:
            return
        self.armed_with = now
        out = [None] * 16
        if self.mode == "LIVE":
            for i in range(16):
                key = self.last[:2] + (SCALE[i],) if self.keys else (self.bank, i, 0)
                if self.has(key):
                    out[i] = self.tuned(key), self.info_of(key)[1] == 3
        self.player.arm(out)

    def buttons(self):
        if hw.hit("PLAY"):
            if self.playing:
                self.stop()
            else:
                self.armed = False
                self.start()
        if hw.hit("REC"):
            if self.bank == 3:
                self.mode = "LIVE" if self.mode == "MIC" else "MIC"
                if self.mode == "MIC":
                    if hw.mic_open():
                        self.say("HOLD A PAD AND SPEAK", 240)
                    else:
                        self.mode = "LIVE"
                        self.say("NO MICROPHONE HERE")
            elif self.playing:
                self.rec = not self.rec
                self.say("REC ON: YOUR HITS ARE KEPT" if self.rec else "REC OFF")
            else:
                self.armed = not self.armed
                self.say("STARTS WITH YOUR FIRST HIT" if self.armed else "REC OFF", 240 if self.armed else 90)
        if hw.hit("ONE_SHOT"):
            self.loop = False
            self.say("ONE SHOT")
        if hw.hit("LOOP"):
            self.loop = True
            self.say("LOOP: HOLD A PAD TO REPEAT")
        if hw.hit("EDIT"):
            self.mode = "LIVE" if self.mode == "EDIT" else "EDIT"
            self.pat = self.cur if self.playing else self.pat
            self.say("16 PADS = 16 STEPS" if self.mode == "EDIT" else "LIVE")
        if hw.hit("DEL"):
            self.mode = "LIVE" if self.mode == "DEL" else "DEL"
            self.say("HIT A PAD TO ERASE IT" if self.mode == "DEL" else "LIVE", 180)
        t, self.del_t = self.del_t, self.del_t + self.k if hw.held("DEL") else 0
        if t < 60 <= self.del_t:
            for s in self.pats[self.pat]:
                s.clear()
            self.edits += 1
            self.mode = "LIVE"
            self.say(f"PATTERN {self.pat + 1} IS EMPTY NOW")
        for i, n in enumerate(("BANK_A", "BANK_B", "BANK_C", "BANK_D")):
            if hw.hit(n):
                if self.mode == "MIC":
                    hw.mic_close()
                    self.mode = "LIVE"
                self.bank, self.keys = i, False
                self.say(("BANK A: DRUMS", "BANK B: CHIP TONES", "BANK C: GAME SOUNDS", "BANK D: PRESS REC TO SAMPLE")[i])
        side = hw.hit("RIGHT") - hw.hit("LEFT")
        if side:
            self.pat = (self.pat + side) % PATTERNS
            self.queued = True
            if not self.playing:
                self.cur = self.pat
        up = hw.hit("UP") - hw.hit("DOWN")
        if up and self.mode == "EDIT":
            used = sorted(set().union(*self.pats[self.pat]) | {self.last})
            self.last = used[(used.index(self.last) - up) % len(used)]
            self.bank = self.last[0]
        elif up:
            self.chain = max(0, min(3, self.chain + up))
            self.say(f"PLAYS {CHAINS[self.chain]} PATTERN{'S' * (self.chain > 0)} IN TURN")
        if hw.hit("A") and self.playing:
            self.stutter = max(0, self.next - 2)
        if self.stutter is not None and not hw.held("A"):
            self.stutter = None
        if hw.hit("B"):
            self.stop()
            self.say("STOP")
        if hw.hit("X"):
            self.view = (self.view + 1) % 2
        if hw.hit("Y"):
            self.keys = not self.keys and self.has(self.last)
            self.mode = "LIVE"
            self.say(f"KEYS: {self.info_of(self.last)[0]}" if self.keys else "KEYS OFF")

    def knobs(self):
        for i in range(2):
            if hw.hit(f"FX{i + 1}"):
                self.knob[i] ^= 1
        d = hw.turn[0]
        if d and self.knob[0] == 0:
            k = "B" if self.last[0] == 1 else self.last[:2]
            self.pitch[k] = max(-12, min(12, self.pitch.get(k, 0) + d))
            self.changes += 1
        elif d:
            self.tone_v = max(-16, min(16, self.tone_v + d))
            self.player.tone(self.tone_v)
        d = hw.turn[1]
        if d and self.knob[1] == 0:
            self.bpm = max(60, min(200, self.bpm + 2 * d))
        elif d:
            self.echo = max(0, min(16, self.echo + d))

    def do_pads(self):
        for i in hw.pads():
            if self.mode == "EDIT":
                s = self.pats[self.pat][i]
                (s.discard if self.last in s else s.add)(self.last)
                self.edits += 1
                if self.last in s and not self.playing:
                    self.play_live(self.last)
            elif self.mode == "DEL":
                self.erase(i)
            elif self.mode == "MIC":
                if self.taking is None and hw.mic_state() == "ready":
                    self.taking, self.take_t, self.take_wave = i, 0, []
                    hw.mic_start()
            else:
                key = self.last[:2] + (SCALE[i],) if self.keys else (self.bank, i, 0)
                if not self.hit_pad(i, key):
                    self.say("EMPTY: PRESS REC, THEN HOLD A PAD")
                elif self.loop:
                    self.repeat[i] = (key, 0.0)
        if self.taking is not None:
            self.take_t += self.k
            self.take_wave.append(hw.mic_level())
            if not hw.pad(self.taking) or self.take_t > 60 * 4:
                pad, self.taking = self.taking, None
                if not self.player.record(pad, hw.mic_stop()):
                    self.say("TOO QUIET - TRY AGAIN")
                else:
                    self.changes += 1
                    self.last = (3, pad, 0)
                    self.say("KEPT. BUTTON Y PLAYS IT AS KEYS", 240)
                    self.play_live(self.last)
        step = 60 / self.bpm / 4 * 60        # frames
        for i, (key, t) in list(self.repeat.items()):
            if not hw.pad(i):
                del self.repeat[i]
                continue
            n = max(1, round(self.player.seconds(self.tuned(key)) * 60 / step)) if key[0] == 3 else 1
            t += self.k
            if t >= step * n:
                t -= step * n
                self.hit_pad(i, key, False)
                if self.rec:
                    self.write(key)
            self.repeat[i] = (key, t)

    def erase(self, i):
        if self.bank == 3:
            self.player.drop(i)
            self.changes += 1
        for s in self.pats[self.pat]:
            for key in [k for k in s if k[:2] == (self.bank, i)]:
                s.discard(key)
        self.edits += 1
        self.say(f"ERASED {self.info_of((self.bank, i, 0))[0]}")

    # ---- lights ------------------------------------------------------------------
    @staticmethod
    def shade(c, k):
        k = max(0, min(256, int(k * 256)))
        return (c >> 16) * k >> 8 << 16 | (c >> 8 & 255) * k >> 8 << 8 | (c & 255) * k >> 8

    @staticmethod
    def blend(a, b, k):
        k = int(k * 256)
        n = 256 - k
        return ((a >> 16) * n + (b >> 16) * k >> 8 << 16 | (a >> 8 & 255) * n + (b >> 8 & 255) * k >> 8 << 8
                | (a & 255) * n + (b & 255) * k >> 8)

    def still(self):
        """The lights when nothing moves, and the full color of each pad."""
        out, hot = [], []
        for i in range(16):
            key = self.last[:2] + (0,) if self.keys else (self.bank, i, 0)
            c = LED[self.info_of(key)[1]]
            hot.append(c)
            if not self.has(key):
                out.append(self.shade(0x8090B0, 0.03))
            else:
                out.append(self.shade(c, 0.24 if self.keys and SCALE[i] % 12 == 0 else 0.07))
        return out, hot

    def lights(self):
        f, mode = self.f, self.mode
        if mode == "EDIT":
            now = self.info.get(self.abs, (-1, -1))[:2] if self.playing else (-1, -1)
            on = LED[self.info_of(self.last)[1]]
            off, steps = self.shade(on, 0.03), self.pats[self.pat]
            out = [on if self.last in steps[i] else off for i in range(16)]
            if now[0] == self.pat:
                out[now[1]] = self.blend(on, 0xFFFFFF, 0.35) if out[now[1]] == on else 0xFFFFFF
            hw.leds(out)
            return
        if self.base_of != self.armed_with:
            self.base_of = self.armed_with
            self.base, self.hot = self.still()
        out = self.base[:]
        if mode == "DEL":
            for i in range(16):
                used = any(k[:2] == (self.bank, i) for s in self.pats[self.pat] for k in s) or self.bank == 3 and self.has((3, i))
                out[i] = 0xE01818 if used and f // 12 % 2 else 0x501010 if used else 0
        elif mode == "MIC":
            for i in range(16):
                out[i] = self.shade(LED[5], 0.45) if self.has((3, i)) else self.shade(0xFF2030, 0.12 + 0.1 * math.sin(f * 0.1 + i * 0.4))
            if self.taking is not None:
                out[self.taking] = 0xFF1020
        if self.ripples:                     # light runs out from the pad you hit
            self.ripples = [r for r in self.ripples if f - r[1] < 24]
            most = [0.0] * 16
            for pad, t0, fam in self.ripples:
                a0, far = (f - t0) * 0.32, DISTANCE[pad]
                for i in range(16):
                    d = far[i]
                    if d and 0 <= a0 - d < 1.6:
                        w = (1 - (a0 - d) / 1.6) * max(0.0, 1 - d / 5) * 0.7
                        if w > most[i]:
                            most[i], out[i] = w, self.blend(out[i], LED[fam], w)
        for i, t0 in list(self.led_t.items()):
            t = f - t0
            if t < 16:
                out[i] = self.blend(out[i], self.hot[i], 1 - t / 16)
            else:
                del self.led_t[i]
        if self.idle > 480 and mode == "LIVE":
            for i in range(16):
                w = 0.5 + 0.5 * math.sin(f * 0.05 - (i % 8) * 0.7 + (i // 8) * 0.9)
                out[i] = self.blend(out[i], LED[(i % 8 + i // 8 + f // 90) % 5], w * 0.6)
        hw.leds(out)

    # ---- screen --------------------------------------------------------------------
    def draw_back(self):
        """The stage, painted once (an image bank is only 256 wide)."""
        g = self.back = pyxel.Image(W, 137)
        self.big = pyxel.Image(W, 8)
        g.cls(1)
        for i, r in enumerate(range(170, 20, -24)):
            g.dither(0.1 + 0.09 * i)
            g.circ(160, 96, r, 5)
        g.dither(1)
        g.rect(0, 118, W, 18, 2)
        g.dither(0.5)
        g.rect(0, 118, W, 4, 8)
        g.rect(0, 134, W, 5, 0)
        g.dither(1)

    def text(self, x, y, s, c, k=1):
        if k == 1:
            pyxel.text(x, y, s, c, self.font)
        else:
            g = self.big
            bg = 1 if c == 0 else 0
            g.cls(bg)
            g.text(0, 0, s, c, self.font)
            w = len(s) * 8
            pyxel.blt(x + w * (k - 1) / 2, y + 4 * (k - 1), g, 0, 0, w, 8, bg, scale=k)

    def draw(self):
        if self.boot < 48:
            pyxel.cls(1)
            self.text(24, 84, "RETRO GAME PAD 16", 7, 2)
            self.text(80, 112, "MAKING 48 SOUNDS...", 6)
            pyxel.rect(60, 130, 200, 6, 5)
            pyxel.rect(60, 130, 200 * self.boot // 48, 6, 11)
            hw.draw_leds()
            return
        pyxel.clip(0, 14, W, 137)
        if self.mode == "MIC":
            self.draw_mic()
        elif self.view == 0:
            self.draw_stage()
        else:
            self.draw_wave()
        if self.msg_t and self.mode != "MIC":
            w = len(self.msg) * 8 + 12
            pyxel.rect((W - w) // 2, 18, w, 13, 0)
            self.text((W - w) // 2 + 6, 21, self.msg, 7)
        pyxel.clip()
        self.draw_top()
        self.draw_lanes()
        self.draw_knobs()
        hw.draw_leds()

    def same(self, part, now):
        """Is this part of the screen as it was? Then it need not be drawn."""
        if self.shown[part] == now:
            return True
        self.shown[part] = now
        return False

    def draw_top(self):
        c = 8 if self.rec or (self.armed and self.f // 16 % 2) else 11 if self.playing else 13
        if self.same(0, (c, self.rec, self.armed, self.playing, self.chain, self.pat, self.cur, self.bank, self.last, self.edits)):
            return
        pyxel.rect(0, 0, W, 14, 0)
        if self.rec or self.armed:
            pyxel.circ(9, 7, 4, c)
        elif self.playing:
            pyxel.tri(6, 3, 6, 11, 13, 7, c)
        else:
            pyxel.rect(5, 3, 8, 8, c)
        n = CHAINS[self.chain]
        first = self.pat // n * n
        for i in range(PATTERNS):
            x = 24 + i * 13
            on = i == (self.cur if self.playing else self.pat)
            pyxel.rect(x, 2, 11, 10, 7 if on else 5 if first <= i < first + n else 1)
            self.text(x + 2, 3, str(i + 1), 0 if on else 6 if any(self.pats[i]) else 13)
        self.text(136, 3, "ABCD"[self.bank] + ":" + ("DRUMS", "CHIP", "GAME", "MINE")[self.bank], 10)
        name = self.info_of(self.last)[0]
        self.text(W - 6 - len(name) * 8, 3, name, COL[self.info_of(self.last)[1]])

    def draw_lanes(self):
        y0 = 153
        edit = self.mode == "EDIT"
        pat = self.cur if self.playing and not edit else self.pat
        now = self.info.get(self.abs, (-1, -1))[:2] if self.playing else (-1, -1)
        now = now[1] if now[0] == pat else -1
        if edit:
            if self.same(1, (pat, now, self.edits, self.last)):
                return
            pyxel.rect(0, y0 - 2, W, 64, 0)
            name, fam = self.info_of(self.last)
            self.text(8, y0 + 4, "EDIT " + name, COL[fam])
            self.text(200, y0 + 4, "UP/DOWN: SOUND", 13)
            for s in range(STEPS):
                x = 8 + (s % 8) * 38
                y = y0 + 18 + s // 8 * 20
                on = self.last in self.pats[pat][s]
                pyxel.rect(x, y, 36, 17, COL[fam] if on else 1)
                self.text(x + 3, y + 5, str(s + 1), 0 if on else 13)
                if now == s:
                    pyxel.rectb(x, y, 36, 17, 7)
            return
        if self.same(1, (pat, self.edits)):
            if now != self.column:           # only the light moves on
                self.draw_step(self.column, False)
                self.draw_step(now, True)
        else:
            pyxel.rect(0, y0 - 2, W, 64, 0)
            self.rows = [[0] * STEPS for _ in range(6)]
            for s, keys in enumerate(self.pats[pat]):
                for key in keys:
                    self.rows[self.info_of(key)[1]][s] += 1
            for r in range(6):
                pyxel.rect(5, y0 + r * 10, 4, 8, COL[r])
            for s in range(STEPS):
                self.draw_step(s, s == now)
        self.column = now

    def draw_step(self, s, hot):
        if s is None or s < 0:
            return
        x = 14 + s * 18 + s // 4 * 4
        for r in range(6):
            y, n = 153 + r * 10, self.rows[r][s]
            pyxel.rect(x, y, 16, 8, (7 if hot else COL[r]) if n else (5 if hot else 1))
            if n > 1 and not hot:
                pyxel.rect(x + 13, y + 1, 2, 2, 7 if r != 5 else 13)

    def draw_knobs(self):
        y = 217
        k = "B" if self.last[0] == 1 else self.last[:2]
        p = self.pitch.get(k, 0)
        if self.same(2, (p, self.tone_v, self.bpm, self.echo, self.knob[0], self.knob[1])):
            return
        pyxel.rect(0, y - 2, W, H - y + 2, 0)
        cells = (("PITCH", f"{p:+d}" if p else "0", p / 12, self.knob[0] == 0),
                 ("TONE", "OFF" if not self.tone_v else "LOW" if self.tone_v < 0 else "HIGH", self.tone_v / 16, self.knob[0] == 1),
                 ("TEMPO", str(self.bpm), (self.bpm - 130) / 70, self.knob[1] == 0),
                 ("ECHO", str(self.echo), self.echo / 8 - 1, self.knob[1] == 1))
        for i, (name, val, v, on) in enumerate(cells):
            x = 4 + i * 79
            pyxel.rect(x, y, 75, 18, 5 if on else 1)
            pyxel.circ(x + 9, y + 8, 6, 7 if on else 13)
            a = math.radians(-90 + v * 135)
            pyxel.line(x + 9, y + 8, x + 9 + 5 * math.cos(a), y + 8 + 5 * math.sin(a), 0)
            self.text(x + 19, y + 1, name, 7 if on else 13)
            self.text(x + 19, y + 10, val, 10 if on else 6)

    # creatures: each family of sounds has one
    @staticmethod
    def eye(x, y, r=5, dx=1, dy=0, shut=False):
        if shut:
            pyxel.line(x - r + 1, y, x + r - 1, y, 0)
            return
        pyxel.circ(x, y, r, 7)
        pyxel.circ(x + dx, y + dy, r // 2, 0)
        pyxel.pset(x + dx - 1, y + dy - 1, 7)

    @staticmethod
    def shadow(x, y, w):
        pyxel.dither(0.5)
        pyxel.elli(x - w / 2, y - 3, w, 7, 0)
        pyxel.dither(1)

    def draw_stage(self):
        pyxel.blt(0, 14, self.back, 0, 0, W, 137)
        f = self.f
        for i, x in enumerate((48, 99, 156, 226, 273)):  # the light towers follow the sound
            v = max(0.0, 1 - self.fam_t[(2, 0, 4, 3, 1)[i]] / 22)
            h = 12 + 70 * v
            pyxel.dither(0.5)
            pyxel.rect(x - 6, 132 - h, 12, h, 2 if v < 0.5 else 8)
            pyxel.dither(1)
        jump = [18 * math.sin(math.pi * min(1, t / 13)) for t in self.fam_t]
        blink = f % 190 < 6
        g0, g1 = 140, 146
        # hat: tall and thin
        x, g, j = 24, g0, jump[2]
        self.shadow(x, g, 26 - j / 2)
        y = g - 62 - j
        pyxel.tri(x, y, x - 15, g - 7 - j, x + 15, g - 7 - j, 10)
        pyxel.tri(x, y, x - 15, g - 7 - j, x - 6, g - 7 - j, 9)
        pyxel.rect(x - 7, g - 7 - j, 4, 7, 9)
        pyxel.rect(x + 4, g - 7 - j, 4, 7, 9)
        pyxel.circ(x, y, 3 + (self.fam_t[2] < 5), 7)
        self.eye(x + 1, g - 28 - j, 5, 1, -1, blink)
        pyxel.rect(x - 3, g - 17 - j, 7, 2, 0)
        # snare: a box with antennas
        x, g, j = 251, g0, jump[1]
        self.shadow(x, g, 42 - j)
        y = g - 43 - j
        w = 5 * math.sin(f * 0.6) * (self.fam_t[1] < 14)
        for d in (-1, 1):
            pyxel.line(x + 9 * d, y, x + 14 * d + w, y - 12, 3)
            pyxel.circ(x + 14 * d + w, y - 13, 2, 7)
        pyxel.rect(x - 18, y, 37, 35, 11)
        pyxel.rect(x - 18, y + 27, 37, 8, 3)
        pyxel.rect(x - 18, y, 37, 3, 7)
        pyxel.rect(x - 13, g - 8 - j, 7, 8, 3)
        pyxel.rect(x + 7, g - 8 - j, 7, 8, 3)
        self.eye(x - 8, y + 12, 5, -1, 1, blink)
        self.eye(x + 8, y + 12, 5, -1, 1, blink)
        pyxel.rect(x - 6, y + 21, 13, 3 + 2 * (self.fam_t[1] < 8), 0)
        # voice: a white ghost, the one that copies you
        x, g, j = 298, g0 + 2, jump[5]
        y = g - 40 - j + 2 * math.sin(f * 0.07)
        self.shadow(x, g, 26)
        pyxel.circ(x, y, 14, 7)
        pyxel.rect(x - 14, y, 29, 20, 7)
        for d in range(3):
            pyxel.circ(x - 9 + d * 9, y + 20 + 2 * math.sin(f * 0.15 + d * 2), 4, 7)
        o = 9 if self.fam_t[5] < 14 else 3
        pyxel.elli(x - 8, y - 5, 5, 7, 0)
        pyxel.elli(x + 4, y - 5, 5, 7, 0)
        pyxel.elli(x - 4, y + 5, 9, o, 0)
        pyxel.dither(0.5)
        pyxel.elli(x - 13, y + 3, 6, 4, 14)
        pyxel.elli(x + 8, y + 3, 6, 4, 14)
        pyxel.dither(1)
        # bass: a long pink worm on the floor
        x, g = 196, g1 + 1
        a = max(0, 1 - self.fam_t[3] / 18)
        self.shadow(x, g, 60)
        for d in range(4, -1, -1):
            u = 5 * a * math.sin(f * 0.55 + d * 1.3) + 1.2 * math.sin(f * 0.06 + d)
            pyxel.circ(x + 22 - d * 11, g - 12 - (9 if d == 4 else 0) - u, 11 + (d == 4) * 3 - (d == 0) * 3, 14 if d % 2 == 0 else 15)
        y = g - 23 - 5 * a * math.sin(f * 0.55 + 5.2)
        self.eye(x - 28, y - 3, 4, -1, 1, blink)
        self.eye(x - 18, y - 3, 4, -1, 1, blink)
        pyxel.elli(x - 27, y + 3, 9, 3 + int(5 * a), 0)
        # kick: round and heavy
        x, g, j = 73, g1, jump[0] * 0.9
        self.shadow(x, g, 54 - j)
        q = 5 if self.fam_t[0] in range(13, 19) else 0
        y = g - 29 - j + q
        pyxel.rect(x - 15, g - 8 - j, 8, 8, 2)
        pyxel.rect(x + 7, g - 8 - j, 8, 8, 2)
        pyxel.elli(x - 26 - q, y - 22, 53 + q * 2, 45 - q, 8)
        pyxel.elli(x - 20 - q, y - 20, 28, 12, 14)
        pyxel.elli(x - 14, y + 3, 29, 15, 14)
        self.eye(x - 9, y - 4, 6, 2, 1, blink)
        self.eye(x + 9, y - 4, 6, 2, 1, blink)
        pyxel.elli(x - 5, y + 6, 11, 3 + 4 * (self.fam_t[0] < 10), 0)
        # lead: the blue bear sings
        x, g, j = 128, g0 - 2, jump[4] * 0.6
        sing = max(0, 1 - self.fam_t[4] / 24)
        self.shadow(x, g, 46 - j)
        y = g - 32 - j
        pyxel.rect(x - 11, g - 8 - j, 7, 8, 5)
        pyxel.rect(x + 5, g - 8 - j, 7, 8, 5)
        for d in (-1, 1):
            pyxel.circ(x + 17 * d, y - 17, 7, 12)
            pyxel.circ(x + 17 * d, y - 17, 3, 6)
        pyxel.elli(x - 22, y - 20, 45, 46, 12)
        self.eye(x - 8, y - 7, 5, 0, -1, blink)
        self.eye(x + 8, y - 7, 5, 0, -1, blink)
        o = 4 + int(12 * sing)
        pyxel.elli(x - 9, y + 3, 19, o, 0)
        if o > 8:
            pyxel.elli(x - 5, y + o - 3, 11, 5, 8)
        self.fly(f, x, y)

    def fly(self, f, x, y):
        """Notes float up from the bear."""
        if self.fam_t[4] <= self.k and len(self.sparks) < 24:
            self.sparks.append([x + pyxel.rndi(-26, 26), y - 18, pyxel.rndf(-0.5, 0.5), f, pyxel.rndi(0, 1)])
        for s in self.sparks:
            t = f - s[3]
            px, py = s[0] + s[2] * t + 3 * math.sin(t * 0.15), s[1] - t * 0.7
            c = 7 if t < 14 else 6 if t < 30 else 12
            pyxel.circ(px, py, 2, c)
            pyxel.line(px + 2, py, px + 2, py - 8, c)
            if s[4]:
                pyxel.line(px + 2, py - 8, px + 5, py - 6, c)
        self.sparks = [s for s in self.sparks if f - s[3] < 48]

    def draw_wave(self):
        """The real wave of the pattern, wrapped around a sun."""
        pyxel.rect(0, 14, W, 137, 1)
        f = self.f
        cx, cy = 160, 82
        for i in range(26):
            a = i * 2.399 + 0.002 * f * (1 + i % 3)
            r = (i * 7 + f * 0.5) % 190
            pyxel.pset(cx + r * math.cos(a), cy + r * 0.6 * math.sin(a), 5 if r < 90 else 6)
        w = (self.playing and self.player.wave(self.abs)) or [0] * 80
        k = max(0.0, 1 - self.fam_t[0] / 16)
        for ring, (c, z) in enumerate(((5, 30), (12, 22), (7, 14))):
            base, z = 34 + 7 * k + ring * 2, z * (1.2 + ring * 0.2)
            x0 = y0 = None
            for i in range(0, 81, self.k):   # (the board draws every second point)
                a = CIRCLE[(i + 60) % 80]
                r = base + z * w[i % 80]
                x, y = cx + 1.5 * r * a[0], cy + r * a[1]
                if i:
                    if ring == 0:
                        pyxel.tri(cx, cy, x0, y0, x, y, 2)
                    pyxel.line(x0, y0, x, y, c)
                x0, y0 = x, y
        for i in range(6):
            t = self.fam_t[i]
            r = 5 + 9 * max(0, 1 - t / 14)
            x = 25 if i < 3 else W - 25
            y = 42 + (i % 3) * 38
            pyxel.circ(x, y, r, COL[i])
            pyxel.circ(x, y, max(1, r - 4), 1 if t > 14 else 7)
        n = self.info.get(self.abs, (0, 0))[1] if self.playing else 0
        self.text(cx - 8 * len(str(n + 1)), cy - 7, str(n + 1), 10 if n % 4 == 0 else 7, 2)

    def draw_mic(self):
        pyxel.rect(0, 14, W, 137, 0)
        f, st = self.f, hw.mic_state()
        on = self.taking is not None
        w = self.take_wave[-76:] if on else []
        for i in range(76):
            h = max(1, min(32, w[i] * 60)) if i < len(w) else 1
            pyxel.rect(9 + i * 4, 64 - h, 3, h * 2, 12 if i < len(w) else 5)
        v = hw.mic_level() if st == "ready" else 0
        pyxel.rect(10, 126, 300, 5, 1)
        pyxel.rect(10, 126, min(300, v * 420), 5, 11 if v < 0.6 else 8)
        if on and f // 14 % 2:
            pyxel.circ(16, 26, 5, 8)
        s = {"ask": "PLEASE ALLOW THE MICROPHONE", "no": "NO MICROPHONE HERE"}.get(st, f"PAD {self.taking + 1}  {self.take_t / 60:.1f} SEC" if on else "HOLD A PAD AND SPEAK")
        self.text((W - len(s) * 8) // 2, 106, s, 8 if on else 7)
        self.text(48, 138, hw.MIC_NOTE, 13)


Pad16()
