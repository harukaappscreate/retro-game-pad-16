// RETRO GAME PAD 16 - draws the parts on the board and passes buttons, knobs,
// lights and the microphone to the Pyxel program (pad16.py).
// All positions are in millimetres, the same numbers as the circuit board.
"use strict";

const PX = [...Array(8)].map((_, i) => 21.4 + i * 21.03), PY = [90.9, 110.7];
const FX = [19.9, 36.5, 56.9, 73.5, 90.1, 106.7, 126.2, 141, 155.8, 170.6];
const NAMES = ["PLAY", "REC", "ONE_SHOT", "LOOP", "EDIT", "DEL", "BANK_A", "BANK_B", "BANK_C", "BANK_D",
  "UP", "DOWN", "LEFT", "RIGHT", "A", "B", "X", "Y", "FX1", "FX2"];
const IVORY = "#ebe6d6", BLACK = "#4a4946";
const AT = {
  PLAY: [FX[0], 73.2, "#1fa08c"], REC: [FX[1], 73.2, "#d3304f"],
  ONE_SHOT: [FX[2], 73.2, IVORY], LOOP: [FX[3], 73.2, IVORY], EDIT: [FX[4], 73.2, IVORY], DEL: [FX[5], 73.2, IVORY],
  BANK_A: [FX[6], 73.2, "#e9b93c"], BANK_B: [FX[7], 73.2, "#e9b93c"], BANK_C: [FX[8], 73.2, "#e9b93c"], BANK_D: [FX[9], 73.2, "#e9b93c"],
  UP: [32, 30.7, BLACK], DOWN: [32, 55.7, BLACK], LEFT: [19.5, 43.2, BLACK], RIGHT: [44.5, 43.2, BLACK],
  X: [159, 32.9, BLACK], Y: [146.5, 45.4, BLACK], A: [171.5, 45.4, BLACK], B: [159, 57.9, BLACK],
};
const KEYS = {};
"QWERTYUIASDFGHJK".split("").forEach((c, i) => { KEYS["Key" + c] = ["pad", i]; });
Object.entries({
  Space: "PLAY", Enter: "REC", KeyZ: "ONE_SHOT", KeyX: "LOOP", KeyC: "EDIT", KeyV: "DEL",
  Digit1: "BANK_A", Digit2: "BANK_B", Digit3: "BANK_C", Digit4: "BANK_D",
  ArrowUp: "UP", ArrowDown: "DOWN", ArrowLeft: "LEFT", ArrowRight: "RIGHT",
  KeyN: "A", KeyM: "B", Comma: "X", Period: "Y", Digit5: "FX1", Digit6: "FX2",
}).forEach(([k, n]) => { KEYS[k] = ["btn", NAMES.indexOf(n)]; });

const $ = (s) => document.querySelector(s);
const controls = $("#controls"), padEls = [], btnEls = {};

const place = (cls, x, y, w, h, label) => {
  const b = document.createElement("button");
  b.type = "button";
  b.className = cls;
  b.setAttribute("aria-label", label);
  b.style.cssText = `left:${(x - w / 2) / 1.9}%;top:${(y - h / 2) / 1.26}%;width:${w / 1.9}%;height:${h / 1.26}%`;
  controls.append(b);
  return b;
};

// ---- shared with Python ----
const held = { pad: 0, btn: 0 }, hit = { pad: 0, btn: 0 }, turn = [0, 0], angle = [0, 0];
let volume = 0.8;
const ledText = Array(16).fill("");

const press = (kind, i, on) => {
  const bit = 1 << i;
  if (on) {
    if (held[kind] & bit) return;
    held[kind] |= bit;
    hit[kind] |= bit;
  } else held[kind] &= ~bit;
  const el = kind === "pad" ? padEls[i] : btnEls[NAMES[i]];
  if (el) el.classList.toggle("down", on);
  if (kind === "btn") toGame(NAMES[i], on);
};
const rotate = (i, n) => {
  turn[i] += n;
  angle[i] += n * 15;
  btnEls["FX" + (i + 1)].style.setProperty("--turn", angle[i] + "deg");
};

