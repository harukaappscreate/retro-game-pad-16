"""GAL REVERSI TWILIGHT, small board edition.

A game for RETRO GAME PAD 16, made with Pyxel: the 320 x 240 version of
https://github.com/harukaappscreate/gal-reversi-twilight
The upper 8 pads are the columns a-h and the lower 8 pads are the rows 1-8.
Only pads with a legal move are lit. The D-pad and A work too.
No NumPy: plain Python and Pyxel only.

MIT License (c) 2026 haruka_apps
"""
import json
import math
import time

import pyxel

import pad16 as hw

W, H = 320, 240
CELL, BX, BY = 24, 6, 20                # the board
PX, PY, PW_, PH = 204, 16, 116, 150     # the portrait
KEY = 16                                # see-through color of the portraits
PALETTE = """
fcf9f9 f7f4f5 f7f1f1 fdf2ea f7edea f2edee efe7e8 e6e4ec faede3 fef0ce fce5d8 f6e6df f2e2da fde7c4 fce4ba fbe0d1
f9dfbc f8d8c7 fbe0ab f4d7b5 f9daa1 e9e0e2 e2d8da eddcd3 e1ccc2 dedce5 d7d6e0 fcd3d5 facbce e7d5cc f7c6c8 efcfad
e9c4a5 f3d098 ecc68f f3bec1 e9b4b8 e1b89b e2ba82 f6b0b8 eaa7ad f0ab7b d1cfd9 dacfd1 d3c6c8 d7c1b5 c9c7d4 cbbec1
bcbfcf d0b2ad d6ab8d c9af9a d6ac76 c2b5b9 baabaf b0b5c8 a2a9be e09fa5 e8a172 d69098 cb9ba1 c89c69 b0a1a6 c29c84
de9567 c2858b b17d78 bb8d5d cf8057 ac7e53 bf704a b3633f a6959b 939bb2 9c888e 81899f 8e787f 9d6762 6b7285 7e676f
9e5839 8a4930 6d5b66 7c5052 5f515c 55484f 4b4147 753632 463d42 423a3f 40373d 3e353a 3b3b41 37363d 3a3339 652629
4e181e 383136 362e33 333239 332c30 2f2e34 2e2a2f 29282e 2c262a 292327 242329 261f22 201e22 1e1a1c 181416 0d0b0c
"""
WHO = (  # name, title, stars, how she plays, light color, search depth, endgame, mistakes
    ("luna", "LUNA", 1, "FLIPS A LOT", 0xFF4FA0, 1, 0, 40),
    ("natsume", "NATSUME", 2, "RACES FOR THE EDGES", 0xFF8A1F, 1, 4, 20),
    ("seira", "SEIRA", 3, "QUIET MOVES", 0x45B8FF, 2, 5, 8),
    ("himeka", "HIMEKA", 3, "BY THE BOOK", 0xFFC83D, 2, 6, 6),
    ("mikoto", "MIKOTO", 4, "READS THE ENDING", 0x9B5CFF, 2, 8, 3),
    ("kuroe", "CHLOE", 5, "THE QUEEN", 0xD0164F, 3, 8, 0),
)
FACES = ("normal", "smile", "surprise", "sad", "angry")

# ---- rules: a side is a 64-bit number, square = y * 8 + x ----------------------
FULL, NO_A, NO_H = (1 << 64) - 1, 0xFEFEFEFEFEFEFEFE, 0x7F7F7F7F7F7F7F7F
RAYS = ((1, NO_A), (8, FULL), (9, NO_A), (7, NO_H))       # left shifts; the same go right with the other mask
CORNER = 0x8100000000000081
XSQ = 0x0042000000004200
CSQ = 0x4281000000008142
EDGE = 0x3C0081818181003C
START = (1 << 28 | 1 << 35, 1 << 27 | 1 << 36)            # black, white


def count(b):
    return bin(b).count("1")


