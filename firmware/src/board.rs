//! RETRO GAME PAD 16: its pads, buttons, knobs, lights, batteries and sound.
//!
//! Copyright (c) 2026 haruka_apps. MIT License.
//!
//! Core 1 calls `Board::tick` all the time (about every 0.2 ms) and makes the
//! sound; a pad that is hit is therefore heard without waiting for Python.
//! The functions `pad16_*` are for Python on core 0 (python/modpad16.c).

use crate::engine::{self, Engine, Hit, Sample, PIECE, POINTS, SLOTS};
use crate::parts::*;
use crate::wires::Wires;
use crate::{port_now_us, pyxel_port_audio_lock, pyxel_port_audio_unlock, try_lock_audio, VOLUME};
use core::sync::atomic::{AtomicI32, AtomicPtr, AtomicU32, Ordering::Relaxed};
use log::info;

// ---------------------------------------------------------------------------
// Between the cores

/// Which chips answered: bits 0 to 2 the expanders, 3 the codec.
static PRESENT: AtomicU32 = AtomicU32::new(0);
static PADS_DOWN: AtomicU32 = AtomicU32::new(0);
static PADS_HIT: AtomicU32 = AtomicU32::new(0);
/// Pads whose sound has started already.
static PADS_HEARD: AtomicU32 = AtomicU32::new(0);
static KEYS_DOWN: AtomicU32 = AtomicU32::new(0);
static KEYS_HIT: AtomicU32 = AtomicU32::new(0);
/// Buttons held on esp32-pyxel's page (web/pad.html), as those of the board.
static PAGE: AtomicU32 = AtomicU32::new(0);
/// For Pyxel's own gamepad, which is asked at another time.
static KEYS_FOR_PYXEL: AtomicU32 = AtomicU32::new(0);
static TURNED: [AtomicI32; 2] = [const { AtomicI32::new(0) }; 2];
static LIGHTS: [AtomicU32; 16] = [const { AtomicU32::new(0) }; 16];
static LIGHTS_NEW: AtomicU32 = AtomicU32::new(0);
static CELLS: [AtomicI32; 4] = [const { AtomicI32::new(0) }; 4];
static DEGREES: AtomicI32 = AtomicI32::new(25);
static POWER: AtomicU32 = AtomicU32::new(0);

/// Recording: 0 off, 1 the level is shown, 2 it is kept.
static MIC: AtomicU32 = AtomicU32::new(0);
static MIC_AT: AtomicU32 = AtomicU32::new(0);
static MIC_PEAK: AtomicU32 = AtomicU32::new(0);
static MIC_TO: AtomicPtr<i16> = AtomicPtr::new(core::ptr::null_mut());
/// Four seconds.
const MIC_MOST: usize = engine::RATE as usize * 4;

/// Guarded by the lock of the sound (`pyxel_port_audio_lock`).
static mut ENGINE: Engine = Engine::new();
/// What each pad plays by itself: slot (255 = nothing), group, pitch.
static mut ARMED: [Hit; 16] = [Hit { slot: 255, mono: 0, gain: 0.0, step: 0 }; 16];

/// # Safety
/// Only with the lock of the sound.
#[allow(static_mut_refs)]
pub unsafe fn engine() -> &'static mut Engine {
    &mut *core::ptr::addr_of_mut!(ENGINE)
}

fn with_engine<T>(f: impl FnOnce(&mut Engine) -> T) -> T {
    pyxel_port_audio_lock();
    // SAFETY: the lock is held.
    let r = f(unsafe { engine() });
    pyxel_port_audio_unlock();
    r
}

pub fn present() -> bool {
    PRESENT.load(Relaxed) & 7 == 7
}

/// The buttons and what they are on a gamepad (pad.rs).
const GAMEPAD: [(Key, u16); 12] = {
    use crate::pad::*;
    [
        (Key::Up, UP),
        (Key::Down, DOWN),
        (Key::Left, LEFT),
        (Key::Right, RIGHT),
        (Key::A, A),
        (Key::B, B),
        (Key::X, X),
        (Key::Y, Y),
        (Key::Play, START),
        (Key::Edit, BACK),
        (Key::BankA, L1),
        (Key::BankB, R1),
    ]
};

/// The board's buttons as a gamepad. Short presses count, too.
pub fn gamepad() -> u16 {
    let down = KEYS_DOWN.load(Relaxed) | KEYS_FOR_PYXEL.swap(0, Relaxed);
    GAMEPAD.iter().filter(|(k, _)| down >> *k as u32 & 1 != 0).fold(0, |a, (_, b)| a | b)
}