// The volume slider works on the sound output, so it is the same for every program.
let gain = null;
const loud = () => Math.pow(volume, 1.6) * 1.4;
const hookSound = () => {
  const audio = window.pyxelContext?.pyodide?._module?.SDL2;
  const node = audio?.audio?.scriptProcessorNode;
  if (gain || !node) return;
  gain = audio.audioContext.createGain();
  node.disconnect();
  node.connect(gain);
  gain.connect(audio.audioContext.destination);
  gain.gain.value = loud();
};
setInterval(hookSound, 400);

const hex = (v) => Math.round(Math.max(0, Math.min(255, v))).toString(16).padStart(2, "0");

const rgp = {
  poll() {
    const s = [held.pad, hit.pad, held.btn, hit.btn, turn[0], turn[1], 1].join(" ");
    hit.pad = hit.btn = turn[0] = turn[1] = 0;
    return s;
  },
  leds(s) {
    $("#wait").hidden = true;
    for (let i = 0; i < 16; i++) {
      const c = s.substr(i * 6, 6);
      if (c === ledText[i]) continue;
      ledText[i] = c;
      const v = [0, 2, 4].map((k) => parseInt(c.substr(k, 2), 16));
      const top = Math.max(...v), k = Math.pow(top / 255, 0.65);
      const full = top ? v.map((x) => x * 255 / top) : [0, 0, 0];
      const off = [238, 238, 233], st = padEls[i].style;
      st.setProperty("--c", "#" + full.map(hex).join(""));
      st.setProperty("--k", (k * 0.95).toFixed(3));
      st.setProperty("--cap", "#" + full.map((x, j) => hex(off[j] + (x * 0.94 + 12 - off[j]) * k)).join(""));
    }
  },
  micState: "off",
  micOpen, micClose, micLevel, micStart, micStop,
};
window.rgp = rgp;

// ---- microphone: nothing leaves this page ----
let mic = null, taking = null, peak = 0;
async function micOpen() {
  if (mic || rgp.micState === "ask") return;
  rgp.micState = "ask";
  try {
    const stream = await navigator.mediaDevices.getUserMedia({
      audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: true },
    });
    const ctx = new (window.AudioContext || window.webkitAudioContext)();
    await ctx.resume();
    const src = ctx.createMediaStreamSource(stream);
    const node = ctx.createScriptProcessor(1024, 1, 1);
    let before = new Float32Array(1024);
    node.onaudioprocess = (e) => {
      const x = e.inputBuffer.getChannelData(0).slice();
      peak = 0;
      for (const v of x) peak = Math.max(peak, Math.abs(v));
      if (taking) {
        if (!taking.length) taking.push(before);     // a little from before the press
        taking.push(x);
      }
      before = x;
    };
    src.connect(node);
    node.connect(ctx.destination);
    mic = { stream, ctx, node, src };
    rgp.micState = "ready";
  } catch (err) {
    console.log("microphone: " + err.name);
    rgp.micState = "no";
  }
}
function micClose() {
  if (mic) {
    mic.node.disconnect();
    mic.src.disconnect();
    mic.stream.getTracks().forEach((t) => t.stop());
    mic.ctx.close();
  }
  mic = taking = null;
  rgp.micState = "off";
}
function micLevel() { return peak; }
function micStart() { taking = []; }
function micStop() {
  const parts = taking || [];
  taking = null;
  const n = parts.reduce((a, p) => a + p.length, 0), all = new Float32Array(n);
  let k = 0;
  for (const p of parts) { all.set(p, k); k += p.length; }
  const step = (mic ? mic.ctx.sampleRate : 48000) / 22050, out = new Int16Array(Math.floor(n / step));
  for (let i = 0; i < out.length; i++) {             // average, then 22,050 Hz
    const a = Math.floor(i * step), b = Math.max(a + 1, Math.floor((i + 1) * step));
    let s = 0;
    for (let j = a; j < b; j++) s += all[j] || 0;
    out[i] = Math.max(-1, Math.min(1, s / (b - a))) * 32767;
  }
  return new Uint8Array(out.buffer);
}

