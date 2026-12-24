//! The sound of RETRO GAME PAD 16: 48 sounds and 16 recorded ones at any
//! pitch, a pattern player that is exact to the sample, a tone knob and an echo.
//!
//! Copyright (c) 2026 haruka_apps. MIT License.
//!
//! The browser version does the same with NumPy (app/dsp.py). Nothing here
//! knows the chip, so tools/engine_test runs it on a computer.

pub const RATE: u32 = 22_050;
/// Samples made at a time.
pub const PIECE: usize = 32;
/// Banks A to D, 16 pads each.
pub const SLOTS: usize = 64;
/// Sounds in one step of a pattern.
pub const HITS: usize = 24;
/// Points of the wave kept for each step.
pub const POINTS: usize = 80;
/// Of the echo's memory: a power of two, longer than 3 steps at 60 bpm.
pub const LINE: usize = 1 << 15;
const VOICES: usize = 20;
const STEPS: usize = 4;
/// A bass note that is cut off fades for 5 ms.
const FADE: u32 = 110;

#[derive(Clone, Copy)]
pub struct Sample {
    pub data: *const i16,
    pub len: u32,
}
const NONE: Sample = Sample { data: core::ptr::null(), len: 0 };

#[derive(Clone, Copy)]
#[repr(C)]
pub struct Hit {
    pub slot: u8,
    /// Not 0: a new sound of the same group stops the old one.
    pub mono: u8,
    pub gain: f32,
    /// Pitch: samples to go on for each one made, times 65536.
    pub step: u32,
}
const NO_HIT: Hit = Hit { slot: 0, mono: 0, gain: 0.0, step: 0 };

#[derive(Clone, Copy)]
struct Step {
    n: u32,
    len: u32,
    count: usize,
    hits: [Hit; HITS],
}

#[derive(Clone, Copy)]
struct Voice {
    s: Sample,
    at: u32,
    part: u32,
    step: u32,
    gain: f32,
    mono: u8,
    pattern: bool,
    /// Samples until it is silent; 0 = it plays to its end.
    fade: u32,
}
const NO_VOICE: Voice =
    Voice { s: NONE, at: 0, part: 0, step: 0, gain: 0.0, mono: 0, pattern: false, fade: 0 };

impl Voice {
    #[inline(always)]
    fn on(&self) -> bool {
        self.at < self.s.len
    }

    fn add(&mut self, out: &mut [f32], level: f32) {
        let gain = self.gain * level * (1.0 / 32768.0);
        for o in out {
            if self.at + 1 >= self.s.len {
                self.at = self.s.len;
                return;
            }
            // SAFETY: at + 1 < len.
            let (a, b) = unsafe {
                let p = self.s.data.add(self.at as usize);
                (p.read() as i32, p.add(1).read() as i32)
            };
            let mut v = (a + ((b - a) * (self.part >> 1) as i32 >> 15)) as f32 * gain;
            if self.fade != 0 {
                v *= self.fade as f32 * (1.0 / FADE as f32);
                self.fade -= 1;
                if self.fade == 0 {
                    self.at = self.s.len;
                    return;
                }
            }
            *o += v;
            self.part += self.step;
            self.at += self.part >> 16;
            self.part &= 0xFFFF;
        }
    }
}

/// b0, b1, b2, a1, a2 (a0 = 1).
pub type Filter = [f32; 5];

extern "C" {
    fn sinf(x: f32) -> f32;
    fn cosf(x: f32) -> f32;
    fn powf(x: f32, y: f32) -> f32;
}

/// The tone knob, -16 to 16: left takes away the highs, right the lows.
pub fn tone(v: i32) -> Option<Filter> {
    if v == 0 {
        return None;
    }
    let (low, turn) = (v < 0, v.unsigned_abs() as f32 / 16.0);
    // SAFETY: plain functions of the C library.
    let (sin, cos) = unsafe {
        let hz = if low { 9_000.0 * powf(180.0 / 9_000.0, turn) } else { 40.0 * powf(4_200.0 / 40.0, turn) };
        let w = 2.0 * core::f32::consts::PI * hz / RATE as f32;
        (sinf(w), cosf(w))
    };
    let a = sin / 2.5; // Q = 1.25
    let b = if low { (1.0 - cos) / 2.0 } else { (1.0 + cos) / 2.0 };
    let k = 1.0 / (1.0 + a);
    Some([b * k, if low { 2.0 * b * k } else { -2.0 * b * k }, b * k, -2.0 * cos * k, (1.0 - a) * k])
}

