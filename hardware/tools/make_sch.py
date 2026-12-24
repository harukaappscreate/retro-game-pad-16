# 回路図（KiCad 7 形式）を、ブロックごとのシートに分けて作る。最初のページは構成図
#   - ピンから短い線を出して、その先にラベル（ほかのシートとつながるものはグローバルラベル）
#   - GND は GND の記号
import uuid, copy, json
from sexp import *
import libinfo, design

PROJ = 'retro-game-pad-16'
OUT = '../'
G = 2.54
import random as _r; _R=_r.Random(16)
def U(): return str(uuid.UUID(int=_R.getrandbits(128),version=4))   # 毎回同じ番号になる
def snap(v, g=1.27): return round(v / g) * g
def S(x): return Sym(x)
def font(sz=1.27, extra=None, bold=False):
    f = [S('font'), [S('size'), sz, sz]]
    if bold: f.append(S('bold'))
    e = [S('effects'), f]
    if extra: e += extra
    return e

_nl = parse(open(OUT + 'lib/NeoParts.kicad_sym').read())[0]
def get_sym(libname, name):
    if libname == 'NeoParts': return copy.deepcopy(next(s for s in find(_nl, 'symbol') if s[1] == name))
    return copy.deepcopy(libinfo.resolve(libname, name))

def sym_extent(sym):
    ps = libinfo.pins(sym); xs = [p['x'] for p in ps]; ys = [p['y'] for p in ps]
    def walk(x):
        for e in x:
            if isinstance(e, list) and e:
                if e[0] == 'rectangle':
                    for k in ('start', 'end'): q = find1(e, k); xs.append(float(q[1])); ys.append(float(q[2]))
                elif e[0] == 'polyline':
                    for q in find(find1(e, 'pts'), 'xy'): xs.append(float(q[1])); ys.append(float(q[2]))
                elif e[0] == 'symbol': walk(e)
    walk(sym)
    if not xs: return (-2.54, -2.54, 2.54, 2.54)
    return (min(xs), min(ys), max(xs), max(ys))

# ---------- シート ----------
SHEETS = [
    ('BAT', 'Battery', 'battery', 'Battery: 4 x AAA, reverse / over-voltage / short protection, USB-battery switchover, one-by-one cell monitor', (255, 236, 214)),
    ('PWR', 'Power', 'power', 'Power: USB-C input, 5 V buck-boost, 3.3 V buck, 1.8 V LDO', (255, 236, 214)),
    ('MCU', 'MCU', 'mcu', 'MCU: ESP32-S3-WROOM-1-N16R8, BOOT / RESET, test points', (222, 236, 255)),
    ('LCD', 'LCD', 'lcd', 'LCD: NHD-2.8-240320AF-CSXP-F (ST7789VI, 4-wire SPI) and backlight switch', (226, 247, 230)),
    ('AUDIO', 'Audio', 'audio', 'Audio: TLV320AIC3100 codec, microphone, AUDIO IN, PHONES, speaker', (247, 230, 247)),
    ('SD', 'microSD', 'sd', 'microSD: SDMMC 1-bit (or SPI), all lines pulled up', (255, 250, 214)),
    ('PADS', 'Pads', 'pads', 'Pads: 16 key switches and 16 RGB LEDs (LED power is off until the firmware turns it on)', (247, 230, 247)),
    ('KEYS', 'Keys', 'keys', 'Keys: 10 function keys, D-pad, A / B / X / Y, 2 encoders, volume slider, 3 x 16-bit I/O expanders', (236, 236, 236)),
    ('MECH', 'Mechanical', 'mech', 'Mechanical: M3 legs and speaker', (236, 236, 236)),
]
root_uuid = U()
sheet_uuid = {b: U() for b, *_ in SHEETS}

# どのネットがどのシートに出てくるか
net_sheets = {}
for Pt in design.PARTS:
    for n in Pt['pins'].values():
        if n: net_sheets.setdefault(n, set()).add(Pt['block'])
for n in design.PWR_FLAGS: net_sheets.setdefault(n, set()).add('MECH')

ANG_VEC = {0: (1, 0), 90: (0, -1), 180: (-1, 0), 270: (0, 1)}  # 画面の向き（90 = 上）
records = {}