// ---- parts that are only drawn ----
const part = (s) => { $("#parts").insertAdjacentHTML("beforeend", s); };
for (const [x, w, h, c] of [[30, 9, 1.4, "#9aa0a8"], [64, 11, 2.2, "#23263a"], [134.9, 6, 2.4, "#23263a"], [158.75, 6, 2.4, "#23263a"], [175.2, 2.4, 2, "#23263a"]])
  part(`<rect x="${x - w / 2}" y="${-h}" width="${w}" height="${h + 0.4}" rx=".5" fill="${c}"/>`);
part(`<rect x="60.4" y="8.5" width="69.2" height="50" rx=".8" fill="#17171a"/><rect x="60.4" y="8.5" width="69.2" height="50" rx=".8" fill="none" stroke="#3b3b42" stroke-width=".35"/>`);
part(`<circle cx="179.4" cy="4.3" r="2.6" fill="#3fe08c" opacity=".28"/><rect x="178.6" y="3.9" width="1.6" height=".8" fill="#2fd07c"/>`);
for (const [x, y] of [[5.6, 5.6], [184.4, 5.6], [5.6, 120.4], [184.4, 120.4]])
  part(`<circle cx="${x}" cy="${y}" r="2.9" fill="#b9bcc4"/><circle cx="${x}" cy="${y}" r="2.9" fill="none" stroke="#7d818c" stroke-width=".3"/><path d="M${x - 1.5} ${y}h3M${x} ${y - 1.5}v3" stroke="#5b5f6a" stroke-width=".6"/>`);

// ---- pads and buttons ----
for (let i = 0; i < 16; i++) {
  const el = place("pad", PX[i % 8], PY[i >> 3], 17.5, 16.5, `Pad ${i + 1}`);
  el.innerHTML = `<span class="glow"></span><span class="cap"><i>${"QWERTYUIASDFGHJK"[i]}</i></span>`;
  el.dataset.pad = i;
  padEls.push(el);
}
for (const [n, [x, y, c]] of Object.entries(AT)) {
  const el = place("key" + (n.length === 1 ? " round" : ""), x, y, 12, 12, n.replace("_", " "));
  el.innerHTML = "<span></span>";
  el.style.setProperty("--top", c);
  btnEls[n] = el;
  const i = NAMES.indexOf(n);
  el.addEventListener("pointerdown", (e) => { el.setPointerCapture(e.pointerId); press("btn", i, true); });
  for (const t of ["pointerup", "pointercancel", "lostpointercapture"]) el.addEventListener(t, () => press("btn", i, false));
}

// pads: a finger can slide from one to the next
const fingers = new Map();
const padAt = (e) => {
  const el = document.elementFromPoint(e.clientX, e.clientY), p = el && el.closest(".pad");
  return p ? +p.dataset.pad : -1;
};
const movePad = (id, to) => {
  const from = fingers.get(id);
  if (from === to) return;
  fingers.set(id, to);
  if (from >= 0 && ![...fingers.values()].includes(from)) press("pad", from, false);
  if (to >= 0) press("pad", to, true);
};
controls.addEventListener("pointerdown", (e) => {
  const p = e.target.closest(".pad");
  if (!p) return;
  if (p.hasPointerCapture(e.pointerId)) p.releasePointerCapture(e.pointerId);
  movePad(e.pointerId, +p.dataset.pad);
});
window.addEventListener("pointermove", (e) => { if (fingers.has(e.pointerId)) movePad(e.pointerId, padAt(e)); });
for (const t of ["pointerup", "pointercancel"])
  window.addEventListener(t, (e) => { if (fingers.has(e.pointerId)) { movePad(e.pointerId, -1); fingers.delete(e.pointerId); } });

