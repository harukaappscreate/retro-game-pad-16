//! The parts of the firmware that do not touch the chip, on a computer:
//!
//!   cargo test                              the rules of the board
//!   cargo run -- SOUNDS.BIN STEPS OUT       a song through the sound engine
//!
//! Copyright (c) 2026 haruka_apps. MIT License.

#[path = "../../../src/engine.rs"]
#[allow(dead_code)]
mod engine;
#[path = "../../../src/parts.rs"]
#[allow(dead_code)]
mod parts;

use engine::*;

fn load(bin: &[u8]) -> Engine {
    let mut e = Engine::new();
    let data: &'static [u8] = Box::leak(bin.to_vec().into_boxed_slice());
    for i in 0..48 {
        let n = |k: usize| u32::from_le_bytes(data[k..k + 4].try_into().unwrap());
        let (at, len) = (n(i * 8), n(i * 8 + 4));
        let samples: Vec<i16> =
            data[at as usize..][..len as usize * 2].chunks(2).map(|c| i16::from_le_bytes([c[0], c[1]])).collect();
        e.samples[i] = Sample { data: Box::leak(samples.into_boxed_slice()).as_ptr(), len };
    }
    let line = Box::leak(vec![0i16; LINE].into_boxed_slice());
    unsafe { e.set_line(line.as_mut_ptr()) };
    e
}

fn main() {
    let a: Vec<String> = std::env::args().collect();
    let mut e = load(&std::fs::read(&a[1]).unwrap());
    let text = std::fs::read_to_string(&a[2]).unwrap();
    let mut lines = text.lines();
    let head: Vec<f32> = lines.next().unwrap().split(' ').map(|v| v.parse().unwrap()).collect();
    e.set_filter(tone(head[0] as i32));
    (e.echo, e.delay) = (head[1], head[2] as usize);
    let mut steps = lines.enumerate().peekable();
    e.start();
    let mut out: Vec<u8> = Vec::new();
    let begin = std::time::Instant::now();
    let mut pieces = 0;
    while pieces < 6000 {
        while let Some((n, line)) = steps.peek() {
            let mut words = line.split(' ');
            let len = words.next().unwrap().parse().unwrap();
            let hits: Vec<Hit> = words
                .filter(|w| !w.is_empty())
                .map(|w| {
                    let v: Vec<&str> = w.split(',').collect();
                    Hit {
                        slot: v[0].parse().unwrap(),
                        mono: v[3].parse().unwrap(),
                        gain: v[2].parse().unwrap(),
                        step: pitch(v[1].parse().unwrap()),
                    }
                })
                .collect();
            if !e.push(*n as u32, len, &hits) {
                break;
            }
            steps.next();
        }
        let mut piece = [0i16; PIECE];
        e.fill(&mut piece);
        piece.iter().for_each(|v| out.extend(v.to_le_bytes()));
        pieces += 1;
    }
    println!("{} pieces, {:?}, starved {}", pieces, begin.elapsed(), e.starved);
    std::fs::write(&a[3], out).unwrap();
}

#[cfg(test)]
mod tests {
    use super::parts::*;

    #[test]
    fn every_switch_once() {
        let mut seen = 0u64;
        for e in 0..3 {
            for i in 0..16 {
                let mut raw = [0xFFFFu16; 3];
                raw[e] &= !(1 << i);
                let s = read_lines(&raw);
                assert!(s.down.count_ones() <= 1 && seen & s.down == 0);
                seen |= s.down;
            }
        }
        assert_eq!(seen, (1 << 36) - 1);
        assert_eq!(output(Line::LightPower), (0, 1 << 13));
        assert_eq!(output(Line::CodecRun), (1, 1 << 10));
        assert_eq!([inputs(0), inputs(1), inputs(2)], [0xDFFF, 0xFBFF, 0xFFFF]);
        let s = read_lines(&[0x7FFF, 0xFFFF, 0x1FFF]);
        assert!(s.card && !s.phones && !s.line_in && s.down == 0);
    }

    #[test]
    fn bouncing() {
        let mut d = Debounce::new();
        assert_eq!(d.feed(1, 100_000), 1); // at the first contact
        for t in 0..6 {
            assert_eq!(d.feed(t & 1, 100_500 + t as u32 * 1_000), 0);
        }
        assert_eq!(d.down, 1);
        assert_eq!(d.feed(0, 120_000), 0);
        assert_eq!(d.down, 0);
        assert_eq!(d.feed(1, 130_000), 1);
    }