def build_sheet(block, title, sheetname, fname, page):
    items = []; lib_symbols = [S('lib_symbols')]; seen = set(); pwr_n = [0]
    def add_lib(lib_id, sym):
        if lib_id not in seen:
            s = copy.deepcopy(sym); s[1] = lib_id; lib_symbols.append(s); seen.add(lib_id)
    path = '/' + root_uuid + '/' + sheet_uuid[block]
    def wire(x1, y1, x2, y2):
        items.append([S('wire'), [S('pts'), [S('xy'), x1, y1], [S('xy'), x2, y2]], [S('stroke'), [S('width'), 0], [S('type'), S('default')]], [S('uuid'), U()]])
    def label(net, x, y, ang):
        just = S('left') if ang in (0, 90) else S('right')
        if net == 'GND':
            sym = get_sym('power', 'GND'); add_lib('power:GND', sym)
            rot = {270: 0, 0: 90, 90: 180, 180: 270}[ang]
            pwr_n[0] += 1
            ref = f'#PWR_{block}_{pwr_n[0]:02d}'
            items.append([S('symbol'), [S('lib_id'), 'power:GND'], [S('at'), x, y, rot], [S('unit'), 1], [S('in_bom'), S('no')], [S('on_board'), S('no')], [S('dnp'), S('no')],
                          [S('uuid'), U()],
                          [S('property'), 'Reference', ref, [S('at'), x, y + 6, 0], font(extra=[S('hide')])],
                          [S('property'), 'Value', 'GND', [S('at'), x, y + 3.8, 0], font(1.0, extra=[S('hide')])],
                          [S('property'), 'Footprint', '', [S('at'), x, y, 0], font(extra=[S('hide')])],
                          [S('property'), 'Datasheet', '', [S('at'), x, y, 0], font(extra=[S('hide')])],
                          [S('pin'), '1', [S('uuid'), U()]],
                          [S('instances'), [S('project'), PROJ, [S('path'), path, [S('reference'), ref], [S('unit'), 1]]]]])
        elif len(net_sheets.get(net, ())) > 1:
            items.append([S('global_label'), net, [S('shape'), S('bidirectional')], [S('at'), x, y, ang], [S('fields_autoplaced')],
                          font(extra=[[S('justify'), just]]), [S('uuid'), U()],
                          [S('property'), 'Intersheetrefs', '${INTERSHEET_REFS}', [S('at'), x, y, 0], font(extra=[[S('justify'), just], S('hide')])]])
        else:
            items.append([S('label'), net, [S('at'), x, y, ang], [S('fields_autoplaced')], font(extra=[[S('justify'), just, S('bottom')]]), [S('uuid'), U()]])
    def place(Pt, X, Y, sym, show_val=True):
        lib_id = f"{Pt['lib']}:{Pt['sym']}"
        add_lib(lib_id, sym)
        ex = sym_extent(sym); sid = U()
        sides = {int((p['rot'] + 180) % 360) for p in libinfo.pins(sym)}
        if 0 in sides and Pt['pins']:
            h2 = 90 in sides; b2 = 270 in sides
            rp = (X + (ex[0] + 2.54 if ex[2] - ex[0] > 8 else 0), Y - ex[3] - (2.5 if ex[3] - ex[1] < 1 else 3.6)); vp = (rp[0], Y - ex[1] + (3.0 if ex[3] - ex[1] < 1 else 4.6))
            if h2: rp = (X + ex[0] + 2.54, Y - ex[3] + 1.0)
            if h2 or b2: vp = (X + 5, Y - ex[1] + 0.5) if b2 else (X + 5, Y - ex[1] + 3)
        else: rp = (X + ex[2] + 1.27, Y - ex[3] - 1.27); vp = (X + ex[2] + 1.27, Y - ex[1] + 2.54)
        inst = [S('symbol'), [S('lib_id'), lib_id], [S('at'), X, Y, 0], [S('unit'), 1],
                [S('in_bom'), S('no' if Pt.get('nobom') else 'yes')], [S('on_board'), S('yes')], [S('dnp'), S('no')], [S('uuid'), sid],
                [S('property'), 'Reference', Pt['ref'], [S('at'), *rp, 0], font(extra=[[S('justify'), S('left')]])],
                [S('property'), 'Value', Pt['value'], [S('at'), *vp, 0], font(extra=[[S('justify'), S('left')]])],
                [S('property'), 'Footprint', Pt['fp'], [S('at'), X, Y, 0], font(extra=[S('hide')])],
                [S('property'), 'Datasheet', '~', [S('at'), X, Y, 0], font(extra=[S('hide')])]]
        if Pt.get('mpn'): inst.append([S('property'), 'MPN', Pt['mpn'], [S('at'), X, Y, 0], font(extra=[S('hide')])])
        pins = libinfo.pins(sym)
        for p in pins: inst.append([S('pin'), p['num'], [S('uuid'), U()]])
        inst.append([S('instances'), [S('project'), PROJ, [S('path'), path, [S('reference'), Pt['ref']], [S('unit'), 1]]]])
        items.append(inst)
        done = set()
        for p in pins:
            px, py = X + p['x'], Y - p['y']
            key = (round(px, 2), round(py, 2))
            net = Pt['pins'].get(p['num'])
            if key in done: continue
            done.add(key)
            ang = int((p['rot'] + 180) % 360)
            dx, dy = ANG_VEC[ang]
            if net:
                L = 2.54
                ex_, ey_ = px + dx * L, py + dy * L
                wire(px, py, ex_, ey_)
                label(net, ex_, ey_, ang)
            elif p['type'] != 'no_connect':
                items.append([S('no_connect'), [S('at'), px, py], [S('uuid'), U()]])
        records[Pt['ref']] = dict(sheet=sheet_uuid[block], sym=sid, sheetname=sheetname, sheetfile=fname)
    PAPER = {'A4': (297, 210), 'A3': (420, 297), 'A2': (594, 420), 'A1': (841, 594)}
    todo = [p for p in design.PARTS if p['block'] == block]
    groups = []
    for p in todo:
        if not groups or groups[-1][0] != p['grp']: groups.append((p['grp'], []))
        groups[-1][1].append(p)
    def layout(bw):
        cy = 0; out = []; frames = []
        for title_, ps_ in groups:
            top = cy; cy += 9; cx = rh = 0; wmax = 0; row = []
            def flush():
                nonlocal row
                mu = max([r[5] for r in row] + [0])
                for r in row: out.append((r[0], r[1], r[2], cy + mu + r[4]))
                hh = mu + max([r[6] for r in row] + [0]); row = []; return hh
            for Pt in ps_:
                sym = get_sym(Pt['lib'], Pt['sym']); ex = sym_extent(sym); ps = libinfo.pins(sym)
                ln = lambda s: max([(len(Pt['pins'].get(p['num']) or '') if Pt['pins'].get(p['num']) != 'GND' else 2) for p in ps if int((p['rot'] + 180) % 360) == s] + [0])
                sides = {int((p['rot'] + 180) % 360) for p in ps}
                lm = 5 + 1.3 * ln(180) + (4 if ln(180) else 0); txt = 1.2 * max(len(Pt['ref']), len(Pt['value'])) + 3
                rm = 5 + 1.3 * ln(0) + 4 if 0 in sides else txt
                up = 5 + 1.3 * ln(90) + (4 if ln(90) else 0); dn = 6 + 1.3 * ln(270) + (4 if ln(270) else 0)
                w = max(ex[2] - ex[0] + lm + rm, (lm + txt + 6) if 0 in sides else 0) + 3
                if cx + w > bw - 6 and cx > 0: cy += flush(); cx = 0
                row.append((Pt, sym, cx + 3 + lm - ex[0], None, ex[3], up, ex[3] - ex[1] + dn)); cx += w; wmax = max(wmax, cx)
            cy += flush(); frames.append((title_, top, cy + 1, max(wmax + 6, len(title_) * 1.75 + 8))); cy += 5
        return out, frames, cy
    for paper, (pw_, ph_) in PAPER.items():
        plan, frames, tall = layout(pw_ - 45)
        if max(f[3] for f in frames) <= pw_ - 40 and tall + 33 + (22 if block == 'MECH' else 0) < ph_ - 13 - (0 if all(f[3] < pw_ - 145 for f in frames if f[2] + 33 > ph_ - 48) else 34): break
    x0, y0 = 22.86, 30.48
    for title_, t, b_, w_ in frames:
        items.append([S('text'), title_, [S('at'), x0 + 2, y0 + t + 5, 0], font(1.6, [[S('justify'), S('left'), S('bottom')]], bold=True), [S('uuid'), U()]])
        items.append([S('polyline'), [S('pts')] + [[S('xy'), a_, c_] for a_, c_ in ((x0, y0 + t), (x0 + w_, y0 + t), (x0 + w_, y0 + b_), (x0, y0 + b_), (x0, y0 + t))], [S('stroke'), [S('width'), 0.15], [S('type'), S('dash')]], [S('uuid'), U()]])
    for Pt, sym, X, Y in plan: place(Pt, snap(x0 + X, 1.27), snap(y0 + Y, 1.27), sym)
    cy, rh = tall, 0
    if block == 'MECH':
        fy = snap(y0 + cy + rh + 8, 2.54)
        for i, net in enumerate(design.PWR_FLAGS):
            sym = get_sym('power', 'PWR_FLAG'); add_lib('power:PWR_FLAG', sym)
            X = snap(32 + i * 27, 2.54); ref = f'#FLG0{i+1}'
            items.append([S('symbol'), [S('lib_id'), 'power:PWR_FLAG'], [S('at'), X, fy, 0], [S('unit'), 1], [S('in_bom'), S('no')], [S('on_board'), S('no')], [S('dnp'), S('no')],
                          [S('uuid'), U()],
                          [S('property'), 'Reference', ref, [S('at'), X, fy - 5, 0], font(extra=[S('hide')])],
                          [S('property'), 'Value', 'PWR_FLAG', [S('at'), X, fy - 3.8, 0], font(1.0)],
                          [S('property'), 'Footprint', '', [S('at'), X, fy, 0], font(extra=[S('hide')])],
                          [S('property'), 'Datasheet', '~', [S('at'), X, fy, 0], font(extra=[S('hide')])],
                          [S('pin'), '1', [S('uuid'), U()]],
                          [S('instances'), [S('project'), PROJ, [S('path'), path, [S('reference'), ref], [S('unit'), 1]]]]])
            wire(X, fy, X, fy + 2.54); label(net, X, fy + 2.54, 270)
    items.append([S('text'), title, [S('at'), 22.86, 22.86, 0], font(2.2, [[S('justify'), S('left'), S('bottom')]], bold=True), [S('uuid'), U()]])
    sch = [S('kicad_sch'), [S('version'), S('20230121')], [S('generator'), S('eeschema')], [S('uuid'), U()], [S('paper'), paper],
           [S('title_block'), [S('title'), 'RETRO GAME PAD 16 - ' + sheetname], [S('date'), '2026-12-24'], [S('rev'), '0.1'],
            [S('company'), 'haruka_apps'], [S('comment'), 1, 'Unofficial device for Pyxel - not built, not tested'], [S('comment'), 2, 'License: MIT (c) 2026 haruka_apps']],
           lib_symbols] + items
    open(OUT + fname, 'w').write(dump(sch) + '\n')