/// `Hit::step` for a pitch in semitones: like a sampler, higher is shorter.
pub fn pitch(semitones: i32) -> u32 {
    // SAFETY: see above.
    unsafe { (powf(2.0, semitones.clamp(-48, 48) as f32 / 12.0) * 65_536.0 + 0.5) as u32 }
}

pub struct Engine {
    pub samples: [Sample; SLOTS],
    voices: [Voice; VOICES],
    oldest: usize,
    queue: [Step; STEPS],
    head: usize,
    queued: usize,
    pub playing: bool,
    /// The step that is heard, how much of it is over, and what is left.
    pub now: u32,
    pub pos: u32,
    left: u32,
    /// How often the next step came too late.
    pub starved: u32,
    /// How loud the pattern is (0 while something is being recorded).
    pub level: f32,
    filter: Option<Filter>,
    state: [[f32; 2]; 2],
    line: *mut i16,
    at: usize,
    pub echo: f32,
    pub delay: usize,
    waves: [[i8; POINTS]; STEPS],
}

unsafe impl Send for Engine {}

impl Engine {
    pub const fn new() -> Self {
        Engine {
            samples: [NONE; SLOTS],
            voices: [NO_VOICE; VOICES],
            oldest: 0,
            queue: [Step { n: 0, len: 0, count: 0, hits: [NO_HIT; HITS] }; STEPS],
            head: 0,
            queued: 0,
            playing: false,
            now: 0,
            pos: 0,
            left: 0,
            starved: 0,
            level: 1.0,
            filter: None,
            state: [[0.0; 2]; 2],
            line: core::ptr::null_mut(),
            at: 0,
            echo: 0.0,
            delay: 1,
            waves: [[0; POINTS]; STEPS],
        }
    }

    /// # Safety
    /// `line` has `LINE` samples and stays.
    pub unsafe fn set_line(&mut self, line: *mut i16) {
        core::ptr::write_bytes(line, 0, LINE);
        self.line = line;
    }

    pub fn has_line(&self) -> bool {
        !self.line.is_null()
    }

    /// Nothing sounds after this; the samples of `slot` may be freed.
    pub fn forget(&mut self, slot: usize) {
        for v in &mut self.voices {
            if v.s.data == self.samples[slot].data {
                *v = NO_VOICE;
            }
        }
        self.samples[slot] = NONE;
    }

    pub fn play(&mut self, h: Hit, pattern: bool) {
        let s = self.samples[h.slot as usize % SLOTS];
        if s.len == 0 {
            return;
        }
        if h.mono != 0 {
            for v in &mut self.voices {
                if v.on() && v.mono == h.mono && v.pattern == pattern && v.fade == 0 {
                    v.fade = FADE;
                }
            }
        }
        let k = match self.voices.iter().position(|v| !v.on()) {
            Some(k) => k,
            None => {
                self.oldest = (self.oldest + 1) % VOICES;
                self.oldest
            }
        };
        self.voices[k] = Voice { s, at: 0, part: 0, step: h.step, gain: h.gain, mono: h.mono, pattern, fade: 0 };
    }

    pub fn start(&mut self) {
        (self.queued, self.left, self.pos, self.now) = (0, 0, 0, 0);
        self.playing = true;
    }

    pub fn stop(&mut self) {
        self.playing = false;
        self.queued = 0;
        for v in &mut self.voices {
            if v.on() && v.fade == 0 {
                v.fade = FADE;
            }
        }
        if self.has_line() {
            // SAFETY: see set_line().
            unsafe { core::ptr::write_bytes(self.line, 0, LINE) };
        }
    }

    /// Step number `n`, `len` samples long. False if too many are waiting.
    pub fn push(&mut self, n: u32, len: u32, hits: &[Hit]) -> bool {
        if self.queued == STEPS {
            return false;
        }
        let s = &mut self.queue[(self.head + self.queued) % STEPS];
        let count = hits.len().min(HITS);
        (s.n, s.len, s.count) = (n, len.max(1), count);
        s.hits[..count].copy_from_slice(&hits[..count]);
        self.queued += 1;
        true
    }

    pub fn set_filter(&mut self, f: Option<Filter>) {
        if f.is_none() {
            self.state = [[0.0; 2]; 2];
        }
        self.filter = f;
    }

    pub fn wave(&self, n: u32) -> &[i8; POINTS] {
        &self.waves[n as usize % STEPS]
    }

