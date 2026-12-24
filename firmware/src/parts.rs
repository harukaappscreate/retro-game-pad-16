//! What is wired to what on the board RETRO GAME PAD 16 (rev 1.0), and the
//! rules for it. Nothing here touches the chip, so that tools/engine_test can
//! check it on a computer.
//!
//! Copyright (c) 2026 haruka_apps. MIT License.

// ---- Buttons: three TCA9555 (16 lines each, low = pressed)

pub const EXPANDERS: [u8; 3] = [0x20, 0x21, 0x22];

/// The names in app/pad16.py, in its order.
#[allow(dead_code)]
#[derive(Clone, Copy, PartialEq, Eq)]
#[repr(u8)]
pub enum Key {
    Play,
    Rec,
    OneShot,
    Loop,
    Edit,
    Del,
    BankA,
    BankB,
    BankC,
    BankD,
    Up,
    Down,
    Left,
    Right,
    A,
    B,
    X,
    Y,
    Fx1,
    Fx2,
}

#[derive(Clone, Copy, PartialEq, Eq)]
pub enum Line {
    /// Pad 1 to 16.
    Pad(u8),
    Button(Key),
    /// High = a plug is in.
    Phones,
    LineIn,
    /// Low = a card is in.
    Card,
    /// Which supply is used (not evaluated).
    Supply,
    /// Outputs: high = the pads' lights get power, the codec runs.
    LightPower,
    CodecRun,
    Free,
}
use Key::*;
use Line::*;

/// P00 to P07, then P10 to P17.
pub const LINES: [[Line; 16]; 3] = [
    [
        Pad(1), Pad(2), Pad(3), Pad(9), Pad(10), Pad(11), Button(Play), Button(Rec),
        Button(OneShot), Button(Up), Button(Down), Button(Left), Button(Right), LightPower, Supply, Card,
    ],
    [
        Pad(4), Pad(5), Pad(6), Pad(12), Pad(13), Pad(14), Button(Loop), Button(Edit),
        Button(Del), Button(BankA), CodecRun, Free, Free, Free, Free, Free,
    ],
    [
        Pad(7), Pad(8), Pad(15), Pad(16), Button(BankB), Button(BankC), Button(BankD), Button(X),
        Button(Y), Button(A), Button(B), Button(Fx1), Button(Fx2), Phones, LineIn, Free,
    ],
];

/// The bit of a line that is an output, as (expander, mask).
pub const fn output(which: Line) -> (usize, u16) {
    let mut e = 0;
    while e < 3 {
        let mut i = 0;
        while i < 16 {
            match (LINES[e][i], which) {
                (LightPower, LightPower) | (CodecRun, CodecRun) => return (e, 1 << i),
                _ => {}
            }
            i += 1;
        }
        e += 1;
    }
    panic!("not an output");
}

/// For each expander, the lines that are inputs (register 6 and 7).
pub const fn inputs(e: usize) -> u16 {
    let mut mask = 0;
    let mut i = 0;
    while i < 16 {
        if !matches!(LINES[e][i], LightPower | CodecRun) {
            mask |= 1 << i;
        }
        i += 1;
    }
    mask
}

/// All switches: pads in bits 0 to 15, buttons from bit 16. The rest: plugs.
#[derive(Clone, Copy, Default, PartialEq, Eq, Debug)]
pub struct Switches {
    pub down: u64,
    pub phones: bool,
    pub line_in: bool,
    pub card: bool,
}

pub fn read_lines(raw: &[u16; 3]) -> Switches {
    let mut s = Switches::default();
    for (e, lines) in LINES.iter().enumerate() {
        for (i, &line) in lines.iter().enumerate() {
            let high = raw[e] >> i & 1 != 0;
            match line {
                Pad(n) if !high => s.down |= 1 << (n - 1),
                Button(k) if !high => s.down |= 1 << (16 + k as u32),
                Phones => s.phones = high,
                LineIn => s.line_in = high,
                Card => s.card = !high,
                _ => {}
            }
        }
    }
    s
}