// knobs: drag to turn, click to press, or use the wheel
[147, 171].forEach((x, i) => {
  const el = place("knob", x, 18.8, 15, 15, `FX ${i + 1}`), bit = NAMES.indexOf("FX" + (i + 1));
  btnEls["FX" + (i + 1)] = el;
  let from = null, moved = false, rest = 0;
  el.addEventListener("pointerdown", (e) => { el.setPointerCapture(e.pointerId); from = [e.clientX, e.clientY]; moved = false; rest = 0; });
  el.addEventListener("pointermove", (e) => {
    if (!from) return;
    rest += (e.clientX - from[0]) - (e.clientY - from[1]);
    from = [e.clientX, e.clientY];
    const n = Math.trunc(rest / 9);
    if (n) { rest -= n * 9; moved = true; rotate(i, n); }
  });
  const up = () => {
    if (from && !moved) { press("btn", bit, true); setTimeout(() => press("btn", bit, false), 90); }
    from = null;
  };
  el.addEventListener("pointerup", up);
  el.addEventListener("pointercancel", () => { from = null; });
  let wheel = 0;
  el.addEventListener("wheel", (e) => {
    e.preventDefault();
    wheel -= e.deltaY;
    const n = Math.trunc(wheel / 24);
    if (n) { wheel -= n * 24; rotate(i, Math.max(-3, Math.min(3, n))); }
  }, { passive: false });
});

// volume
const slide = place("slide", 30.6, 17.4, 45, 9, "Volume"), cap = document.createElement("span");
slide.append(cap);
const setVolume = (v) => {
  volume = Math.max(0, Math.min(1, v));
  if (gain) gain.gain.value = loud();
  cap.style.left = (50 + (volume - 0.5) * 30 / 45 * 100) + "%";
};
setVolume(volume);
let sliding = false;
const slideTo = (e) => { const r = slide.getBoundingClientRect(); setVolume(((e.clientX - r.left) / r.width - 0.5) * 45 / 30 + 0.5); };
slide.addEventListener("pointerdown", (e) => { sliding = true; slide.setPointerCapture(e.pointerId); slideTo(e); });
slide.addEventListener("pointermove", (e) => { if (sliding) slideTo(e); });
for (const t of ["pointerup", "pointercancel"]) slide.addEventListener(t, () => { sliding = false; });

// ---- keyboard ----
window.addEventListener("keydown", (e) => {
  if (!e.isTrusted || e.ctrlKey || e.metaKey || e.altKey) return;
  const k = KEYS[e.code];
  const more = { BracketLeft: [0, -1], BracketRight: [0, 1], Minus: [1, -1], Equal: [1, 1] }[e.code];
  if (k) { e.preventDefault(); if (!e.repeat) press(k[0], k[1], true); }
  else if (more) { e.preventDefault(); rotate(more[0], more[1]); }
  else if (e.code === "Digit9" || e.code === "Digit0") setVolume(volume + (e.code === "Digit0" ? 0.05 : -0.05));
});
window.addEventListener("keyup", (e) => { if (!e.isTrusted) return; const k = KEYS[e.code]; if (k) press(k[0], k[1], false); });
window.addEventListener("blur", () => { for (let i = 0; i < 20; i++) { press("btn", i, false); if (i < 16) press("pad", i, false); } });
$("#board").addEventListener("contextmenu", (e) => e.preventDefault());

// ---- the screen: a fixed 960 x 720 picture, scaled to the size of the LCD ----
const lcd = $("#lcd"), screenEl = $("#pyxel-screen");
new ResizeObserver(() => screenEl.style.setProperty("--fit", lcd.clientWidth / 960)).observe(lcd);
new MutationObserver(() => {
  const c = $("canvas#canvas");       // Pyxel asks for the size; tell it the size before scaling
  if (c && !c.dataset.fixed) {
    c.dataset.fixed = "1";
    c.getBoundingClientRect = () => new DOMRect(0, 0, 960, 720);
  }
}).observe(screenEl, { childList: true });