/// The other way round: the page's gamepad presses the board's buttons.
/// Once per picture, on core 0.
pub fn from_page(now: u16) {
    let down = GAMEPAD.iter().filter(|(_, b)| now & b != 0).fold(0, |a, (k, _)| a | 1 << *k as u32);
    let before = PAGE.swap(down, Relaxed);
    KEYS_HIT.fetch_or(down & !before, Relaxed);
}

// ---------------------------------------------------------------------------
// Core 1

pub struct Board {
    wires: Wires,
    raw: [u16; 3],
    outputs: [u16; 3],
    switches: Debounce,
    plugs: Switches,
    /// The next expander, and when it is asked even if nothing changed.
    turn: usize,
    ask: u64,
    knobs: [i16; 2],
    knob_at: u64,
    slider: i32,
    analog_at: u64,
    pins: [u16; 4],
    judged: u64,
    power: Power,
    speaker: Option<bool>,
    dim: u8,
    lights_at: u64,
    bits: [u8; LIGHT_BYTES],
    waiting: u32,
    /// The last sample, between two of Pyxel's.
    last: i16,
    mic: [[i16; 2]; 64],
    mic_on: bool,
    pub pieces: u32,
}

impl Board {
    /// Takes about 40 ms.
    pub fn new(wires: Wires) -> Self {
        let mut b = Board {
            wires,
            raw: [0xFFFF; 3],
            outputs: [0; 3],
            switches: Debounce::new(),
            plugs: Switches::default(),
            turn: 0,
            ask: 0,
            knobs: [0; 2],
            knob_at: 0,
            slider: -1,
            analog_at: 0,
            pins: [0; 4],
            judged: 0,
            power: Power::Good,
            speaker: None,
            dim: 0,
            lights_at: 0,
            bits: [0; LIGHT_BYTES],
            waiting: 0,
            last: 0,
            mic: [[0; 2]; 64],
            mic_on: false,
            pieces: 0,
        };
        let mut found = 0;
        for (e, &chip) in EXPANDERS.iter().enumerate() {
            // First the levels (all low: lights off, codec asleep), then which
            // lines are outputs.
            let inputs = inputs(e).to_le_bytes();
            let ok = b.wires.write(chip, &[2, 0, 0]) && b.wires.write(chip, &[6, inputs[0], inputs[1]]);
            found |= (ok as u32) << e;
        }
        if found == 7 {
            found |= (b.start_codec() as u32) << 3;
            b.light_power(true);
            for e in 0..3 {
                b.read_expander(e);
            }
            // Whatever is held while it starts is no press.
            b.switches.down = read_lines(&b.raw).down;
            PADS_DOWN.store(b.switches.down as u32 & 0xFFFF, Relaxed);
            KEYS_DOWN.store((b.switches.down >> 16) as u32, Relaxed);
        }
        b.knobs = b.wires.knobs();
        b.set_backlight(80);
        info!("board: expanders {:03b}, codec {}", found & 7, if found & 8 != 0 { "answers" } else { "does not answer" });
        PRESENT.store(found, Relaxed);
        b
    }

    fn set_output(&mut self, which: Line, on: bool) -> bool {
        let (e, bit) = output(which);
        if on {
            self.outputs[e] |= bit;
        } else {
            self.outputs[e] &= !bit;
        }
        let v = self.outputs[e].to_le_bytes();
        self.wires.write(EXPANDERS[e], &[2, v[0], v[1]])
    }

    fn light_power(&mut self, on: bool) {
        self.set_output(Line::LightPower, on);
        LIGHTS_NEW.store(1, Relaxed);
    }

    fn codec(&mut self, list: &[(u8, u8, u8)]) -> bool {
        let mut page = 255;
        for &(p, register, value) in list {
            if p != page && !self.wires.write(CODEC, &[0, p]) {
                return false;
            }
            page = p;
            if !self.wires.write(CODEC, &[register, value]) {
                return false;
            }
        }
        true
    }

    /// Silence for so long: the codec's clocks come with the samples.
    fn pause(&mut self, ms: u64) {
        let end = port_now_us() + ms * 1000;
        while port_now_us() < end {
            if self.wires.sound_room() {
                self.wires.sound_put(&[[0; 2]; PIECE * 2]);
            }
        }
    }

