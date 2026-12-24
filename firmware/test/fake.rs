//! For the machine that QEMU imitates (feature `qemu`): it has none of the
//! board's parts. This answers like them, at the level of their registers, and
//! fake_script.rs moves the fingers.
//!
//! Copyright (c) 2026 haruka_apps. MIT License.

use crate::engine::PIECE;
use crate::parts::*;
use crate::{log_write, port_now_us, PICTURES};
use core::sync::atomic::Ordering::Relaxed;
use log::info;

pub struct Wires {
    /// Output, direction of each expander, and what was read last.
    output: [u16; 3],
    direction: [u16; 3],
    seen: [u16; 3],
    page: u8,
    codec: [[u8; 128]; 2],
    turn: usize,
    next: u64,
    mic: u64,
    phase: u32,
    dump: bool,
}

/// What is held now: pads in bits 0 to 15, buttons from bit 16; clicks of the
/// knobs so far; and a plug in PHONES.
struct Fingers {
    down: u64,
    knobs: [i16; 2],
    phones: bool,
}

const fn pad(n: u32) -> u64 {
    1 << (n - 1)
}
const fn key(k: Key) -> u64 {
    1 << (16 + k as u32)
}

fn fingers() -> Fingers {
    let picture = PICTURES.load(Relaxed);
    let mut f = Fingers { down: 0, knobs: [0; 2], phones: false };
    // (first picture, last, what is held)
    let script: &[(u32, u32, u64)] = &include!("fake_script.rs");
    for &(from, to, what) in script {
        if (from..to).contains(&picture) {
            f.down |= what;
        }
    }
    let knobs: &[(u32, usize, i16)] = &include!("fake_knobs.rs");
    for &(from, which, clicks) in knobs {
        if picture >= from {
            f.knobs[which] += clicks * 2;
        }
    }
    f.phones = (400..500).contains(&picture);
    f
}

fn lines() -> [u16; 3] {
    let f = fingers();
    let mut raw = [0; 3];
    for e in 0..3 {
        for i in 0..16 {
            let high = match LINES[e][i] {
                Line::Pad(n) => f.down & pad(n as u32) == 0,
                Line::Button(k) => f.down & key(k) == 0,
                Line::Phones => f.phones,
                Line::LineIn => false,
                _ => true,
            };
            raw[e] |= (high as u16) << i;
        }
    }
    raw
}

impl Wires {
    pub fn new() -> Self {
        Wires {
            output: [0xFFFF; 3],
            direction: [0xFFFF; 3],
            seen: lines(),
            page: 0,
            codec: [[0; 128]; 2],
            turn: 0,
            next: 0,
            mic: 0,
            phase: 0,
            dump: option_env!("DUMP_SOUND").is_some(),
        }
    }

    pub fn write(&mut self, chip: u8, data: &[u8]) -> bool {
        if let Some(e) = EXPANDERS.iter().position(|&c| c == chip) {
            let v = u16::from_le_bytes([data[1], data[2]]);
            match data[0] {
                2 => self.output[e] = v,
                6 => self.direction[e] = v,
                r => panic!("expander: register {}", r),
            }
            return true;
        }
        let (e, bit) = output(Line::CodecRun);
        if chip != CODEC || self.output[e] & bit == 0 || self.direction[e] & bit != 0 {
            return false; // in reset
        }
        match data[0] {
            0 => self.page = data[1],
            r => {
                self.codec[self.page as usize][r as usize] = data[1];
                info!("codec: page {} register {} = {:02X}", self.page, r, data[1]);
            }
        }
        true
    }

    pub fn read(&mut self, chip: u8, register: u8, data: &mut [u8]) -> bool {
        let Some(e) = EXPANDERS.iter().position(|&c| c == chip) else { return false };
        assert!(register == 0 && data.len() == 2);
        self.seen[e] = lines()[e];
        data.copy_from_slice(&self.seen[e].to_le_bytes());
        true
    }

    pub fn key_changed(&self) -> bool {
        lines() != self.seen
    }

    pub fn knobs(&self) -> [i16; 2] {
        fingers().knobs
    }

    /// Fresh batteries (one of them gets weak), 25 degrees, the slider at 3/4.
    pub fn analog(&mut self) -> Option<(usize, u16)> {
        let which = if self.turn & 1 == 0 { 5 } else { self.turn / 2 };
        self.turn = (self.turn + 1) % 10;
        if PICTURES.load(Relaxed) > 1400 {
            // 1200, 1200, 820 and 1200 mV
            return Some((which, [600, 784, 799, 797, 1650, 2260][which]));
        }
        Some((which, [775, 1013, 1154, 1118, 1650, 2260][which]))
    }

    pub fn lights(&mut self, bits: &[u8; LIGHT_BYTES]) -> bool {
        static SENT: core::sync::atomic::AtomicU32 = core::sync::atomic::AtomicU32::new(0);
        let n = SENT.fetch_add(1, Relaxed);
        if n % 16 == 0 {
            // Green, red, blue of each pad as they would shine.
            let mut line = [b' '; 16 * 7 + 2];
            for k in 0..16 {
                for j in 0..6 {
                    let b = &bits[4 + k * 12 + j * 2..][..2];
                    let v = b.iter().fold(0, |a, &b| a << 2 | (b >> 6 & 1) << 1 | b >> 2 & 1);
                    line[light(k) * 7 + j] = b"0123456789abcdef"[v as usize];
                }
            }
            line[16 * 7..].copy_from_slice(b"\r\n");
            log_write(b"lights ");
            log_write(&line);
        }
        true
    }

    pub fn backlight(&mut self, percent: u8) {
        info!("backlight: {} %", percent);
    }

    pub fn sound_room(&mut self) -> bool {
        let now = port_now_us();
        if now + 10_000 < self.next {
            return false;
        }
        self.next = self.next.max(now) + PIECE as u64 * 1_000_000 / crate::engine::RATE as u64;
        true
    }

    /// The samples as text, every second frame (the others lie between).
    pub fn sound_put(&mut self, frames: &[[i16; 2]]) {
        if self.dump {
            let mut line = [b'\n'; PIECE * 4 + 3];
            line[1] = b'S';
            for (i, f) in frames.chunks_exact(2).enumerate() {
                for j in 0..4 {
                    line[2 + i * 4 + j] = b"0123456789abcdef"[(f[1][0] as u16 >> (12 - 4 * j) & 15) as usize];
                }
            }
            crate::console_write(&line);
        }
    }

    /// Somebody whistles 440 Hz into the microphone.
    pub fn sound_take(&mut self, frames: &mut [[i16; 2]]) -> usize {
        let now = port_now_us();
        if now < self.mic + frames.len() as u64 * 1_000_000 / I2S_HZ as u64 {
            return 0;
        }
        self.mic = now;
        for f in frames.iter_mut() {
            self.phase = self.phase.wrapping_add(42_852_281); // 440 / 44,100 of 2^32
            *f = [((self.phase as i32 >> 16).abs() - 16_384) as i16 / 2; 2];
        }
        frames.len()
    }
}
