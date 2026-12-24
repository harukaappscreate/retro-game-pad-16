"""PAD DEFENSE - the 16 pads are the 16 parts of the sky.

A game for RETRO GAME PAD 16, made with Pyxel. Hit the pad where the enemy
is. A pad glows red as something falls into its part of the sky, so you can
also play by the lights alone. No NumPy: plain Python and Pyxel only.

MIT License (c) 2026 haruka_apps
"""
import math

import pyxel

import pad16 as hw

W, H, CW = 320, 240, 40
TOP, MID, LOW = 20, 108, 196            # the two rows of the sky
GROUND = 232
RED, GREEN, BLUE, WHITE, VIOLET = 0xFF2828, 0x30FF70, 0x3060FF, 0xFFF0C0, 0xB040FF
NOTES = ("d3", "f3", "g3", "a3", "c4", "d4", "f4", "g4")
KINDS = {  # points, hits, speed
    "drop": (10, 1, 1.0), "zig": (15, 1, 0.9), "twin": (20, 1, 0.85), "shell": (30, 2, 0.7),
    "friend": (0, 1, 0.75), "star": (50, 1, 1.1), "ghost": (40, 1, 0.9), "boss": (500, 14, 0),
}


class Thing:
    def __init__(self, kind, col, y=8.0, speed=1.0):
        self.kind, self.col, self.y = kind, col, y
        self.x = col * CW + CW / 2
        self.hp = KINDS[kind][1]
        self.v = KINDS[kind][2] * speed
        self.t = pyxel.rndi(0, 60)
        self.shake = 0

    def cell(self):
        """0-15, or -1 when it is outside the sky."""
        if self.y < TOP or self.y >= LOW:
            return -1
        return self.col + (8 if self.y >= MID else 0)