/// A switch counts at its first contact; what it does in the next
/// milliseconds is bouncing.
pub struct Debounce {
    pub down: u64,
    since: [u32; 36],
}

pub const BOUNCE_US: u32 = 7_000;

impl Debounce {
    pub const fn new() -> Self {
        Debounce { down: 0, since: [0; 36] }
    }

    /// Returns what has just been pressed. `now` in microseconds.
    pub fn feed(&mut self, raw: u64, now: u32) -> u64 {
        let mut change = raw ^ self.down;
        let mut pressed = 0;
        while change != 0 {
            let b = change.trailing_zeros() as usize;
            change &= change - 1;
            if b < 36 && now.wrapping_sub(self.since[b]) > BOUNCE_US {
                self.since[b] = now;
                self.down ^= 1 << b;
                pressed |= self.down & 1 << b;
            }
        }
        pressed
    }
}

// ---- Lights: 16 SK6812MINI-E in one chain, upper row from left to right,
// lower row from right to left

/// Place in the chain -> pad (0 to 15).
pub const fn light(k: usize) -> usize {
    if k < 8 {
        k
    } else {
        15 - (k - 8)
    }
}

/// Zeros before the colours and after them (> 80 us: "that was all").
const GAP: (usize, usize) = (4, 40);
/// 4 bits at 3.2 MHz for each bit: 1000 is a 0, 1100 is a 1.
pub const LIGHT_BYTES: usize = GAP.0 + 16 * 3 * 4 + GAP.1;
pub const LIGHT_HZ: u32 = 3_200_000;

/// The most that all lights together may take, in mA (a full one: 12 per colour).
pub const LIGHT_MA: u32 = 260;

/// `colours`: 0xRRGGBB for each pad.
pub fn light_bits(colours: &[u32; 16], out: &mut [u8; LIGHT_BYTES]) {
    out.fill(0);
    // The eye sees the square root; and dark colours shall stay visible.
    let level = |c: u32| if c == 0 { 0 } else { (c * c / 255).max(1) };
    let sum: u32 = colours.iter().map(|c| level(c >> 16 & 255) + level(c >> 8 & 255) + level(c & 255)).sum();
    let limit = LIGHT_MA * 255 / 12;
    let scale = if sum > limit { limit * 256 / sum } else { 256 };
    for k in 0..16 {
        let c = colours[light(k)];
        for (j, shift) in [8, 16, 0].into_iter().enumerate() {
            let v = level(c >> shift & 255) * scale >> 8; // green, red, blue
            for (i, o) in out[GAP.0 + (k * 3 + j) * 4..][..4].iter_mut().enumerate() {
                let two = v >> (6 - 2 * i);
                *o = (if two & 2 != 0 { 0xC0 } else { 0x80 }) | (if two & 1 != 0 { 0x0C } else { 0x08 });
            }
        }
    }
}

// ---- Batteries: four AAA in a row, each point between them goes to the ADC
// through 330k/330k, 680k/330k, 1M/330k and 1.5M/330k

const TOP_K: [u32; 4] = [330, 680, 1000, 1500];

/// Millivolts at the pins -> millivolts of each cell.
pub fn cells(pins: &[u16; 4]) -> [i32; 4] {
    let mut below = 0;
    let mut out = [0; 4];
    for i in 0..4 {
        let v = (pins[i] as u32 * (TOP_K[i] + 330) / 330) as i32;
        out[i] = v - below;
        below = v;
    }
    out
}

/// 10k NTC (B = 3380) to ground, 10k to 3.3 V: degrees, by steps of 10.
pub fn degrees(mv: u16) -> i32 {
    // -10, 0, ... 80
    const MV: [u16; 10] = [2702, 2437, 2131, 1809, 1496, 1213, 970, 769, 609, 482];
    if mv >= MV[0] {
        return -10;
    }
    for i in 1..MV.len() {
        if mv >= MV[i] {
            return -10 + i as i32 * 10 - 10 * (mv - MV[i]) as i32 / (MV[i - 1] - MV[i]) as i32;
        }
    }
    80
}

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
#[repr(u8)]
pub enum Power {
    /// No batteries in (USB), or all is well.
    Good,
    /// One cell is much weaker than the others: old and new ones mixed.
    Mixed,
    Low,
    /// Lights, speaker and most of the backlight go off.
    Empty,
    Hot,
}