for page, (block, sheetname, short, title, color) in enumerate(SHEETS, start=2):
    build_sheet(block, title, sheetname, f'{PROJ}-{short}.kicad_sch', page)

# ---------- 最初のページ：構成図 ----------
items = []
def text(t, x, y, sz=1.8, bold=False, just='left'):
    items.append([S('text'), t, [S('at'), x, y, 0], font(sz, [[S('justify'), S(just), S('bottom')]], bold=bold), [S('uuid'), U()]])
def line(pts, w=0.4):
    items.append([S('polyline'), [S('pts')] + [[S('xy'), x, y] for x, y in pts], [S('stroke'), [S('width'), w], [S('type'), S('default')]], [S('uuid'), U()]])
def arrow(x1, y1, x2, y2, lab=None, both=False):
    line([(x1, y1), (x2, y2)])
    import math
    a = math.atan2(y2 - y1, x2 - x1)
    for (px, py, aa) in ([(x2, y2, a)] + ([(x1, y1, a + math.pi)] if both else [])):
        l = 2.5
        line([(px - l * math.cos(aa - 0.45), py - l * math.sin(aa - 0.45)), (px, py), (px - l * math.cos(aa + 0.45), py - l * math.sin(aa + 0.45))])
    if lab: text(lab, (x1 + x2) / 2 + 1.5, (y1 + y2) / 2 - 1.0, 1.6)