    fn next_step(&mut self) -> bool {
        if self.queued == 0 {
            self.starved += 1;
            return false;
        }
        let s = self.queue[self.head];
        self.head = (self.head + 1) % STEPS;
        self.queued -= 1;
        (self.now, self.pos, self.left) = (s.n, 0, s.len);
        self.waves[s.n as usize % STEPS] = [0; POINTS];
        for &h in &s.hits[..s.count] {
            self.play(h, true);
        }
        true
    }

    /// Is there anything to hear? (Else `fill` need not be called.)
    pub fn busy(&self) -> bool {
        self.playing || self.echo > 0.0 || self.voices.iter().any(|v| v.on())
    }

    /// Add `PIECE` samples to `out`.
    pub fn fill(&mut self, out: &mut [i16; PIECE]) {
        let mut mix = [0f32; PIECE];
        let mut at = 0;
        // The wave belongs to the step that this piece begins with.
        let (step, from, len) = (self.now, self.pos, self.pos + self.left);
        while at < PIECE {
            let mut n = PIECE - at;
            if self.playing && (self.left > 0 || self.next_step()) {
                n = n.min(self.left as usize);
                self.left -= n as u32;
                self.pos += n as u32;
            }
            let level = self.level;
            for v in self.voices.iter_mut().filter(|v| v.on()) {
                v.add(&mut mix[at..at + n], if v.pattern { level } else { 1.0 });
            }
            at += n;
        }
        if let Some([b0, b1, b2, a1, a2]) = self.filter {
            for s in &mut self.state {
                for x in &mut mix {
                    let y = b0 * *x + s[0];
                    s[0] = b1 * *x - a1 * y + s[1];
                    s[1] = b2 * *x - a2 * y;
                    *x = y;
                }
            }
        }
        if self.has_line() {
            let (wet, again) = (self.echo * 0.75, self.echo * 0.7);
            for x in &mut mix {
                // SAFETY: the line has LINE samples.
                unsafe {
                    let old = self.line.add((self.at + LINE - self.delay) % LINE).read() as f32 * (1.0 / 8192.0);
                    self.line.add(self.at).write(((*x + old * again) * 8192.0) as i16);
                    *x += old * wet;
                }
                self.at = (self.at + 1) % LINE;
            }
        }
        if self.playing && len > 0 {
            let every = (len as usize / POINTS).max(1);
            let w = &mut self.waves[step as usize % STEPS];
            for (i, &x) in mix.iter().enumerate() {
                let k = from as usize + i;
                if k < len as usize && k % every == 0 && k / every < POINTS {
                    w[k / every] = (soft(x * 0.8) * 127.0) as i8;
                }
            }
        }
        for (o, &x) in out.iter_mut().zip(&mix) {
            *o = o.saturating_add((soft(x * 0.8) * 24_000.0) as i16);
        }
    }
}

/// Nearly tanh.
#[inline(always)]
fn soft(x: f32) -> f32 {
    let x = x.clamp(-3.0, 3.0);
    x * (27.0 + x * x) / (27.0 + 9.0 * x * x)
}

/// Cut the silence around a recording, make it as loud as the others. Returns
/// where it begins and how long it is.
pub fn trim(x: &mut [i16]) -> Option<(usize, usize)> {
    const K: usize = 220;
    if x.len() < 400 {
        return None;
    }
    let mean = (x.iter().map(|&v| v as i64).sum::<i64>() / x.len() as i64) as i32;
    x.iter_mut().for_each(|v| *v = (*v as i32 - mean).clamp(-32_768, 32_767) as i16);
    let peak = |x: &[i16]| x.iter().map(|v| v.unsigned_abs() as u32).max().unwrap_or(0);
    let limit = (peak(x) * 9 / 100).max(393); // 0.012
    let loud = |i: usize| peak(&x[i * K..(i + 1) * K]) > limit;
    let pieces = x.len() / K;
    let first = (0..pieces).find(|&i| loud(i))?;
    let last = (0..pieces).rev().find(|&i| loud(i))?;
    let from = (first * K).saturating_sub(60);
    let to = ((last + 3) * K).min(x.len());
    let y = &mut x[from..to];
    let top = peak(y).max(1) as i32;
    let n = y.len();
    let (up, down) = (60.min(n / 4), 220.min(n / 4));
    for (i, v) in y.iter_mut().enumerate() {
        let mut s = *v as i32 * 29_490 / top; // 0.9
        if i < up {
            s = s * i as i32 / up as i32;
        }
        if n - 1 - i < down {
            s = s * (n - 1 - i) as i32 / down as i32;
        }
        *v = s as i16;
    }
    Some((from, n))
}