class Game:
    def __init__(self):
        pyxel.init(W, H, title="PAD DEFENSE", fps=30, quit_key=pyxel.KEY_NONE)
        self.font = pyxel.Font("haruka_apps_8.bdf")
        self.big = pyxel.Image(W, 8)
        self.back = pyxel.Image(W, H)
        self.paint_back()
        self.make_sounds()
        self.best, self.state, self.wait = 0, "title", 0
        self.reset()
        self.town = [2] * 8
        pyxel.run(self.update, self.draw)

    def reset(self):
        self.score, self.combo, self.wave = 0, 0, 0
        self.town = [2] * 8                 # 2 = lit, 1 = damaged, 0 = gone
        self.things, self.blasts, self.bits, self.words = [], [], [], []
        self.cool = [0] * 16
        self.left, self.gap, self.clock = 0, 0, 0
        self.weak, self.flash, self.clear_t = 0, 0, 0

    # ---- sound ----
    def make_sounds(self):
        s = pyxel.sounds
        for c in pyxel.channels:
            c.gain = 0.3
        for i, n in enumerate(NOTES):
            s[i].set(f"{n}{n}", "p", "64", "nf", 5)
            s[8 + i].set(f"{n}{n[0]}{int(n[1]) - 1}", "s", "75", "nf", 6)
        s[16].set("f1c1", "n", "42", "f", 5)                    # empty shot
        s[17].set("c2a1f1c1a0", "n", "77654", "f", 8)           # something fell on the town
        s[18].set("d3f3a3d4a3d4", "p", "6", "nnnnnf", 5)        # new wave
        s[19].set("a3f3d3a2f2d2", "t", "7", "nnnnnf", 10)       # game over
        s[20].set("c3c#3", "s", "7", "f", 4)                    # hard shell
        s[21].set("a3d4f4a4", "p", "6", "nnnf", 4)              # friend is safe
        s[22].set("c2b1a#1a1", "p", "7", "f", 7)                # friend was hit
        self.tune = None

    def music(self, level):
        key = min(level, 8)
        if key == self.tune:
            return
        self.tune = key
        if not key:
            pyxel.stop(0)
            return
        sp = max(9, 18 - key)
        pyxel.sounds[30].set("d1rd1rd2rd1r a#0ra#0ra#1ra#0r c1rc1rc2rc1r a0ra0rc1ra0r", "t", "5", "n", sp)
        pyxel.sounds[31].set("d1rd1rd2rf1r g0rg0rg1rg0r a#0ra#0ra#1rd1r a0ra0ra1rc#1r", "t", "5", "n", sp)
        pyxel.play(0, [30, 31], loop=True)

    # ---- rules ----
    def new_wave(self):
        self.wave += 1
        self.left = 9 + self.wave * 3
        self.gap = 45
        self.clear_t = 0
        self.say(W // 2, 92, f"WAVE {self.wave}", 7, 45, 2)
        tip = {2: "SAVE THE BEARS ON BALLOONS", 3: "GHOSTS HIDE. WATCH THE PADS", 4: "HIT THE PAD THAT BLINKS"}.get(self.wave)
        if tip:
            self.say(W // 2, 120, tip, 10, 75)
        pyxel.play(1, 18)
        self.music(self.wave)
        if self.wave % 4 == 0:
            b = Thing("boss", 1, 56)
            b.hp += self.wave
            self.things.append(b)
            self.left = 6 + self.wave

    def speed(self):
        return 1.5 + self.wave * 0.16

    def spawn(self):
        r, w = pyxel.rndi(0, 99), self.wave
        kind = "drop"
        if r < 9 and w > 1:
            kind = "friend"
        elif r < 12:
            kind = "star"
        elif r > 99 - min(22, 8 + w * 2) and w > 2:
            kind = "ghost"                  # not on the screen: only the pads show it
        elif r < 13 + min(25, w * 6) and w > 1:
            kind = "zig"
        elif r < 38 + min(20, w * 4) and w > 2:
            kind = "twin"
        elif r < 60 + w and w > 3:
            kind = "shell"
        self.things.append(Thing(kind, pyxel.rndi(0, 7), 8.0, self.speed()))

    def say(self, x, y, text, col, t=24, size=1):
        half = len(text) * 4 * size
        self.words.append([max(half, min(W - half, x)), max(24, y), text, col, t, size])

    def shoot(self, i):
        if self.cool[i]:
            return
        self.cool[i] = 11
        col, row = i % 8, i // 8
        x, y = col * CW + CW // 2, (TOP + MID) // 2 if row == 0 else (MID + LOW) // 2
        self.blasts.append([x, y, 0, i])
        hits = [t for t in self.things if t.kind != "boss" and t.cell() == i]
        boss = [t for t in self.things if t.kind == "boss" and row == 0 and t.col <= col <= t.col + 2]
        if boss:
            if col == boss[0].col + self.weak:
                self.damage(boss[0], x, y)
                self.weak = (self.weak + pyxel.rndi(1, 2)) % 3
            else:
                pyxel.play(2, 20)
        elif not hits:
            self.combo = 0
            pyxel.play(2, 16)
        for t in hits:
            if t in self.things:            # a star may have cleared it already
                self.damage(t, t.x, t.y)

    def damage(self, t, x, y):
        t.hp -= 1
        t.shake = 6
        if t.hp > 0:
            pyxel.play(2, 20)
            self.score += 5
            return
        self.things.remove(t)
        if t.kind == "friend":
            self.combo = 0
            self.score = max(0, self.score - 50)
            self.say(x, y, "OH NO", 8)
            pyxel.play(2, 22)
            return
        self.combo += 1
        high = 2 if y < MID else 1
        pts = KINDS[t.kind][0] * high * self.mult()
        self.score += pts
        self.say(x, y - 8, str(pts), 10 if high == 2 else 7)
        pyxel.play(2 + self.combo % 2, (8 if t.kind in ("shell", "twin") else 0) + t.col)
        for k in range(10):
            a = k * 36 + pyxel.rndi(0, 20)
            self.bits.append([x, y, 2.4 * pyxel.cos(a), 2.4 * pyxel.sin(a), 14, (10, 9, 14, 7)[k % 4]])
        if t.kind == "twin":
            for d in (-1, 1):
                if 0 <= t.col + d <= 7:
                    n = Thing("drop", t.col + d, t.y, self.speed())
                    n.x = t.x
                    self.things.append(n)
        elif t.kind == "star":
            self.flash = 6
            for o in list(self.things):
                if o.kind not in ("friend", "boss"):
                    self.things.remove(o)
                    self.score += KINDS[o.kind][0]
                    self.blasts.append([int(o.x), int(o.y), 0, -1])
        elif t.kind == "boss":
            self.flash = 10
            for k in range(6):
                self.blasts.append([int(x) + pyxel.rndi(-50, 50), int(y) + pyxel.rndi(-24, 24), -k * 3, -1])

    def mult(self):
        return 1 + min(7, self.combo // 6)

    def land(self, t):
        """Something reached the town."""
        self.things.remove(t)
        if t.kind == "friend":
            self.score += 100
            weak = [i for i in range(8) if self.town[i] < 2]
            if weak:
                self.town[weak[0]] += 1
            self.say(t.x, GROUND - 24, "THANKS", 12, 34)
            pyxel.play(1, 21)
            return
        if t.kind == "star":
            return
        self.combo = 0
        self.town[t.col] = max(0, self.town[t.col] - 1)
        self.blasts.append([int(t.x), GROUND - 8, 0, -1])
        self.flash = 3
        pyxel.play(1, 17)
        if not any(self.town):
            self.state, self.wait = "over", 0
            self.best = max(self.best, self.score)
            self.music(0)
            pyxel.play(1, 19)

    # ---- every frame ----
    def update(self):
        hw.update()
        self.wait += 1
        self.effects()
        if self.state != "play":
            if (hw.pads_hit and self.wait > 30) or hw.hit("PLAY") or hw.hit("A"):
                self.reset()
                self.state = "play"
                self.new_wave()
            self.lights()
            return
        self.clock += 1
        for i in hw.pads():
            self.shoot(i)
        self.cool = [max(0, c - 1) for c in self.cool]
        self.gap -= 1
        if self.left and self.gap <= 0:
            self.spawn()
            self.left -= 1
            self.gap = max(7, 34 - self.wave * 3) + pyxel.rndi(-5, 6)
        for t in list(self.things):
            t.t += 1
            t.shake = max(0, t.shake - 1)
            if t.kind == "boss":
                t.x = 160 + 98 * math.sin(self.clock * 0.022)
                t.col = max(0, min(5, int(t.x / CW) - 1))
                t.y = 58 + 4 * math.sin(self.clock * 0.09)
                if self.clock % max(28, 70 - self.wave * 3) == 0:
                    self.things.append(Thing("drop", t.col + self.weak, 80, self.speed()))
                continue
            t.y += t.v
            if t.kind == "zig" and t.t % 34 == 0:
                t.col = max(0, min(7, t.col + (1 if pyxel.rndi(0, 1) else -1)))
            t.x += (t.col * CW + CW / 2 - t.x) * 0.25
            if t.y >= GROUND - 16:
                self.land(t)
                if self.state != "play":
                    break
        if self.state == "play" and not self.left and not self.things:
            self.clear_t += 1
            if self.clear_t == 12:
                alive = sum(1 for b in self.town if b)
                self.score += alive * 20
                self.say(W // 2, 92, f"TOWN BONUS {alive * 20}", 11, 50)
            if self.clear_t > 60:
                self.new_wave()
        self.lights()

    def effects(self):
        for b in self.blasts:
            b[2] += 1
        self.blasts = [b for b in self.blasts if b[2] < 12]
        for p in self.bits:
            p[0] += p[2]
            p[1] += p[3]
            p[3] += 0.12
            p[4] -= 1
        self.bits = [p for p in self.bits if p[4] > 0]
        for w in self.words:
            w[4] -= 1
            w[1] -= 0.4 if w[5] == 1 and w[4] < 30 else 0
        self.words = [w for w in self.words if w[4] > 0]
        self.flash = max(0, self.flash - 1)

    # ---- lights ----
    @staticmethod
    def dim(c, k):
        k = max(0.0, min(1.0, k))
        return sum(int((c >> s & 255) * k) << s for s in (0, 8, 16))

    def lights(self):
        out = [0] * 16
        f = pyxel.frame_count
        if self.state != "play":
            for i in range(16):                 # rain of light, until someone hits a pad
                k = ((f * 0.09 - (i // 8) * 1.4 - (i % 8 * 5 % 8) * 1.3) % 7)
                out[i] = self.dim(RED if self.state == "over" else (BLUE, GREEN, RED)[i % 8 % 3], 1 - k * 0.7)
            hw.leds(out)
            return
        for t in self.things:
            if t.kind == "boss":
                c = t.col + self.weak
                out[c] = RED if f // 3 % 2 else WHITE
                continue
            c = t.cell()
            if c < 0:
                continue
            k = (t.y - TOP) / (MID - TOP) if c < 8 else (t.y - MID) / (LOW - MID)
            base = BLUE if t.kind == "friend" else GREEN if t.kind == "star" else VIOLET if t.kind == "ghost" else RED
            v = 0.16 + 0.84 * k
            if c >= 8 and k > 0.6 and base == RED and f // 2 % 2:
                v = 0.25
            out[c] = max(out[c], self.dim(base, v))
        for i in range(16):
            if self.cool[i] > 7:
                out[i] = WHITE
            elif self.cool[i]:
                out[i] = 0
        if self.flash:
            out = [WHITE] * 16
        hw.leds(out)

    # ---- pictures ----
    def paint_back(self):
        g = self.back
        g.cls(1)
        for i in range(5):
            g.dither(0.14 + i * 0.14)
            g.rect(0, 120 + i * 22, W, H, 5)
        g.dither(1)
        for i in range(70):
            g.pset((i * 97 + 31) % W, (i * 53 + 7) % 185, (6, 5, 12, 7)[i % 4])
        g.circ(278, 48, 15, 15)
        g.circ(272, 44, 13, 1)
        for i in range(17):                     # far hills
            g.circ(i * 22, 230 + (i * 7) % 9, 20, 2)
        g.rect(0, GROUND, W, H - GROUND, 0)

    def text(self, x, y, s, c, k=1, center=False):
        if center:
            x -= len(s) * 4 * k
        if k == 1:
            pyxel.text(x, y, s, c, self.font)
            return
        self.big.cls(0)
        self.big.text(0, 0, s, c, self.font)
        w = len(s) * 8
        pyxel.blt(x + w * (k - 1) / 2, y + 4 * (k - 1), self.big, 0, 0, w, 8, 0, scale=k)

    def house(self, i):
        x, v = i * CW + 4, self.town[i]
        h = (24, 32, 20, 28, 36, 22, 30, 26)[i]
        if v == 0:
            for k in range(4):
                pyxel.tri(x + k * 8, GROUND, x + 5 + k * 8, GROUND - 5 - (i * 3 + k * 5) % 6, x + 9 + k * 8, GROUND, 13)
            return
        if v == 1:
            h -= 9
        c = (5, 3, 4, 5, 3, 4, 5, 3)[i]
        pyxel.rect(x, GROUND - h, 32, h, c)
        pyxel.rect(x, GROUND - h, 3, h, 0)
        if v == 1:
            for k in range(4):
                pyxel.tri(x + k * 8, GROUND - h, x + 8 + k * 8, GROUND - h, x + (k * 5) % 7 + k * 8, GROUND - h + 5, 0)
        else:
            pyxel.rect(x - 1, GROUND - h - 3, 34, 3, 7 if i % 3 == 0 else 13)
        for a in range(4):
            for b in range((h - 5) // 7):
                on = (a * 3 + b * 5 + i) % 4 and v == 2
                pyxel.rect(x + 5 + a * 7, GROUND - h + 5 + b * 7, 4, 4, 10 if on else 0)

    def draw_thing(self, t):
        x, y = t.x + (pyxel.rndi(-2, 2) if t.shake else 0), t.y
        look = 1 if t.t % 80 < 40 else -1
        if t.kind == "drop":                    # jelly
            pyxel.circ(x, y, 12, 11)
            pyxel.rect(x - 12, y, 25, 7, 11)
            for k in range(4):
                pyxel.circ(x - 9 + k * 6, y + 8 + 2 * math.sin(t.t * 0.3 + k), 3, 11 if k % 2 else 3)
            pyxel.circ(x, y, 7, 7)
            pyxel.circ(x + look * 2, y + 2, 3, 0)
        elif t.kind == "zig":                   # bat
            w = 6 * math.sin(t.t * 0.6)
            for d in (-1, 1):
                pyxel.tri(x, y - 2, x + 19 * d, y - 8 - w, x + 13 * d, y + 8, 9)
                pyxel.tri(x + 4 * d, y - 8, x + 8 * d, y - 16, x + 10 * d, y - 5, 10)
            pyxel.circ(x, y, 10, 10)
            for d in (-4, 4):
                pyxel.circ(x + d, y - 1, 3, 7)
                pyxel.pset(x + d + look, y, 0)
                pyxel.pset(x + d + look, y - 1, 0)
            pyxel.tri(x - 3, y + 5, x + 3, y + 5, x, y + 9, 7)
        elif t.kind == "twin":                  # two in one
            for d in (-1, 1):
                pyxel.circ(x + 6 * d, y + 1.5 * math.sin(t.t * 0.25 + d), 10, 14)
                pyxel.circ(x + 6 * d, y - 1, 5, 7)
                pyxel.circ(x + 6 * d + look, y, 2, 0)
            pyxel.line(x, y - 8, x, y + 8, 8)
        elif t.kind == "shell":                 # needs two hits
            pyxel.elli(x - 15, y - 11, 31, 25, 2)
            pyxel.elli(x - 11, y - 9, 23, 9, 13 if t.hp > 1 else 8)
            for k in range(-2, 3):
                pyxel.tri(x + k * 6 - 3, y - 9, x + k * 6 + 3, y - 9, x + k * 7, y - 17 + abs(k) * 2, 7)
            for d in (-5, 5):
                pyxel.rect(x + d - 3, y + 1, 7, 5, 7)
                pyxel.rect(x + d - 1 + look, y + 2, 3, 3, 0)
        elif t.kind == "friend":                # a bear on a balloon: do not hit
            sway = 3 * math.sin(t.t * 0.09)
            pyxel.circ(x + sway, y - 14, 10, 8)
            pyxel.circ(x + sway - 3, y - 17, 3, 14)
            pyxel.line(x + sway, y - 4, x, y + 2, 7)
            for d in (-1, 1):
                pyxel.circ(x + 6 * d, y + 3, 3, 12)
            pyxel.circ(x, y + 8, 8, 12)
            for d in (-3, 3):
                pyxel.rect(x + d, y + 6, 2, 3, 0)
            pyxel.rect(x - 1, y + 10, 3, 2, 7)
        elif t.kind == "star":
            for k in range(5):
                a = t.t * 5 + k * 72
                pyxel.tri(x + 14 * pyxel.cos(a), y + 14 * pyxel.sin(a), x + 6 * pyxel.cos(a + 80), y + 6 * pyxel.sin(a + 80),
                          x + 6 * pyxel.cos(a - 80), y + 6 * pyxel.sin(a - 80), 10)
            pyxel.circ(x, y, 6, 7 if t.t // 4 % 2 else 10)
        elif t.kind == "ghost":
            k = (y - MID) / (LOW - MID)         # it shows itself near the town
            if k < 0.3 and not t.shake:
                if t.t % 26 < 3:
                    pyxel.pset(x - 3, y, 7)
                    pyxel.pset(x + 3, y, 7)
                return
            pyxel.dither(max(0.2, min(1.0, k * 1.3)))
            pyxel.circ(x, y - 3, 11, 7)
            pyxel.rect(x - 11, y - 3, 23, 13, 7)
            for d in range(3):
                pyxel.circ(x - 7 + d * 7, y + 10 + 2 * math.sin(t.t * 0.3 + d * 2), 3, 7)
            pyxel.elli(x - 7, y - 7, 5, 7, 0)
            pyxel.elli(x + 3, y - 7, 5, 7, 0)
            pyxel.elli(x - 3, y + 2, 7, 5, 8)
            pyxel.dither(1)
        elif t.kind == "boss":
            pyxel.elli(x - 58, y - 8, 117, 30, 2)
            pyxel.elli(x - 30, y - 28, 61, 40, 13)
            pyxel.elli(x - 24, y - 25, 49, 28, 6)
            pyxel.circ(x, y - 10, 9, 7)
            pyxel.circ(x + 3 * math.sin(t.t * 0.1), y - 9, 4, 8)
            pyxel.elli(x - 58, y - 2, 117, 12, 8)
            for k in range(3):
                on = k == self.weak
                cx = (t.col + k) * CW + CW / 2
                if abs(cx - x) < 56:
                    pyxel.circ(cx, y + 5, 7, (10 if pyxel.frame_count // 3 % 2 else 7) if on else 1)
            pyxel.rect(x - 40, y - 36, 80, 3, 1)
            pyxel.rect(x - 40, y - 36, 80 * t.hp / (KINDS["boss"][1] + self.wave), 3, 8)

    def draw(self):
        pyxel.blt(0, 0, self.back, 0, 0, W, H)
        for i in range(8):
            self.house(i)
        held = hw.pads_held if self.state == "play" else 0
        for i in range(16):                     # the 16 parts of the sky
            x, y0, y1 = i % 8 * CW, TOP if i < 8 else MID, MID if i < 8 else LOW
            c = 7 if held >> i & 1 else 5 if not self.cool[i] else 13
            for a, d in ((x + 2, 1), (x + CW - 3, -1)):
                for b, e in ((y0 + 2, 1), (y1 - 3, -1)):
                    pyxel.line(a, b, a + 5 * d, b, c)
                    pyxel.line(a, b, a, b + 5 * e, c)
        for b in self.blasts:
            x, y, t, pad = b
            if t < 0:
                continue
            if pad >= 0 and t < 5:
                pyxel.tri(x - 3, GROUND - 20, x + 3, GROUND - 20, x, y, 7)
            for r, c in ((18 - abs(t - 5), 8), (14 - abs(t - 4), 9), (9 - t, 10), (5 - t, 7)):
                if r > 0:
                    pyxel.circ(x, y, r, c)
        for t in self.things:
            self.draw_thing(t)
        for p in self.bits:
            pyxel.rect(p[0], p[1], 2, 2, p[5])
        for x, y, s, c, _, k in self.words:
            self.text(x, y + 1, s, 0, k, True) if k == 1 else None
            self.text(x, y, s, c, k, True)
        pyxel.rect(0, 0, W, 14, 0)
        self.text(6, 3, f"SCORE {self.score:06d}", 7)
        if self.state == "play":
            self.text(134, 3, f"WAVE {self.wave}", 11)
            m = self.mult()
            self.text(216, 3, f"X{m}", 10 if m > 1 else 13)
            for i in range(6):
                pyxel.rect(238 + i * 12, 4, 10, 6, 10 if i < self.combo % 6 or m == 8 else 1)
        else:
            self.text(212, 3, f"BEST {self.best:06d}", 10)
            y = 46
            pyxel.dither(0.75)
            pyxel.rect(0, y - 12, W, 108, 0)
            pyxel.dither(1)
            if self.state == "title":
                self.text(W // 2, y, "PAD DEFENSE", 10, 3, True)
                self.text(W // 2, y + 36, "16 PADS = 16 PARTS OF THE SKY", 7, 1, True)
                self.text(W // 2, y + 50, "HIT THE PAD THAT GLOWS RED", 8, 1, True)
                self.text(W // 2, y + 62, "BLUE IS A FRIEND: LET IT LAND", 12, 1, True)
            else:
                self.text(W // 2, y, "THE TOWN IS GONE", 8, 2, True)
                self.text(W // 2, y + 30, f"SCORE {self.score}   WAVE {self.wave}", 7, 1, True)
                if self.score == self.best and self.score:
                    self.text(W // 2, y + 46, "YOUR BEST SO FAR", 10, 1, True)
            if pyxel.frame_count // 14 % 2:
                self.text(W // 2, y + 80, "HIT ANY PAD", 7, 1, True)
        hw.draw_leds()


Game()