POS = {  # x, y, w, h
    'BAT': (35, 55, 78, 40), 'PWR': (35, 120, 78, 40), 'MCU': (170, 85, 78, 58), 'LCD': (305, 45, 78, 30), 'SD': (305, 88, 78, 24),
    'AUDIO': (305, 125, 78, 38), 'KEYS': (170, 175, 78, 40), 'PADS': (305, 178, 78, 38), 'MECH': (35, 185, 78, 24),
}
for page, (block, sheetname, short, title, color) in enumerate(SHEETS, start=2):
    x, y, w, h = POS[block]
    items.append([S('sheet'), [S('at'), x, y], [S('size'), w, h], [S('fields_autoplaced')],
                  [S('stroke'), [S('width'), 0.3], [S('type'), S('solid')]],
                  [S('fill'), [S('color'), color[0], color[1], color[2], 1.0]],
                  [S('uuid'), sheet_uuid[block]],
                  [S('property'), 'Sheetname', sheetname, [S('at'), x, y - 0.7, 0], font(2.0, [[S('justify'), S('left'), S('bottom')]])],
                  [S('property'), 'Sheetfile', f'{PROJ}-{short}.kicad_sch', [S('at'), x, y + h + 0.6, 0], font(1.27, [[S('justify'), S('left'), S('top')]])],
                  [S('instances'), [S('project'), PROJ, [S('path'), '/' + root_uuid, [S('page'), str(page)]]]]])
