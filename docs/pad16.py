"""RETRO GAME PAD 16 - the buttons, knobs and lights of the board.

The same file everywhere: on the board the firmware reads the parts
(module _pad16), in a browser the board is drawn by the web page (board.js),
and on a computer the keyboard is used and the lights are a strip on the
screen.

MIT License (c) 2026 haruka_apps. Unofficial; not affiliated with Pyxel.
"""
import sys

import pyxel

BUTTONS = ("PLAY", "REC", "ONE_SHOT", "LOOP", "EDIT", "DEL", "BANK_A", "BANK_B", "BANK_C", "BANK_D",
           "UP", "DOWN", "LEFT", "RIGHT", "A", "B", "X", "Y", "FX1", "FX2")
_BIT = {n: 1 << i for i, n in enumerate(BUTTONS)}
WEB = sys.platform == "emscripten"
_b = None                               # the firmware's part
if not WEB:
    try:
        import _pad16 as _b
    except ImportError:
        pass
BOARD = _b is not None and _b.present()
FPS = 60 if _b is None else 30
LATENCY = 0.075 if WEB else 0.012 if BOARD else 0.03   # how late the sound is heard (rough)
MIC_NOTE = "THE SOUND STAYS IN THIS PAGE" if WEB else "THE SOUND STAYS IN HERE"

pads_held = pads_hit = _held = _hit = 0
pads_heard = 0                          # pads whose sound has started already
turn = [0, 0]                           # knob clicks since the last frame
volume = 1.0 if BOARD else 0.8          # (the slider of the board works by itself)
_leds = None
_near = {}                              # color of a light -> color of the screen
_mic = "off"

if WEB:
    from js import rgp
elif not BOARD:
    _P = [getattr(pyxel, "KEY_" + k) for k in "QWERTYUIASDFGHJK"]
    _K = dict(PLAY=pyxel.KEY_SPACE, REC=pyxel.KEY_RETURN, ONE_SHOT=pyxel.KEY_Z, LOOP=pyxel.KEY_X, EDIT=pyxel.KEY_C,
              DEL=pyxel.KEY_V, BANK_A=pyxel.KEY_1, BANK_B=pyxel.KEY_2, BANK_C=pyxel.KEY_3, BANK_D=pyxel.KEY_4,
              UP=pyxel.KEY_UP, DOWN=pyxel.KEY_DOWN, LEFT=pyxel.KEY_LEFT, RIGHT=pyxel.KEY_RIGHT,
              A=pyxel.KEY_N, B=pyxel.KEY_M, X=pyxel.KEY_COMMA, Y=pyxel.KEY_PERIOD, FX1=pyxel.KEY_5, FX2=pyxel.KEY_6)
    _G = dict(A="A", B="B", X="X", Y="Y", PLAY="START", EDIT="BACK", UP="DPAD_UP", DOWN="DPAD_DOWN", LEFT="DPAD_LEFT",
              RIGHT="DPAD_RIGHT")
    _G = {n: getattr(pyxel, "GAMEPAD1_BUTTON_" + b) for n, b in _G.items()}
    # The firmware without the board: buttons of its page are keys for Pyxel, too. They are not these keys here.
    _TWICE = dict(A=("PLAY", "REC", "ONE_SHOT"), B=("LOOP",), X=("EDIT",), Y=("DEL",), PLAY=("REC",))


def update():
    """Read everything once per frame."""
    global pads_held, pads_hit, pads_heard, _held, _hit, volume
    if BOARD:
        pads_held, pads_hit, _held, _hit, turn[0], turn[1], pads_heard = _b.poll()
        return
    if WEB:
        v = rgp.poll().split()
        pads_held, pads_hit, _held, _hit, turn[0], turn[1] = (int(x) for x in v[:6])
        volume = float(v[6])
        return
    pads_held = sum(1 << i for i, k in enumerate(_P) if pyxel.btn(k))
    pads_hit = sum(1 << i for i, k in enumerate(_P) if pyxel.btnp(k))
    _held = sum(_BIT[n] for n, k in _K.items() if pyxel.btn(k))
    _hit = sum(_BIT[n] for n, k in _K.items() if pyxel.btnp(k))
    if _b:
        held, hit_ = _b.poll()[2:4]
        for n, keys in _TWICE.items():
            if (held | hit_) & _BIT[n]:
                for k in keys:
                    _held &= ~_BIT[k]
                    _hit &= ~_BIT[k]
        _held |= held
        _hit |= hit_
    else:
        for n, b in _G.items():
            _held |= _BIT[n] * pyxel.btn(b)
            _hit |= _BIT[n] * pyxel.btnp(b)
    for i, (a, b) in enumerate(((pyxel.KEY_LEFTBRACKET, pyxel.KEY_RIGHTBRACKET), (pyxel.KEY_MINUS, pyxel.KEY_EQUALS))):
        turn[i] = pyxel.btnp(b, 12, 4) - pyxel.btnp(a, 12, 4)
    volume = min(1.0, max(0.0, volume + 0.02 * (pyxel.btn(pyxel.KEY_0) - pyxel.btn(pyxel.KEY_9))))


def held(name=None):
    """Is this button down? (No name: is any?)"""
    return bool(_held if name is None else _held & _BIT[name])


def hit(name):
    return bool(_hit & _BIT[name])


def pads():
    """Pads hit in this frame."""
    return [i for i in range(16) if pads_hit >> i & 1]


def pad(i):
    return bool(pads_held >> i & 1)


def leds(colors):
    """16 colors, 0xRRGGBB, for the lights under the pads."""
    global _leds
    if colors == _leds:
        return
    _leds = list(colors)
    if BOARD:
        _b.lights(_leds)
    elif WEB:
        rgp.leds("".join(f"{c:06x}" for c in colors))


def draw_leds():
    """Without a board: show the 16 lights in the last lines of the screen."""
    if WEB or BOARD or not _leds:
        return
    for i, c in enumerate(_leds):
        c &= 0xE0E0E0
        if c not in _near:
            _near[c] = min(range(16), key=lambda k: sum(abs((pyxel.colors[k] >> s & 255) - (c >> s & 255)) for s in (0, 8, 16)))
        pyxel.rect(i * 20 + 1, 237, 18, 3, _near[c])


def power_note():
    """What is wrong with the batteries, or ''. Only the board can tell."""
    return ("", "OLD AND NEW BATTERIES MIXED", "BATTERIES ARE LOW", "BATTERIES ARE EMPTY", "TOO HOT: LET IT COOL DOWN")[
        _b.power()[0] if BOARD else 0]


# ---- microphone (or, on the board, a cable in AUDIO IN) ---------------------
def mic_open():
    global _mic
    if WEB:
        rgp.micOpen()
    elif BOARD:
        _b.mic(1)
        _mic = "ready"
    return WEB or BOARD


def mic_state():
    """'off', 'ask', 'ready', 'no'"""
    return str(rgp.micState) if WEB else _mic if BOARD else "no"


def mic_level():
    return float(rgp.micLevel()) if WEB else _b.mic_level() if BOARD else 0.0


def mic_start():
    if WEB:
        rgp.micStart()
    elif BOARD:
        _b.mic(2)


def mic_stop():
    """Returns 16-bit mono bytes at 22,050 Hz. (The board keeps them itself.)"""
    if BOARD:
        _b.mic(1)
    return rgp.micStop().to_bytes() if WEB else b""


def mic_close():
    global _mic
    if WEB:
        rgp.micClose()
    elif BOARD:
        _b.mic(0)
        _mic = "off"