def legal(p, o):
    free, out = ~(p | o) & FULL, 0
    for s, m in RAYS:
        x = p << s & m & o
        x |= x << s & m & o
        x |= x << s & m & o
        x |= x << s & m & o
        x |= x << s & m & o
        x |= x << s & m & o
        out |= x << s & m & free
        m2 = NO_H if m == NO_A else NO_A if m == NO_H else FULL
        x = p >> s & m2 & o
        x |= x >> s & m2 & o
        x |= x >> s & m2 & o
        x |= x >> s & m2 & o
        x |= x >> s & m2 & o
        x |= x >> s & m2 & o
        out |= x >> s & m2 & free
    return out


def flips(p, o, q):
    bit, out = 1 << q, 0
    for s, m in RAYS:
        x, run = bit << s & m, 0
        while x & o:
            run |= x
            x = x << s & m
        if x & p:
            out |= run
        m2 = NO_H if m == NO_A else NO_A if m == NO_H else FULL
        x, run = bit >> s & m2, 0
        while x & o:
            run |= x
            x = x >> s & m2
        if x & p:
            out |= run
    return out


def squares(b):
    return [y * 8 + x for y, r in enumerate(b.to_bytes(8, "little")) if r for x in range(8) if r >> x & 1]


fast = None
if hw._b:                               # on the board these are in C, the same rules
    flips, legal, fast = hw._b.reversi_flips, hw._b.reversi_legal, hw._b.reversi_search

ORDER = [0] * 64
for _q in range(64):
    _b = 1 << _q
    ORDER[_q] = 9 if _b & CORNER else -5 if _b & XSQ else -2 if _b & CSQ else 2 if _b & EDGE else 0


class Mind:
    """Her thinking. think() is a generator, so the screen never stops."""

    def __init__(self, who):
        self.style = who[0]
        self.depth, self.ending, self.slip = who[5], who[6], who[7]

    def value(self, p, o):
        s = self.style
        v = 90 * (count(p & CORNER) - count(o & CORNER)) - 28 * (count(p & XSQ) - count(o & XSQ)) \
            - 9 * (count(p & CSQ) - count(o & CSQ))
        if s == "luna":
            return v // 2 + 3 * (count(p) - count(o))
        if s == "natsume":
            return v + 9 * (count(p & EDGE) - count(o & EDGE)) + 2 * (count(legal(p, o)) - count(legal(o, p)))
        k = 11 if s == "seira" else 8
        return v + k * (count(legal(p, o)) - count(legal(o, p))) + 3 * (count(p & EDGE) - count(o & EDGE)) - (count(p) - count(o))

    def search(self, p, o, depth, a, b, end):
        if fast:
            return fast(p, o, depth, a, b, end, {"luna": 1, "natsume": 2, "seira": 3}.get(self.style, 0))
        ms = legal(p, o)
        if not ms:
            if not legal(o, p):
                return 100 * (count(p) - count(o)) + (5000 if count(p) > count(o) else -5000 if count(p) < count(o) else 0)
            return -self.search(o, p, depth, -b, -a, end)
        if depth <= 0 and not end:
            return self.value(p, o)
        best = -99999
        for q in sorted(squares(ms), key=lambda q: -ORDER[q]):
            f = flips(p, o, q)
            v = -self.search(o & ~f, p | f | 1 << q, depth - 1, -b, -a, end)
            if v > best:
                best = v
                if v > a:
                    a = v
                    if a >= b:
                        break
        return best

    def deep(self, p, o, depth, a, b, end, ply):
        """The same search, but it stops for breath near the root."""
        if ply >= (3 if end else 1):
            yield
            return self.search(p, o, depth, a, b, end)
        ms = legal(p, o)
        if not ms:
            if not legal(o, p):
                return self.search(p, o, 0, a, b, end)
            v = yield from self.deep(o, p, depth, -b, -a, end, ply)
            return -v
        best = -99999
        for q in sorted(squares(ms), key=lambda q: -ORDER[q]):
            f = flips(p, o, q)
            v = yield from self.deep(o & ~f, p | f | 1 << q, depth - 1, -b, -a, end, ply + 1)
            v = -v
            if v > best:
                best = v
                a = max(a, v)
                if a >= b:
                    break
        return best

    def think(self, p, o, exact=False):
        ms = squares(legal(p, o))
        empty = 64 - count(p | o)
        end = empty <= self.ending
        if not exact and not end and pyxel.rndi(0, 99) < self.slip:
            return ms[pyxel.rndi(0, len(ms) - 1)]
        scored, a = [], -99999
        for q in sorted(ms, key=lambda q: -ORDER[q]):
            f = flips(p, o, q)
            v = yield from self.deep(o & ~f, p | f | 1 << q, self.depth - 1, -99999, -a, end, 0)
            v = -v + (0 if end or exact else pyxel.rndi(0, 4))
            scored.append((v, q))
            a = max(a, v - (0 if end else 5))
        return max(scored)[1]