DESC = {
    'BAT': ['4 x AAA in polarized holders', 'PTC 1.1 A, reverse-battery FET', 'TPS2121: USB first, cut above 7.6 V', '4 cell taps + NTC to the ADC', 'No charging into dry cells'],
    'PWR': ['USB-C (power, USB of the ESP32-S3)', 'TPS63070 5 V (from 3.4 to 7.6 V)', 'AP63203 3.3 V, AP2112K 1.8 V'],
    'MCU': ['ESP32-S3-WROOM-1-N16R8', '16 MB flash / 8 MB PSRAM', 'Runs Pyxel (.py) from flash or microSD', 'BOOT / RESET on the back'],
    'LCD': ['2.8 inch 320 x 240 IPS', 'ST7789VI, 4-wire SPI', 'FPC folds under the panel'],
    'SD': ['DM3AT, SDMMC 1-bit', 'card detect'],
    'AUDIO': ['TLV320AIC3100 (I2S + I2C)', 'MEMS mic, AUDIO IN, PHONES', '28 mm speaker, 8 ohm 1 W'],
    'KEYS': ['10 function keys', 'D-pad, A / B / X / Y', '2 encoders, volume slider', '3 x TCA9555 (I2C + INT)'],
    'PADS': ['16 low-profile key switches', '16 RGB LEDs through the board', 'LED rail has its own switch'],
    'MECH': ['4 x M3 legs', '28 mm speaker'],
}
for b, lines in DESC.items():
    x, y, w, h = POS[b]
    for i, t in enumerate(lines): text(t, x + 3, y + 7.5 + i * 5.2, 1.6)
arrow(74, 100, 74, 119, 'VSYS')
arrow(113, 135, 170, 125, '3V3, USB D+/D-')
arrow(113, 75, 170, 100, 'ADC x 5')
arrow(248, 95, 305, 62, 'SPI')
arrow(248, 108, 305, 100, 'SDMMC')
arrow(248, 125, 305, 140, 'I2S, I2C')
arrow(209, 148, 209, 174, 'I2C, INT, encoders', both=True)
arrow(248, 138, 305, 190, 'LED data')
arrow(305, 205, 248, 200, 'PAD1-16')
text('RETRO GAME PAD 16', 35, 30, 4.0, bold=True)
text('Pad music machine that runs Pyxel: change the .py and it is a game.  Unofficial  (rev 0.1, 2026-12-24)', 35, 37, 2.0)
notes = [
    'Not affiliated with Pyxel or its author. Not built, not tested. No warranty.',
    'Pin numbers and land patterns were read from the makers\' datasheets on 2026-12-24.',
    'The LCD pin order is 1 to 1 with the connector: the FPC folds under the panel and its contacts face up (XF2M has contacts on both sides).',
]
for i, t in enumerate(notes): text(t, 35, 232 + i * 5.5, 1.6)
root = [S('kicad_sch'), [S('version'), S('20230121')], [S('generator'), S('eeschema')], [S('uuid'), root_uuid], [S('paper'), 'A3'],
        [S('title_block'), [S('title'), 'RETRO GAME PAD 16 - unofficial device for Pyxel'], [S('date'), '2026-12-24'], [S('rev'), '0.1'],
         [S('company'), 'haruka_apps'], [S('comment'), 1, 'Retro Board Jam 2026 entry - not built, not tested'], [S('comment'), 2, 'License: MIT (c) 2026 haruka_apps']],
        [S('lib_symbols')]] + items + [[S('sheet_instances'), [S('path'), '/', [S('page'), '1']]]]
open(OUT + PROJ + '.kicad_sch', 'w').write(dump(root) + '\n')
json.dump(records, open(OUT + 'symbol_records.json', 'w'), indent=1)
json.dump({'root': root_uuid}, open(OUT + 'root_uuid.json', 'w'))
print('sheets', len(SHEETS), 'symbols', len(records))