    /// Its bit clock is running already.
    fn start_codec(&mut self) -> bool {
        self.set_output(Line::CodecRun, true);
        self.pause(2);
        if !self.codec(&[(0, 1, 1)]) {
            return false;
        }
        self.pause(2);
        let ok = self.codec(&CODEC_CLOCKS);
        self.pause(15); // the PLL
        let ok = ok && self.codec(&CODEC_START);
        self.speaker = Some(true);
        ok
    }

    fn set_backlight(&mut self, percent: u8) {
        if self.dim != percent {
            self.dim = percent;
            self.wires.backlight(percent);
        }
    }

    fn read_expander(&mut self, e: usize) {
        let mut v = [0; 2];
        if self.wires.read(EXPANDERS[e], 0, &mut v) {
            self.raw[e] = u16::from_le_bytes(v);
        }
    }

    /// Everything but the sound. It never waits for more than one short
    /// message on the bus (0.15 ms).
    pub fn tick(&mut self, now: u64) {
        if !present() {
            return;
        }
        if self.waiting != 0 && try_lock_audio() {
            // SAFETY: the lock is held.
            unsafe { self.play_waiting() };
            pyxel_port_audio_unlock();
        }
        if self.wires.key_changed() || now > self.ask {
            self.ask = now + 5_000;
            self.read_expander(self.turn);
            self.turn = (self.turn + 1) % 3;
            self.switches_now(now);
            return;
        }
        if self.switches.down != read_lines(&self.raw).down {
            self.switches_now(now); // it was bouncing
        }
        if now > self.knob_at {
            self.knob_at = now + 2_000;
            let k = self.wires.knobs();
            for i in 0..2 {
                // Two counts from one click to the next.
                let clicks = k[i].wrapping_sub(self.knobs[i]) / 2;
                if clicks != 0 {
                    self.knobs[i] = self.knobs[i].wrapping_add(clicks * 2);
                    TURNED[i].fetch_add(clicks as i32, Relaxed);
                }
            }
        }
        if now > self.analog_at {
            if let Some((which, mv)) = self.wires.analog() {
                self.analog_at = now + 6_000;
                self.analog(which, mv, now);
            }
        }
        if LIGHTS_NEW.load(Relaxed) != 0 && now > self.lights_at + 4_000 {
            LIGHTS_NEW.store(0, Relaxed);
            let off = matches!(self.power, Power::Empty | Power::Hot);
            let c = core::array::from_fn(|i| if off { 0 } else { LIGHTS[i].load(Relaxed) });
            light_bits(&c, &mut self.bits);
            if self.wires.lights(&self.bits) {
                self.lights_at = now;
            } else {
                LIGHTS_NEW.store(1, Relaxed);
            }
        }
        let quiet = self.plugs.phones || matches!(self.power, Power::Empty | Power::Hot);
        if self.speaker.is_some_and(|on| on == quiet) {
            self.speaker = Some(!quiet);
            let v = if quiet { SPEAKER_OFF } else { SPEAKER_ON };
            self.codec(&[(SPEAKER.0, SPEAKER.1, v)]);
        }
        if (MIC.load(Relaxed) != 0) != self.mic_on {
            self.mic_on = !self.mic_on;
            if self.mic_on {
                let from = if self.plugs.line_in { FROM_LINE } else { FROM_MIC };
                self.codec(&from);
            }
        }
        if self.mic_on {
            self.record();
        }
    }

    fn switches_now(&mut self, now: u64) {
        let s = read_lines(&self.raw);
        let pressed = self.switches.feed(s.down, now as u32);
        self.plugs = s;
        PADS_DOWN.store(self.switches.down as u32 & 0xFFFF, Relaxed);
        KEYS_DOWN.store((self.switches.down >> 16) as u32, Relaxed);
        let keys = (pressed >> 16) as u32;
        KEYS_FOR_PYXEL.fetch_or(keys, Relaxed);
        KEYS_HIT.fetch_or(keys, Relaxed);
        self.waiting |= pressed as u32 & 0xFFFF;
        if self.waiting != 0 && try_lock_audio() {
            // SAFETY: the lock is held.
            unsafe { self.play_waiting() };
            pyxel_port_audio_unlock();
        }
    }

    /// # Safety
    /// With the lock of the sound.
    unsafe fn play_waiting(&mut self) {
        while self.waiting != 0 {
            let i = self.waiting.trailing_zeros();
            self.waiting &= self.waiting - 1;
            let h = (*core::ptr::addr_of!(ARMED))[i as usize];
            if h.slot != 255 {
                engine().play(h, false);
                PADS_HEARD.fetch_or(1 << i, Relaxed);
            }
            PADS_HIT.fetch_or(1 << i, Relaxed);
        }
    }