// ---- after "click to start" the sounds are made: say so ----
document.body.addEventListener("click", () => {
  if (window.pyxelContext && !window.pyxelContext.initialized && !$("#pyxel-logo")) $("#wait").hidden = false;
}, { once: false, capture: true });

// ---- programs: the same board, another main.py ----
const CARTS = [
  { name: "main.py", title: "Music machine", kind: "main.py",
    en: "Hit the pads, or press PLAY.", ja: "パッドを叩くか、PLAY を押します。" },
  { name: "defense.py", title: "Pad Defense", kind: "16 pads",
    en: "The 16 pads are the 16 parts of the sky. Hit the pad that glows red. Blue is a friend.", ja: "16 個のパッドが、空の 16 か所です。赤く光ったパッドを叩きます。青は味方なので叩きません。" },
  { name: "breaker.py", title: "Knob Breaker", kind: "2 knobs",
    en: "FX 1 moves the bat, FX 2 tilts it. Lit pads are thunder. B starts a two-player match, one knob each.", ja: "FX 1 で動かし、FX 2 で傾けます。光ったパッドを叩くと雷が落ちます。B で 2 人対戦、つまみを 1 つずつ使います。" },
  { name: "reversi.py", title: "Gal Reversi Twilight", kind: "Pads as coordinates",
    en: "Upper pads pick the column, lower pads the row; only legal ones are lit. The D-pad and A work too.", ja: "上の段のパッドで列、下の段で行を選びます。置ける所だけ光ります。十字キーと A でも置けます。" },
];
let cart = CARTS[0], swapping = false, language = "en";
const showCart = () => {
  $("#how").textContent = cart[language];
  document.querySelectorAll("#carts button").forEach((b, i) => b.setAttribute("aria-pressed", String(CARTS[i] === cart)));
};
CARTS.forEach((c) => {
  const b = document.createElement("button");
  b.type = "button";
  b.innerHTML = `<b>${c.title}</b><span>${c.kind}</span>`;
  b.addEventListener("click", () => swap(c));
  $("#carts").append(b);
});
async function swap(c) {
  if (swapping || c === cart) return;
  swapping = true;
  cart = c;
  showCart();
  $("#wait").hidden = false;
  while (!window.pyxelContext?.params) await new Promise((r) => setTimeout(r, 100));  // still starting
  await new Promise((r) => setTimeout(r, 60));
  micClose();
  rgp.leds("000000".repeat(16));
  $("#wait").hidden = false;
  window.pyxelContext.params.name = c.name;
  await window.resetPyxel();
  $("#wait").hidden = true;
  swapping = false;
}
// For any other Pyxel program put in place of main.py, the board is its gamepad, and A is also the Z key.
/* global _virtualGamepadHeldButtons:writable, _virtualGamepadPendingButtons:writable */
const PADBIT = { UP: 0, DOWN: 1, LEFT: 2, RIGHT: 3, A: 4, B: 5, X: 6, Y: 7, PLAY: 8, EDIT: 9 };
const toGame = (name, on) => {
  if (!(name in PADBIT) || !window.pyxelContext?.initialized) return;
  const bit = 1 << PADBIT[name];
  if (on) { _virtualGamepadHeldButtons |= bit; _virtualGamepadPendingButtons |= bit; }
  else _virtualGamepadHeldButtons &= ~bit;
  if (name === "A") document.dispatchEvent(new KeyboardEvent(on ? "keydown" : "keyup", { key: "z", code: "KeyZ", keyCode: 90, which: 90, bubbles: true }));
};

// ---- language ----
const setLang = (l) => {
  language = l;
  showCart();
  document.documentElement.lang = l;
  for (const d of document.querySelectorAll("#card > div[lang]")) d.hidden = d.lang !== l;
  for (const b of document.querySelectorAll("[data-lang]")) b.setAttribute("aria-pressed", String(b.dataset.lang === l));
};
for (const b of document.querySelectorAll("[data-lang]")) b.addEventListener("click", () => setLang(b.dataset.lang));
setLang("en");