class Game:
    def __init__(self):
        pyxel.init(W, H, title="GAL REVERSI TWILIGHT", fps=30, quit_key=pyxel.KEY_NONE)
        cols = list(pyxel.colors)[:16] + [0x01FE03] + [int(c, 16) for c in PALETTE.split()]
        pyxel.colors[:] = cols
        self.font = pyxel.Font("haruka_apps_8.bdf")
        self.big = pyxel.Image(W, 8)
        self.face = pyxel.Image(PW_ * 5, PH)
        with open("reversi/lines.json") as f:
            self.lines = json.load(f)
        self.sky = pyxel.Image(W, H)
        self.paint_sky()
        self.make_sounds()
        self.pick, self.loaded, self.wins = 0, None, set()
        self.state, self.t, self.slide = "pick", 0, 0
        self.meet(0)
        pyxel.run(self.update, self.draw)

    def make_sounds(self):
        s = pyxel.sounds
        s[0].set("c3", "t", "7", "f", 4)
        s[1].set("g2", "n", "3", "f", 3)
        s[2].set("e3g3", "p", "4", "nf", 5)
        s[3].set("d2c2", "s", "4", "nf", 6)
        s[4].set("c3e3g3b3d4g4", "p", "5", "nnnnnf", 8)
        s[5].set("e3d3b2g2e2", "t", "6", "nnnnf", 11)
        s[6].set("g3b3d4", "p", "5", "nnf", 6)
        # a slow evening: Fmaj7, Em7, Dm7, Cmaj7
        s[10].set("a2c3e3a3 e3c3a2c3 g2b2d3g3 d3b2g2b2 f2a2c3f3 c3a2f2a2 e2g2b2e3 b2g2e2g2", "p", "2", "f", 16)
        s[11].set("f1rrf1 rrc2r e1rre1 rrb1r d1rrd1 rra1r c1rrc1 rrg1r", "t", "5", "nf", 16)
        s[12].set("rrrr rrrr", "t", "0", "n", 16)
        for c, g in zip(pyxel.channels, (0.2, 0.26, 0.3, 0.32)):
            c.gain = g
        pyxel.play(0, 10, loop=True)
        pyxel.play(1, 11, loop=True)

    def meet(self, i):
        self.pick = i % len(WHO)
        self.who = WHO[self.pick]
        if self.loaded != self.who[0]:
            self.face.load(0, 0, f"reversi/{self.who[0]}.png")
            self.loaded = self.who[0]
        self.mood, self.mood_t = 0, 0
        self.word(self.lines[self.who[0]]["start"][0], 0, 9999)

    def word(self, text, mood, t=110):
        self.speech, self.typed = text.upper(), 0
        self.mood, self.mood_t = mood, t

    def speak(self, kind, mood, t=110):
        ls = self.lines[self.who[0]][kind]
        self.word(ls[pyxel.rndi(0, len(ls) - 1)], mood, t)

    def begin(self):
        self.me, self.her = START
        self.black = True                   # whose turn: you are black and go first
        self.state, self.t = "play", 0
        self.cx, self.cy, self.column = 2, 3, None
        self.turning, self.past, self.hint = [], [], None
        self.mind = Mind(self.who)
        self.job, self.wait, self.last = None, 0, None
        self.told = set()
        self.speak("start", 1)

    # ---- every frame ----
    def update(self):
        hw.update()
        self.t += 1
        self.typed += 1
        if self.mood_t:
            self.mood_t -= 1
            if not self.mood_t:
                self.mood = 0
        self.slide = int(self.slide * 0.7)
        if self.state == "pick":
            d = (hw.hit("RIGHT") or hw.turn[0] > 0) - (hw.hit("LEFT") or hw.turn[0] < 0)
            for i in hw.pads():
                if i < 6 and i != self.pick:
                    self.meet(i)
                    pyxel.play(2, 1)
                elif i == self.pick:
                    self.begin()
                    pyxel.play(3, 6)
            if d:
                self.meet(self.pick + d)
                self.slide = 40 * d
                pyxel.play(2, 1)
            if hw.hit("A") or hw.hit("PLAY"):
                self.begin()
                pyxel.play(3, 6)
        elif self.state == "play":
            self.play()
        elif self.t > 40 and (hw.hit("A") or hw.hit("PLAY") or hw.pads_hit):
            self.state, self.t = "pick", 0
            self.meet(self.pick)
        self.lights()

    def play(self):
        if hw.hit("EDIT"):
            self.state, self.t = "pick", 0
            self.meet(self.pick)
            return
        if self.turning:
            self.turning = [(q, t + 1, to) for q, t, to in self.turning if t < 11]
            return
        mine = legal(self.me, self.her)
        hers = legal(self.her, self.me)
        if not mine and not hers:
            self.finish()
            return
        if self.black and not mine:
            self.speak("pass_opp", 1)
            self.black, self.wait = False, 40
            pyxel.play(3, 3)
        elif not self.black and not hers:
            self.speak("pass_self", 2)
            self.black, self.wait = True, 0
            pyxel.play(3, 3)
        if self.black:
            self.my_turn(mine)
        else:
            self.her_turn()

    def my_turn(self, mine):
        dx = hw.hit("RIGHT") - hw.hit("LEFT")
        dy = hw.hit("DOWN") - hw.hit("UP")
        if dx or dy:
            self.cx, self.cy, self.column = (self.cx + dx) % 8, (self.cy + dy) % 8, None
            pyxel.play(2, 1)
        for i in hw.pads():
            if i < 8:
                self.cx, self.column = i, i
                rows = [y for y in range(8) if mine >> (y * 8 + i) & 1]
                if rows:
                    self.cy = rows[0]
                    pyxel.play(2, 2)
                    if len(rows) == 1:          # only one place in this column
                        self.put(rows[0] * 8 + i)
                        return
                else:
                    pyxel.play(2, 3)
            else:
                self.cy = i - 8
                if self.column is not None:
                    self.put(self.cy * 8 + self.cx)
                    return
                pyxel.play(2, 2)
        if hw.hit("A") or hw.hit("PLAY"):
            self.put(self.cy * 8 + self.cx)
        elif hw.hit("B") and self.past:
            self.me, self.her, self.last = self.past.pop()
            self.hint, self.column = None, None
            pyxel.play(3, 3)
        elif hw.hit("X"):
            helper = Mind(("seira", "", 0, "", 0, 2, 6, 0))
            self.job = helper.think(self.me, self.her, True)
            self.hint = -1
        if self.hint == -1:
            q = self.step()
            if q is not None:
                self.hint = q
                self.cx, self.cy = q % 8, q // 8

    def step(self):
        """Think for a few milliseconds. Returns the square when it is found."""
        end = time.time() + 0.007
        try:
            while time.time() < end:
                next(self.job)
        except StopIteration as e:
            self.job = None
            return e.value
        return None

    def put(self, q):
        f = flips(self.me, self.her, q)
        if not f or (self.me | self.her) >> q & 1:
            pyxel.play(3, 3)
            return
        self.past.append((self.me, self.her, self.last))
        self.me, self.her = self.me | f | 1 << q, self.her & ~f
        self.after(q, f, 1)
        self.black, self.wait, self.hint, self.column = False, 26, None, None
        if 1 << q & CORNER:
            self.speak("corner_lost", 2)
        elif count(f) >= 8:
            self.mood, self.mood_t = 2, 60
        else:
            self.small_talk()

    def her_turn(self):
        self.wait = max(0, self.wait - 1)
        if self.job is None and self.wait == 25 or (self.job is None and self.wait <= 25 and self.pend is None):
            self.job = self.mind.think(self.her, self.me)
        if self.job is not None:
            q = self.step()
            if self.job is None:
                self.pend = q
        if self.wait or self.pend is None:
            return
        q, self.pend = self.pend, None
        f = flips(self.her, self.me, q)
        self.her, self.me = self.her | f | 1 << q, self.me & ~f
        self.after(q, f, 2)
        self.black = True
        if 1 << q & CORNER:
            self.speak("corner_get", 1)
        elif count(f) >= 7:
            self.speak("bigflip", 1)
        if not legal(self.me, self.her) >> (self.cy * 8 + self.cx) & 1:
            ms = squares(legal(self.me, self.her))
            if ms:
                q = min(ms, key=lambda m: abs(m % 8 - self.cx) + abs(m // 8 - self.cy))
                self.cx, self.cy = q % 8, q // 8

    pend = None

    def after(self, q, f, to):
        self.last = q
        self.turning = [(s, -2 * max(abs(s % 8 - q % 8), abs(s // 8 - q // 8)), to) for s in squares(f)]
        pyxel.play(3, 0)

    def small_talk(self):
        empty = 64 - count(self.me | self.her)
        d = count(self.her) - count(self.me)
        if empty <= 12 and "last" not in self.told:
            self.told.add("last")
            self.speak("lastspurt", 1)
        elif 14 < empty < 40 and d > 12 and "win" not in self.told:
            self.told.add("win")
            self.speak("winning", 1)
        elif 14 < empty < 40 and d < -12 and "lose" not in self.told:
            self.told.add("lose")
            self.speak("losing", 4)

    def finish(self):
        a, b = count(self.me), count(self.her)
        self.state, self.t = "end", 0
        if a > b:
            self.wins.add(self.who[0])
            self.speak("lose", 3, 9999)
            pyxel.play(3, 4)
        elif a < b:
            self.speak("win", 1, 9999)
            pyxel.play(3, 5)
        else:
            self.speak("draw", 2, 9999)
            pyxel.play(3, 6)

    # ---- lights ----
    @staticmethod
    def dim(c, k):
        k = max(0.0, min(1.0, k))
        return sum(int((c >> s & 255) * k) << s for s in (0, 8, 16))

    def lights(self):
        out, f, col = [0] * 16, pyxel.frame_count, self.who[4]
        pulse = 0.65 + 0.35 * math.sin(f * 0.16)
        if self.state == "pick":
            for i in range(6):
                out[i] = self.dim(WHO[i][4], pulse if i == self.pick else 0.18)
        elif self.state == "end":
            a = count(self.me)
            n = a / max(1, a + count(self.her)) * 16
            for i in range(16):                 # the result, as a bar of 16 lights
                out[i] = self.dim(0x50FFB0 if i < n - 0.01 else col, 0.6 + 0.4 * math.sin(f * 0.2 - i * 0.5))
        elif not self.black or self.turning:
            p = (f * 0.35) % 14                 # she is thinking
            for i in range(8):
                out[i] = out[8 + i] = self.dim(col, 1 - abs(i - (p if p < 7 else 14 - p)) * 0.55)
        else:
            mine = legal(self.me, self.her)
            for q in squares(mine):
                x, y = q % 8, q // 8
                if self.column is None:
                    out[x] = self.dim(0x50FFB0, 0.55)
                    out[8 + y] = max(out[8 + y], self.dim(0x50FFB0, 0.08))
                elif x == self.column:
                    out[8 + y] = self.dim(0xFFE060, pulse)
            if self.column is not None:
                out[self.column] = 0xFFE060
            if self.hint is not None and self.hint >= 0 and f // 6 % 2:
                out[self.hint % 8] = out[8 + self.hint // 8] = 0xFFFFFF
        hw.leds(out)

    # ---- pictures ----
    def paint_sky(self):
        g = self.sky
        for i, c in enumerate((1, 2, 8, 14, 15)):   # evening
            g.rect(0, i * 48, W, 48, c)
            if i:
                for k in range(1, 8):
                    g.dither(k / 8)
                    g.rect(0, i * 48 - 24 + k * 3, W, 3, c)
                g.dither(1)
        for i in range(60):
            g.pset((i * 83 + 17) % W, (i * 37 + 5) % 70, (7, 15, 6)[i % 3])
        g.dither(0.5)
        g.circ(262, 118, 40, 10)
        g.dither(1)
        g.circ(262, 118, 30, 10)
        for i in range(24):                         # the campus at sunset
            h = (20, 34, 26, 44, 30, 22, 38, 28)[i % 8]
            g.rect(i * 14, H - h - 26, 15, h + 26, 2 if i % 3 else 1)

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

    def shadowed(self, x, y, s, c, k=1, center=False):
        self.text(x + k, y + k, s, 1, k, center)
        self.text(x, y, s, c, k, center)

    def portrait(self, x, y):
        pyxel.blt(x, y, self.face, self.mood * PW_, 0, PW_, PH, KEY)

    def draw(self):
        pyxel.blt(0, 0, self.sky, 0, 0, W, H)
        if self.state == "pick":
            self.draw_pick()
        else:
            self.draw_game()
        hw.draw_leds()

    def draw_speech(self, x, y, w, h):
        pyxel.rect(x, y, w, h, 0)
        pyxel.rectb(x, y, w, h, 7)
        n, rows, left = (w - 10) // 8, [""], self.typed
        for word in self.speech.split(" "):
            if len(rows[-1]) + len(word) > n:
                rows.append("")
            rows[-1] += word + " "
        top = y + (h - 10 * len(rows)) // 2 + 1
        for i, row in enumerate(rows):
            self.text(x + 6, top + i * 10, row[:max(0, left)], 7)
            left -= len(row)

    def draw_pick(self):
        name, title, stars, plays = self.who[:4]
        pyxel.dither(0.5)
        pyxel.elli(118, 172, 180, 26, 0)
        pyxel.dither(1)
        self.portrait(150 + self.slide, 40)
        self.shadowed(10, 8, "GAL REVERSI", 7, 2)
        self.shadowed(10, 28, "TWILIGHT", 15, 2)
        self.shadowed(12, 72, title, 10, 2)
        self.shadowed(12, 94, "*" * stars, 10)
        cut = plays.rfind(" ", 0, 17) if len(plays) > 16 else len(plays)
        self.shadowed(12, 110, plays[:cut], 7)
        self.shadowed(12, 122, plays[cut + 1:], 7)
        if name in self.wins:
            self.shadowed(12, 150, "YOU WON", 11)
        for i in range(6):
            pyxel.rect(12 + i * 12, 168, 9, 5, 7 if i == self.pick else 13)
        self.draw_speech(6, 190, 308, 30)
        if pyxel.frame_count // 14 % 2:
            self.shadowed(W // 2, 226, "LEFT / RIGHT: WHO    A: PLAY", 7, 1, True)

    def disc(self, x, y, side, turn=None):
        """side 1 = you (black), 2 = her (white). turn: 0..11 while it flips."""
        w = 9.0
        if turn is not None:
            if turn < 0:
                side = 3 - side
            else:
                w = 9 * abs(math.cos(turn / 11 * math.pi))
                if turn < 5.5:
                    side = 3 - side
                y -= 5 * math.sin(turn / 11 * math.pi)
        w = max(1, w)
        a, b, c = (0, 5, 1) if side == 1 else (7, 6, 13)
        pyxel.elli(x - w, y - 8, w * 2 + 1, 19, c)
        pyxel.elli(x - w, y - 9, w * 2 + 1, 18, a)
        if w > 5:
            pyxel.elli(x - w * 0.6, y - 7, w * 0.9, 5, b if side == 1 else 7)

    def draw_game(self):
        size = CELL * 8
        pyxel.rect(BX - 4, BY - 4, size + 9, size + 9, 4)
        pyxel.rectb(BX - 4, BY - 4, size + 9, size + 9, 9)
        pyxel.rect(BX, BY, size, size, 3)
        for i in range(9):
            pyxel.line(BX + i * CELL, BY, BX + i * CELL, BY + size, 1)
            pyxel.line(BX, BY + i * CELL, BX + size, BY + i * CELL, 1)
        for x in (2, 6):
            for y in (2, 6):
                pyxel.circ(BX + x * CELL, BY + y * CELL, 2, 1)
        anim = {q: (t, to) for q, t, to in self.turning}
        mine = legal(self.me, self.her) if self.black and not self.turning and self.state == "play" else 0
        if self.column is not None and mine:
            pyxel.dither(0.5)
            pyxel.rect(BX + self.column * CELL + 1, BY + 1, CELL - 1, size - 1, 11)
            pyxel.dither(1)
        for q in range(64):
            x, y = BX + q % 8 * CELL + CELL // 2, BY + q // 8 * CELL + CELL // 2
            if (self.me | self.her) >> q & 1:
                t, to = anim.get(q, (None, 1 if self.me >> q & 1 else 2))
                self.disc(x, y, to, t)
                if q == self.last:
                    pyxel.circ(x, y, 2, 8)
            elif mine >> q & 1:
                pyxel.circ(x, y, 3, 11)
                pyxel.circ(x, y, 1, 7)
        if mine:
            x, y = BX + self.cx * CELL, BY + self.cy * CELL
            for d in range(2):
                pyxel.rectb(x + d, y + d, CELL + 1 - 2 * d, CELL + 1 - 2 * d, 10)
            q = self.cy * 8 + self.cx
            if mine >> q & 1 and pyxel.frame_count // 8 % 2:
                for s in squares(flips(self.me, self.her, q)):
                    pyxel.rectb(BX + s % 8 * CELL + 3, BY + s // 8 * CELL + 3, CELL - 5, CELL - 5, 10)
        # her side
        bob = int(1.5 * math.sin(pyxel.frame_count * 0.05))
        self.portrait(PX, PY + bob)
        pyxel.rect(PX, PY + PH, PW_, 52, 0)
        name = self.who[1]
        self.text(PX + 6, PY + PH + 5, name, 10)
        a, b = count(self.me), count(self.her)
        self.disc(PX + 12, PY + PH + 32, 1)
        pyxel.ellib(PX + 3, PY + PH + 23, 19, 18, 13)
        self.text(PX + 24, PY + PH + 25, f"{a}", 7, 2)
        self.disc(PX + 70, PY + PH + 32, 2)
        self.text(PX + 82, PY + PH + 25, f"{b}", 7, 2)
        pyxel.rect(PX + 2, PY + PH + 46, PW_ - 4, 4, 7)
        pyxel.rect(PX + 2, PY + PH + 46, (PW_ - 4) * a / max(1, a + b), 4, 5)
        self.draw_speech(0, 217, W, 23)
        turn = "YOUR TURN" if self.black else "THINKING"
        if self.state == "play":
            self.shadowed(6, 5, turn, 7 if self.black else 14)
            self.shadowed(100, 5, "X HINT  B BACK", 6)
        else:
            s = "YOU WIN" if a > b else "SHE WINS" if a < b else "DRAW"
            y = BY + 70
            pyxel.dither(0.75)
            pyxel.rect(BX, y - 10, size, 62, 0)
            pyxel.dither(1)
            self.text(BX + size // 2, y, s, 10 if a > b else 14, 3 if len(s) < 8 else 2, True)
            if pyxel.frame_count // 14 % 2 and self.t > 40:
                self.text(BX + size // 2, y + 36, "A: AGAIN", 7, 1, True)


Game()
