"""KNOB BREAKER - brick breaking with real knobs.

A game for RETRO GAME PAD 16, made with Pyxel. FX 1 moves the bat and FX 2
tilts it. Lit pads are thunder: hit one to strike the bricks above it. With
two players, each takes a knob. No NumPy: plain Python and Pyxel only.

MIT License (c) 2026 haruka_apps
"""
import math

import pyxel

import pad16 as hw

W, H = 320, 240
TOP = 16
BW, BH = 32, 11                         # a brick
COLS = 10
PICTURES = (                            # . none, 1-6 colors, # needs two hits, * thunder
    ("1111111111", "22222*2222", "3333333333", "4444444444", "55*5555*55"),
    ("..1....1..", "...1111...", "..11*111..", ".1#1111#1.", "1111*11111", "1.111111.1", "1.1....1.1"),
    ("...6666...", ".66666666.", ".6#66#666.", ".66666666.", ".666*6666.", ".66666666.", ".6.66.66.6"),
    ("44......44", "4444*.4444", "4444444444", ".44444444.", "..444*44..", "...4444...", "....44...."),
    ("#5#5#5#5#5", "5555*55555", "3#3#3#3#3#", "33333*3333", "2222222222", "1*111111*1"),
)
COLOR = {"1": 8, "2": 9, "3": 10, "4": 14, "5": 12, "6": 11, "#": 13, "*": 7}
TILT = 9                                # degrees for one click of FX 2


class Ball:
    def __init__(self, x, y, vx, vy):
        self.x, self.y, self.vx, self.vy = x, y, vx, vy
        self.trail = []
        self.last = 0                   # who hit it: 0 bottom, 1 top


class Bat:
    def __init__(self, y):
        self.x = self.to = W / 2
        self.y, self.tilt, self.half, self.glow = y, 0, 26, 0

    def move(self, d):
        self.to = max(self.half - 6, min(W - self.half + 6, self.to + d))

    def ends(self):
        a = math.radians(self.tilt * TILT)
        dx, dy = self.half * math.cos(a), self.half * math.sin(a)
        return self.x - dx, self.y - dy, self.x + dx, self.y + dy