    fn analog(&mut self, which: usize, mv: u16, now: u64) {
        match which {
            5 => {
                // 0 to 3.3 V; the converter ends a little earlier.
                let v = ((mv as i32 - 40) * 1000 / 2960).clamp(0, 1000);
                if self.slider < 0 {
                    self.slider = v;
                }
                self.slider += (v - self.slider) / 4 + (v - self.slider).signum() * ((v - self.slider).abs() > 3) as i32;
                // The ear hears steps, not amounts.
                let s = self.slider.clamp(0, 1000);
                VOLUME.store(if s < 8 { 0 } else { 1 + s * s / 10_101 }, Relaxed);
            }
            4 => DEGREES.store(degrees(mv), Relaxed),
            _ => self.pins[which] = mv,
        }
        if now > self.judged + 2_000_000 && self.pins[3] != 0 {
            self.judged = now;
            let c = cells(&self.pins);
            (0..4).for_each(|i| CELLS[i].store(c[i], Relaxed));
            let p = judge(&c, DEGREES.load(Relaxed));
            if p != self.power {
                info!("power: {:?}, cells {:?} mV, {} degrees", p, c, DEGREES.load(Relaxed));
                self.power = p;
                POWER.store(p as u32, Relaxed);
                let off = matches!(p, Power::Empty | Power::Hot);
                self.light_power(!off);
                self.set_backlight(if off { 15 } else { 80 });
            }
        }
    }

    fn record(&mut self) {
        let n = self.wires.sound_take(&mut self.mic);
        let keep = MIC.load(Relaxed) == 2;
        let to = MIC_TO.load(Relaxed);
        let mut at = MIC_AT.load(Relaxed) as usize;
        let mut peak = 0;
        for f in self.mic[..n].chunks_exact(2) {
            let v = (f[0][0] as i32 + f[1][0] as i32) / 2; // half the rate
            peak = peak.max(v.unsigned_abs());
            if keep && at < MIC_MOST && !to.is_null() {
                // SAFETY: MIC_MOST samples are there.
                unsafe { to.add(at).write(v as i16) };
                at += 1;
            }
        }
        if keep {
            MIC_AT.store(at as u32, Relaxed);
        }
        MIC_PEAK.fetch_max(peak, Relaxed);
    }

    /// The codec sets the pace: is there room for a piece of sound?
    pub fn wants_sound(&mut self) -> bool {
        self.wires.sound_room()
    }

    /// The codec takes twice as many samples as Pyxel makes.
    pub fn put(&mut self, samples: &[i16; PIECE], volume: i32) {
        let mut out = [[0i16; 2]; PIECE * 2];
        for (o, &s) in out.chunks_exact_mut(2).zip(samples) {
            let s = (s as i32 * volume / 100) as i16;
            let middle = ((self.last as i32 + s as i32) / 2) as i16;
            o[0] = [middle; 2];
            o[1] = [s; 2];
            self.last = s;
        }
        self.wires.sound_put(&out);
        self.pieces += 1;
    }

    pub fn has_codec(&self) -> bool {
        self.speaker.is_some()
    }
}

// ---------------------------------------------------------------------------
// For Python (core 0)

#[no_mangle]
extern "C" fn pad16_present() -> u32 {
    PRESENT.load(Relaxed)
}

/// Pads down and hit, buttons down and hit, two knobs, pads heard already.
#[no_mangle]
unsafe extern "C" fn pad16_poll(out: *mut i32) {
    let hit = PADS_HIT.swap(0, Relaxed);
    let v = [
        PADS_DOWN.load(Relaxed) as i32,
        hit as i32,
        (KEYS_DOWN.load(Relaxed) | PAGE.load(Relaxed)) as i32,
        KEYS_HIT.swap(0, Relaxed) as i32,
        TURNED[0].swap(0, Relaxed),
        TURNED[1].swap(0, Relaxed),
        PADS_HEARD.fetch_and(!hit, Relaxed) as i32 & hit as i32,
    ];
    core::ptr::copy_nonoverlapping(v.as_ptr(), out, v.len());
}

#[no_mangle]
unsafe extern "C" fn pad16_lights(colours: *const u32) {
    (0..16).for_each(|i| LIGHTS[i].store(*colours.add(i), Relaxed));
    LIGHTS_NEW.store(1, Relaxed);
}