    #[test]
    fn lights() {
        let mut out = [0u8; LIGHT_BYTES];
        let mut c = [0u32; 16];
        c[0] = 0xFF0000; // pad 1: the first in the chain
        c[15] = 0x00FF00; // pad 16: the ninth
        light_bits(&c, &mut out);
        let byte = |k: usize, j: usize| {
            out[4 + (k * 3 + j) * 4..][..4].iter().fold(0u32, |a, &b| {
                let two = |n: u8| match n {
                    0x8 => 0,
                    0xC => 1,
                    _ => panic!("{:02x}", b),
                };
                a << 2 | two(b >> 4) << 1 | two(b & 15)
            })
        };
        assert_eq!([byte(0, 0), byte(0, 1), byte(0, 2)], [0, 255, 0]); // green, red, blue
        assert_eq!([byte(8, 0), byte(8, 1), byte(8, 2)], [255, 0, 0]);
        assert!(out[..4].iter().chain(&out[196..]).all(|&b| b == 0));
        light_bits(&[0xFFFFFF; 16], &mut out);
        let one = out[4..8].iter().fold(0u32, |a, &b| a << 2 | (b >> 6 & 1) as u32 * 2 | (b >> 2 & 1) as u32);
        let ma = one * 48 * 12 / 255;
        assert!(ma <= LIGHT_MA && ma > LIGHT_MA * 9 / 10, "{} mA", ma);
    }

    #[test]
    fn batteries() {
        // What the dividers make of four cells with 1500, 1400, 1300 and 1200 mV.
        let pins = [1500 / 2, 2900 * 330 / 1010, 4200 * 330 / 1330, 5400 * 330 / 1830].map(|v| v as u16);
        let c = cells(&pins);
        for (a, b) in c.iter().zip([1500, 1400, 1300, 1200]) {
            assert!((a - b).abs() < 15, "{:?}", c);
        }
        assert_eq!(judge(&c, 25), Power::Mixed);
        assert_eq!(judge(&[1500; 4], 25), Power::Good);
        assert_eq!(judge(&[1000; 4], 25), Power::Low);
        assert_eq!(judge(&[1000, 1000, 840, 1000], 25), Power::Empty);
        assert_eq!(judge(&[1500; 4], 61), Power::Hot);
        assert_eq!(judge(&[0; 4], 25), Power::Good);
        assert_eq!(judge(&[1500, 1500, -1400, 1500], 25), Power::Empty); // one the wrong way round
        assert!((degrees(1650) - 25).abs() <= 1);
        assert!((degrees(1000) - 49).abs() < 2 && degrees(3300) == -10 && degrees(0) == 80);
    }

    #[test]
    fn codec_clocks() {
        let get = |p, r| CODEC_CLOCKS.iter().find(|c| (c.0, c.1) == (p, r)).unwrap().2 as u32;
        let pr = get(0, 5);
        assert!(pr & 0x80 != 0);
        let pll = I2S_HZ * 32 * (pr & 15) * get(0, 6) / (pr >> 4 & 7);
        assert!((80_000_000..=110_000_000).contains(&pll));
        let dac = pll / (get(0, 11) & 127) / (get(0, 12) & 127) / (get(0, 13) << 8 | get(0, 14));
        let adc = pll / (get(0, 18) & 127) / (get(0, 19) & 127) / get(0, 20);
        assert_eq!((dac, adc), (I2S_HZ, I2S_HZ));
    }

    #[test]
    fn trim_a_recording() {
        let mut x = vec![100i16; 22_050];
        for i in 8_000..12_000 {
            x[i] = (100.0 + 3_000.0 * (i as f32 * 0.1).sin()) as i16;
        }
        let (at, n) = super::trim(&mut x).unwrap();
        assert!((7_600..8_000).contains(&at) && (at + n) > 12_000 && at + n < 12_900, "{} {}", at, n);
        let top = x[at..at + n].iter().map(|v| v.unsigned_abs()).max().unwrap();
        assert!((28_000..30_000).contains(&top), "{}", top);
        assert!(super::trim(&mut vec![50i16; 9_000]).is_none());
    }
}