class Game:
    def __init__(self):
        pyxel.init(W, H, title="KNOB BREAKER", fps=60, quit_key=pyxel.KEY_NONE)
        self.font = pyxel.Font("haruka_apps_8.bdf")
        self.big = pyxel.Image(W, 8)
        self.make_sounds()
        self.best, self.state, self.t = 0, "title", 0
        self.players, self.score, self.points = 1, 0, [0, 0]
        self.setup(0)
        pyxel.run(self.update, self.draw)

    def make_sounds(self):
        s = pyxel.sounds
        for c in pyxel.channels:
            c.gain = 0.3
        for i, n in enumerate(("d2", "f2", "g2", "a2", "c3", "d3", "f3", "g3", "a3", "c4", "d4", "f4", "g4")):
            s[i].set(n, "p", "5", "f", 7)
        s[20].set("d2", "t", "6", "f", 6)                   # bat
        s[21].set("a1", "t", "5", "f", 5)                   # wall
        s[22].set("f4c4g3d3a2", "n", "77654", "nnnnf", 4)   # thunder
        s[23].set("a2f2d2a1", "s", "6", "nnnf", 9)          # lost ball
        s[24].set("d3f3a3d4f4a4", "p", "6", "nnnnnf", 6)    # next picture
        s[25].set("a3d4", "p", "6", "nf", 6)                # a pad is charged

    def setup(self, level):
        self.level = level
        self.bats = [Bat(222), Bat(28)]
        self.balls, self.bits, self.bolts = [], [], []
        self.stuck, self.turn = 0, 0
        self.charged = [False] * 16
        self.bricks = {}
        self.chain = 0
        if self.players == 1:
            for r, row in enumerate(PICTURES[level % len(PICTURES)]):
                for c, k in enumerate(row):
                    if k != ".":
                        self.bricks[(c, r)] = [k, 2 if k == "#" else 1]
            for i in (1, 6):
                self.charged[8 + i] = True
        else:
            for r in range(4):
                for c in range(COLS):
                    self.bricks[(c, r)] = [str(1 + (c + r) % 6), 1]
        self.y0 = 34 if self.players == 1 else 120 - 2 * BH
        self.speed = 2.5 + level * 0.2

    def start(self, players):
        self.players, self.state = players, "play"
        self.score, self.lives, self.points = 0, 3, [0, 0]
        self.setup(0)

    # ---- every frame ----
    def update(self):
        hw.update()
        self.t += 1
        self.effects()
        if self.state != "play":
            if self.t > 30:
                if hw.hit("B"):
                    self.start(2)
                elif hw.hit("A") or hw.hit("PLAY") or hw.hit("FX1") or hw.pads_hit:
                    self.start(1)
            self.lights()
            return
        a, b = self.bats
        a.move(hw.turn[0] * 13 + 5 * (hw.held("RIGHT") - hw.held("LEFT")))
        if self.players == 1:
            a.tilt = max(-4, min(4, a.tilt + hw.turn[1] + hw.hit("A") - hw.hit("Y")))
            if hw.hit("FX2"):
                a.tilt = 0
        else:
            b.move(hw.turn[1] * 13 + 5 * (hw.held("A") - hw.held("Y")))
        for bat in self.bats:
            bat.x += (bat.to - bat.x) * 0.45
            bat.glow = max(0, bat.glow - 1)
        if not self.balls:
            self.stuck += 1
            if self.stuck > 100 or hw.hit("FX1") or hw.hit("PLAY") or hw.hit("UP") or hw.hit("B"):
                self.serve()
        for i in hw.pads():
            self.thunder(i)
        for ball in list(self.balls):
            for _ in range(2):
                if ball in self.balls:
                    self.move(ball, 0.5)
        if self.players == 1 and 0 < len(self.bricks) <= 3 and self.t % 120 == 0:
            for c, r in self.bricks:            # the last few: light the pads under them
                i = 8 + min(7, (c * BW + BW // 2) // 40)
                if not self.charged[i]:
                    self.charged[i] = True
                    pyxel.play(3, 25)
        if self.players == 1 and not self.bricks:
            pyxel.play(3, 24)
            self.score += 500
            keep = self.charged[:]
            self.setup(self.level + 1)
            self.charged = [x or y for x, y in zip(keep, self.charged)]
        self.lights()

    def serve(self):
        d = pyxel.rndf(-0.5, 0.5)
        if self.players == 1 or self.turn == 0:
            self.balls.append(Ball(self.bats[0].x, self.bats[0].y - 8, self.speed * d, -self.speed))
        else:
            self.balls.append(Ball(self.bats[1].x, self.bats[1].y + 8, self.speed * d, self.speed))
            self.balls[-1].last = 1
        self.stuck, self.chain = 0, 0

    def move(self, b, k):
        ox, oy = b.x, b.y
        b.x += b.vx * k
        b.y += b.vy * k
        if b.x < 3 or b.x > W - 4:
            b.x = max(3, min(W - 4, b.x))
            b.vx = -b.vx
            pyxel.play(1, 21)
        if self.players == 1 and b.y < TOP + 3:
            b.y = TOP + 3
            b.vy = abs(b.vy)
            pyxel.play(1, 21)
        c, r = int(b.x // BW), int((b.y - self.y0) // BH)
        if (c, r) in self.bricks:
            pc, pr = int(ox // BW), int((oy - self.y0) // BH)
            if pr != r or pc == c:
                b.vy = -b.vy
            if pc != c:
                b.vx = -b.vx
            b.x, b.y = ox, oy
            self.hit_brick(c, r, b)
        for n in range(self.players):
            self.bounce(b, self.bats[n], n)
        if b.y > H + 6 or b.y < -6:
            self.lost(b)

    def bounce(self, b, bat, n):
        toward = b.vy > 0 if n == 0 else b.vy < 0
        if not toward or abs(b.y - bat.y) > 26:
            return
        x0, y0, x1, y1 = bat.ends()
        if not min(x0, x1) - 4 <= b.x <= max(x0, x1) + 4:
            return
        k = (b.x - x0) / (x1 - x0)
        line = y0 + (y1 - y0) * k
        if (n == 0 and line - 5 <= b.y <= line + 7) or (n == 1 and line - 7 <= b.y <= line + 5):
            speed = min(5.2, math.hypot(b.vx, b.vy) * 1.015)
            a = math.radians(-90 + (k - 0.5) * 100 + bat.tilt * TILT * 1.4)     # where it lands decides the way
            a = max(math.radians(-165), min(math.radians(-15), a))
            b.vx = speed * math.cos(a)
            b.vy = speed * math.sin(a) * (1 if n == 0 else -1)
            b.y = line - 6 if n == 0 else line + 6
            b.last, bat.glow = n, 10
            self.chain = 0
            pyxel.play(1, 20)

    def hit_brick(self, c, r, ball=None):
        br = self.bricks[(c, r)]
        br[1] -= 1
        x, y = c * BW + BW // 2, self.y0 + r * BH + BH // 2
        if br[1] > 0:
            pyxel.play(2, 0)
            return
        del self.bricks[(c, r)]
        self.chain += 1
        self.score += 10 * min(8, self.chain)
        pyxel.play(2, min(12, self.chain - 1))
        for k in range(7):
            self.bits.append([x + pyxel.rndi(-12, 12), y, pyxel.rndf(-1, 1), pyxel.rndf(-1.4, 0.4), 24, COLOR[br[0]]])
        if br[0] == "*":
            free = [i for i in range(16) if not self.charged[i]]
            for _ in range(2):
                if free:
                    self.charged[free.pop(pyxel.rndi(0, len(free) - 1))] = True
            pyxel.play(3, 25)
        elif self.players == 1 and len(self.balls) < 3 and ball and pyxel.rndi(0, 17) == 0:
            self.balls.append(Ball(ball.x, ball.y, -ball.vx, ball.vy))

    def thunder(self, i):
        if self.players == 2 or not self.charged[i]:
            return
        self.charged[i] = False
        x = i % 8 * 40 + 20
        self.bolts.append([x, 14])
        pyxel.play(3, 22)
        for c, r in sorted(self.bricks, key=lambda q: -q[1]):
            if abs(c * BW + BW / 2 - x) < 28:
                self.bricks[(c, r)][1] = 1
                self.hit_brick(c, r)

    def lost(self, b):
        self.balls.remove(b)
        if self.players == 2:
            who = 1 if b.y > H else 0       # the other side scores
            self.points[who] += 1
            self.turn = 1 - who
            pyxel.play(3, 24 if self.points[who] >= 8 else 23)
            if self.points[who] >= 8:
                self.state, self.t = "over", 0
            elif len(self.bricks) < 12:
                for c in range(COLS):
                    self.bricks[(c, pyxel.rndi(0, 3))] = [str(1 + c % 6), 1]
            return
        if self.balls:
            return
        self.lives -= 1
        pyxel.play(3, 23)
        if self.lives <= 0:
            self.state, self.t = "over", 0
            self.best = max(self.best, self.score)

    def effects(self):
        for b in self.balls:
            b.trail = b.trail[-9:] + [(b.x, b.y)]
        for p in self.bits:
            p[0] += p[2]
            p[1] += p[3]
            p[3] += 0.08
            p[4] -= 1
        self.bits = [p for p in self.bits if p[4] > 0][-90:]
        for z in self.bolts:
            z[1] -= 1
        self.bolts = [z for z in self.bolts if z[1] > 0]

    # ---- lights ----
    @staticmethod
    def dim(c, k):
        k = max(0.0, min(1.0, k))
        return sum(int((c >> s & 255) * k) << s for s in (0, 8, 16))

    def lights(self):
        t = pyxel.frame_count
        out = [0] * 16
        if self.state == "title":
            for i in range(16):                 # a light runs back and forth like the ball
                p = abs((t * 0.11) % 14 - 7)
                q = abs((t * 0.07) % 2 - 1)
                d = abs(i % 8 - p) + 2 * abs(i // 8 - q)
                out[i] = self.dim((0x40D8A0, 0xE8186C)[i // 8], 1 - d * 0.6)
        elif self.players == 2:                 # score lamps
            for n in range(2):
                for i in range(self.points[n]):
                    k = 1.0 if self.points[n] < 8 or t // 6 % 2 else 0.1
                    out[(8 if n == 0 else 0) + i] = self.dim(0xE8186C if n == 0 else 0x5080FF, k)
        else:
            for i in range(16):
                if self.charged[i]:
                    out[i] = self.dim(0xF0C040, 0.7 + 0.3 * math.sin(t * 0.12 + i))
            for x, k in self.bolts:
                out[x // 40] = out[8 + x // 40] = self.dim(0xFFFFFF, k / 14)
            for b in self.balls:                # the ball passes under your fingers
                i = max(0, min(7, int(b.x / 40))) + (8 if b.y > 128 else 0)
                if not out[i]:
                    out[i] = self.dim(0x40D8A0, 0.35)
        hw.leds(out)

    # ---- pictures ----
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

    def draw_bat(self, bat, c, up):
        x0, y0, x1, y1 = bat.ends()
        hot = 7 if bat.glow else c
        for d in range(5):
            pyxel.line(x0, y0 + d * up, x1, y1 + d * up, hot if d < 3 else (2 if c == 8 else 5))
        for x, y in ((x0, y0), (x1, y1)):
            pyxel.circ(x, y + 2 * up, 3, 7)
        pyxel.circ(bat.x, bat.y + 6 * up, 5, 13)            # the knob it hangs on
        a = math.radians(bat.to * 2.2)
        pyxel.line(bat.x, bat.y + 6 * up, bat.x + 4 * math.cos(a), bat.y + 6 * up + 4 * math.sin(a), 0)

    def draw(self):
        pyxel.cls(0)
        for i in range(9):                      # quiet lines behind
            pyxel.line(i * 40, TOP, i * 40, H, 1)
        for i in range(6):
            pyxel.line(0, TOP + 28 + i * 40, W, TOP + 28 + i * 40, 1)
        for (c, r), (k, hp) in self.bricks.items():
            x, y, col = c * BW, self.y0 + r * BH, COLOR[k]
            pyxel.rect(x + 1, y + 1, BW - 2, BH - 2, col)
            pyxel.line(x + 1, y + BH - 2, x + BW - 2, y + BH - 2, 2 if col in (8, 14, 9) else 5)
            pyxel.line(x + 2, y + 2, x + BW - 4, y + 2, 7)
            if k == "#":
                if hp == 1:
                    pyxel.line(x + 8, y + 1, x + 14, y + 5, 0)
                    pyxel.line(x + 14, y + 5, x + 11, y + 9, 0)
                else:
                    for d in (5, BW - 7):
                        pyxel.rect(x + d, y + 4, 2, 3, 5)
            elif k == "*":
                pyxel.tri(x + 17, y + 1, x + 11, y + 6, x + 17, y + 6, 9)
                pyxel.tri(x + 14, y + 9, x + 20, y + 4, x + 14, y + 4, 9)
        for x, k in self.bolts:
            px, py = x, H - 14
            while py > TOP:
                qx, qy = x + pyxel.rndi(-9, 9), py - 14
                for d in range(-2, 3):
                    pyxel.line(px + d, py, qx + d, qy, 7 if abs(d) < 2 else 10)
                px, py = qx, qy
        for p in self.bits:
            pyxel.rect(p[0], p[1], 2, 2, p[5])
        for b in self.balls:
            for n, (x, y) in enumerate(b.trail):
                if n % 2 == 0:
                    pyxel.circ(x, y, n * 0.35, 5 if n < 6 else 12)
            pyxel.circ(b.x, b.y, 4, 7)
        self.draw_bat(self.bats[0], 8, 1)
        if self.players == 2:
            self.draw_bat(self.bats[1], 12, -1)
        if self.state == "play" and not self.balls:
            bat = self.bats[0 if self.players == 1 else self.turn]
            up = -1 if bat is self.bats[0] else 1
            pyxel.circ(bat.x, bat.y + 8 * up, 4, 7)
        pyxel.rect(0, 0, W, 13, 0)
        if self.players == 1:
            self.text(6, 3, f"SCORE {self.score:06d}", 7)
            if self.state == "play":
                self.text(140, 3, f"PICTURE {self.level + 1}", 11)
                for i in range(self.lives):
                    pyxel.circ(W - 10 - i * 12, 6, 4, 8)
            else:
                self.text(212, 3, f"BEST {self.best:06d}", 10)
        else:
            self.text(6, 3, f"FX 1  {self.points[0]}", 8)
            self.text(W - 62, 3, f"FX 2  {self.points[1]}", 12)
            self.text(W // 2, 3, "FIRST TO 8", 13, 1, True)
        if self.state != "play":
            self.panel()
        hw.draw_leds()

    def panel(self):
        y = 112
        pyxel.dither(0.8)
        pyxel.rect(0, y - 10, W, 104, 0)
        pyxel.dither(1)
        if self.state == "title":
            self.text(W // 2, y, "KNOB BREAKER", 10, 3, True)
            self.text(W // 2, y + 34, "FX 1 MOVES   FX 2 TILTS", 7, 1, True)
            self.text(W // 2, y + 47, "LIT PADS ARE THUNDER", 10, 1, True)
        elif self.players == 2:
            self.text(W // 2, y, "FX 1 WINS" if self.points[0] >= 8 else "FX 2 WINS", 8 if self.points[0] >= 8 else 12, 3, True)
        else:
            self.text(W // 2, y, "GAME OVER", 8, 3, True)
            self.text(W // 2, y + 36, f"SCORE {self.score}", 7, 1, True)
        self.text(W // 2, y + 64, "A: ONE PLAYER", 11, 1, True)
        self.text(W // 2, y + 77, "B: TWO PLAYERS, A KNOB EACH", 12, 1, True)


Game()