pub fn judge(cells: &[i32; 4], degrees: i32) -> Power {
    if degrees >= 60 {
        return Power::Hot;
    }
    let total: i32 = cells.iter().sum();
    if total < 1_500 {
        return Power::Good; // runs from USB
    }
    let (min, max) = (*cells.iter().min().unwrap(), *cells.iter().max().unwrap());
    if min < 850 {
        Power::Empty
    } else if max - min > 250 {
        Power::Mixed
    } else if min < 1_020 {
        Power::Low
    } else {
        Power::Good
    }
}

// ---- Sound: TLV320AIC3100, slave on I2S, no master clock

pub const CODEC: u8 = 0x18;
/// Frames per second on I2S: twice Pyxel's rate.
pub const I2S_HZ: u32 = 44_100;

/// (page, register, value), registers in decimal as in the data sheet. The bit
/// clock is 32 x 44,100 Hz = 1.4112 MHz; x 2 x 32 = 90.3168 MHz for the PLL,
/// and / 8 / 2 / 128 is 44,100 Hz again for both converters.
pub const CODEC_CLOCKS: [(u8, u8, u8); 14] = [
    (0, 4, 0x07),  // PLL from BCLK, everything from the PLL
    (0, 5, 0x92),  // PLL on, P = 1, R = 2
    (0, 6, 32),    // J
    (0, 7, 0),     // D
    (0, 8, 0),
    (0, 27, 0x00), // I2S, 16 bits, BCLK and WCLK are inputs
    (0, 11, 0x88), // NDAC = 8
    (0, 12, 0x82), // MDAC = 2
    (0, 13, 0),    // DOSR = 128
    (0, 14, 128),
    (0, 18, 0x88), // NADC = 8
    (0, 19, 0x82), // MADC = 2
    (0, 20, 128),  // AOSR
    (0, 60, 1),    // DAC: processing block PRB_P1
];
/// After the PLL has had time to lock.
pub const CODEC_START: [(u8, u8, u8); 21] = [
    (0, 61, 4),    // ADC: processing block PRB_R4
    (1, 46, 0x0A), // microphone supply: 2.5 V, also without a plug
    (1, 31, 0xD4), // headphone drivers on, middle at 1.65 V
    (1, 33, 0x4E), // slowly, against a pop
    (1, 35, 0x44), // DAC left and right to the mixers
    (1, 36, 0x80), // left to the left headphone, 0 dB
    (1, 37, 0x80),
    (1, 38, 0x80), // left to the speaker, 0 dB
    (1, 40, 0x06), // headphones: 0 dB, not muted
    (1, 41, 0x06),
    (1, 32, 0x86), // class D amplifier on
    (1, 42, SPEAKER_ON),
    (1, 48, 0x40), // microphone, differential, 10k
    (1, 49, 0x10),
    (1, 47, MIC_GAIN),
    (0, 63, 0xD4), // both DAC channels on
    (0, 65, 0),    // 0 dB
    (0, 66, 0),
    (0, 64, 0),    // not muted
    (0, 81, 0x80), // ADC on
    (0, 82, 0),    // not muted
];
pub const SPEAKER_ON: u8 = 0x04; // 6 dB, the smallest
pub const SPEAKER_OFF: u8 = 0x00;
pub const SPEAKER: (u8, u8) = (1, 42);
const MIC_GAIN: u8 = 60; // 30 dB
/// The microphone, or the socket AUDIO IN.
pub const FROM_MIC: [(u8, u8, u8); 3] = [(1, 48, 0x40), (1, 49, 0x10), (1, 47, MIC_GAIN)];
pub const FROM_LINE: [(u8, u8, u8); 3] = [(1, 48, 0x10), (1, 49, 0x40), (1, 47, 0)];