#[no_mangle]
unsafe extern "C" fn pad16_power(cells: *mut i32, degrees: *mut i32) -> u32 {
    (0..4).for_each(|i| cells.add(i).write(CELLS[i].load(Relaxed)));
    degrees.write(DEGREES.load(Relaxed));
    POWER.load(Relaxed)
}

/// `data` stays where it is.
#[no_mangle]
unsafe extern "C" fn pad16_sample(slot: u32, data: *const i16, len: u32) {
    with_engine(|e| {
        e.forget(slot as usize % SLOTS);
        e.samples[slot as usize % SLOTS] = Sample { data, len };
    });
}

#[no_mangle]
extern "C" fn pad16_length(slot: u32) -> u32 {
    with_engine(|e| e.samples[slot as usize % SLOTS].len)
}

/// `line`: memory for the echo, `engine::LINE` samples.
#[no_mangle]
unsafe extern "C" fn pad16_line(line: *mut i16) -> u32 {
    if !line.is_null() {
        with_engine(|e| unsafe { e.set_line(line) });
    }
    if with_engine(|e| e.has_line()) { 0 } else { engine::LINE as u32 }
}

#[no_mangle]
unsafe extern "C" fn pad16_play(h: *const Hit) {
    let h = *h;
    with_engine(|e| e.play(h, false));
}

#[no_mangle]
unsafe extern "C" fn pad16_arm(hits: *const Hit) {
    with_engine(|_| unsafe { core::ptr::copy_nonoverlapping(hits, core::ptr::addr_of_mut!(ARMED) as *mut Hit, 16) });
}

#[no_mangle]
extern "C" fn pad16_start() {
    with_engine(|e| e.start());
}

#[no_mangle]
extern "C" fn pad16_stop() {
    with_engine(|e| e.stop());
}

#[no_mangle]
unsafe extern "C" fn pad16_step(n: u32, len: u32, hits: *const Hit, count: u32) -> bool {
    let hits = if count == 0 { &[][..] } else { core::slice::from_raw_parts(hits, count as usize) };
    with_engine(|e| e.push(n, len, hits))
}

/// Which step is heard and for how many samples; false if none is.
#[no_mangle]
unsafe extern "C" fn pad16_where(n: *mut u32, pos: *mut u32) -> bool {
    with_engine(|e| unsafe {
        (*n, *pos) = (e.now, e.pos);
        e.playing
    })
}

#[no_mangle]
extern "C" fn pad16_pitch(semitones: i32) -> u32 {
    engine::pitch(semitones)
}

#[no_mangle]
extern "C" fn pad16_tone(v: i32) {
    let f = engine::tone(v);
    with_engine(|e| e.set_filter(f));
}

/// How loud the pattern is; the echo, and how many samples it comes later.
#[no_mangle]
extern "C" fn pad16_level(level: f32, echo: f32, delay: u32) {
    with_engine(|e| {
        e.level = level;
        e.echo = echo;
        e.delay = (delay as usize).clamp(1, engine::LINE - 1);
    });
}

#[no_mangle]
unsafe extern "C" fn pad16_wave(n: u32, out: *mut i8) {
    with_engine(|e| unsafe { core::ptr::copy_nonoverlapping(e.wave(n).as_ptr(), out, POINTS) });
}

/// 0 off, 1 listen, 2 keep it in `to` (`pad16_mic_most` samples).
#[no_mangle]
extern "C" fn pad16_mic(what: u32, to: *mut i16) {
    if what == 2 {
        MIC_TO.store(to, Relaxed);
        MIC_AT.store(0, Relaxed);
    }
    MIC.store(what, Relaxed);
}

#[no_mangle]
extern "C" fn pad16_mic_most() -> u32 {
    MIC_MOST as u32
}

#[no_mangle]
extern "C" fn pad16_mic_level() -> u32 {
    MIC_PEAK.swap(0, Relaxed)
}

/// Cut and even out what was recorded; returns its place and length.
#[no_mangle]
unsafe extern "C" fn pad16_mic_trim(data: *mut i16, from: *mut u32) -> u32 {
    let n = MIC_AT.load(Relaxed) as usize;
    match engine::trim(core::slice::from_raw_parts_mut(data, n)) {
        Some((at, len)) => {
            *from = at as u32;
            len as u32
        }
        None => 0,
    }
}
