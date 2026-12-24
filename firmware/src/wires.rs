//! The pins of RETRO GAME PAD 16 (besides display and USB).
//!
//! Copyright (c) 2026 haruka_apps. MIT License.
//!
//! What this does has not been seen on the board: there was none yet when it
//! was written.

use crate::parts::{I2S_HZ, LIGHT_BYTES, LIGHT_HZ};
use esp_hal::analog::adc::{Adc, AdcCalCurve, AdcConfig, AdcPin, Attenuation};
use esp_hal::dma::{DmaRxStreamBuf, DmaTxBuf, DmaTxStreamBuf};
use esp_hal::gpio::{DriveMode, Input, InputConfig, Pull};
use esp_hal::i2c::master::{Config as I2cConfig, I2c, SoftwareTimeout};
use esp_hal::i2s::master::{Channels, DataFormat, I2s, I2sRx, I2sRxDmaTransfer, I2sTx, I2sTxDmaTransfer, TdmConfig};
use esp_hal::ledc::channel::{self, ChannelIFace};
use esp_hal::ledc::timer::{self, TimerIFace};
use esp_hal::ledc::{LSGlobalClkSource, Ledc, LowSpeed};
use esp_hal::pcnt::channel::{CtrlMode, EdgeMode};
use esp_hal::pcnt::{unit::Counter, Pcnt};
use esp_hal::peripherals as p;
use esp_hal::spi::master::{Config as SpiConfig, Spi, SpiDma, SpiDmaTransfer};
use esp_hal::spi::Mode;
use esp_hal::time::{Duration, Rate};
use esp_hal::{dma_rx_stream_buffer, dma_tx_buffer, dma_tx_stream_buffer, Blocking};

pub struct Pins {
    pub i2c: (p::I2C0<'static>, p::GPIO39<'static>, p::GPIO40<'static>),
    pub key_int: p::GPIO38<'static>,
    pub knobs: (p::PCNT<'static>, p::GPIO14<'static>, p::GPIO21<'static>, p::GPIO47<'static>, p::GPIO48<'static>),
    pub adc: (
        p::ADC1<'static>,
        p::GPIO4<'static>,
        p::GPIO5<'static>,
        p::GPIO6<'static>,
        p::GPIO7<'static>,
        p::GPIO8<'static>,
        p::GPIO9<'static>,
    ),
    pub lights: (p::SPI3<'static>, p::DMA_CH2<'static>, p::GPIO46<'static>),
    pub backlight: (p::LEDC<'static>, p::GPIO45<'static>),
    /// Codec's output, codec's input, bit clock, word clock.
    pub sound: (
        p::I2S0<'static>,
        p::DMA_CH1<'static>,
        p::GPIO15<'static>,
        p::GPIO16<'static>,
        p::GPIO17<'static>,
        p::GPIO18<'static>,
    ),
}

type Cal = AdcCalCurve<p::ADC1<'static>>;
type AdcOn<P> = AdcPin<P, p::ADC1<'static>, Cal>;

struct Analog {
    adc: Adc<'static, p::ADC1<'static>, Blocking>,
    c1: AdcOn<p::GPIO4<'static>>,
    c2: AdcOn<p::GPIO5<'static>>,
    c3: AdcOn<p::GPIO6<'static>>,
    c4: AdcOn<p::GPIO7<'static>>,
    ntc: AdcOn<p::GPIO8<'static>>,
    vol: AdcOn<p::GPIO9<'static>>,
    turn: usize,
}

enum Chain {
    Idle(SpiDma<'static, Blocking>, DmaTxBuf),
    Busy(SpiDmaTransfer<'static, Blocking, DmaTxBuf>),
    Gone,
}

enum Out {
    Idle(I2sTx<'static, Blocking>, DmaTxStreamBuf),
    Busy(I2sTxDmaTransfer<'static, Blocking, DmaTxStreamBuf>),
    Gone,
}

enum In {
    Idle(I2sRx<'static, Blocking>, DmaRxStreamBuf),
    Busy(I2sRxDmaTransfer<'static, Blocking, DmaRxStreamBuf>),
    Gone,
}

pub struct Wires {
    i2c: I2c<'static, Blocking>,
    key_int: Input<'static>,
    knobs: (Counter<'static, 0>, Counter<'static, 1>),
    analog: Analog,
    chain: Chain,
    out: Out,
    ins: In,
    backlight: channel::Channel<'static, LowSpeed>,
}

/// One piece is 1.45 ms. Eight of them are as long as core 1 may be away.
pub const PIECE_BYTES: usize = crate::engine::PIECE * 8;
const OUT_BYTES: usize = PIECE_BYTES * 8;
const IN_BYTES: usize = 4096;

impl Wires {
    pub fn new(pins: Pins) -> Self {
        let i2c = I2c::new(
            pins.i2c.0,
            I2cConfig::default()
                .with_frequency(Rate::from_khz(400))
                .with_software_timeout(SoftwareTimeout::Transaction(Duration::from_millis(2))),
        )
        .unwrap()
        .with_sda(pins.i2c.1)
        .with_scl(pins.i2c.2);

        let up = InputConfig::default().with_pull(Pull::Up);
        let pcnt = Pcnt::new(pins.knobs.0);
        macro_rules! knob {
            ($unit:expr, $a:expr, $b:expr) => {{
                let u = $unit;
                let (a, b) = (Input::new($a, up), Input::new($b, up));
                let (ia, ib) = (a.peripheral_input(), b.peripheral_input());
                // 12.8 us; the board has 10k and 10 nF besides.
                u.set_filter(Some(1023)).unwrap();
                u.clear();
                u.channel0.set_ctrl_signal(ia.clone());
                u.channel0.set_edge_signal(ib.clone());
                u.channel0.set_ctrl_mode(CtrlMode::Reverse, CtrlMode::Keep);
                u.channel0.set_input_mode(EdgeMode::Increment, EdgeMode::Decrement);
                u.channel1.set_ctrl_signal(ib);
                u.channel1.set_edge_signal(ia);
                u.channel1.set_ctrl_mode(CtrlMode::Reverse, CtrlMode::Keep);
                u.channel1.set_input_mode(EdgeMode::Decrement, EdgeMode::Increment);
                u.resume();
                let counter = u.counter.clone();
                core::mem::forget((a, b, u));
                counter
            }};
        }
        let knobs = (knob!(pcnt.unit0, pins.knobs.1, pins.knobs.2), knob!(pcnt.unit1, pins.knobs.3, pins.knobs.4));

        let mut c = AdcConfig::new();
        const FULL: Attenuation = Attenuation::_11dB;
        let (c1, c2, c3, c4, ntc, vol) = (
            c.enable_pin_with_cal::<_, Cal>(pins.adc.1, FULL),
            c.enable_pin_with_cal::<_, Cal>(pins.adc.2, FULL),
            c.enable_pin_with_cal::<_, Cal>(pins.adc.3, FULL),
            c.enable_pin_with_cal::<_, Cal>(pins.adc.4, FULL),
            c.enable_pin_with_cal::<_, Cal>(pins.adc.5, FULL),
            c.enable_pin_with_cal::<_, Cal>(pins.adc.6, FULL),
        );
        let analog = Analog { adc: Adc::new(pins.adc.0, c), c1, c2, c3, c4, ntc, vol, turn: 0 };

        let spi =
            Spi::new(pins.lights.0, SpiConfig::default().with_frequency(Rate::from_hz(LIGHT_HZ)).with_mode(Mode::_0))
                .unwrap()
                .with_mosi(pins.lights.2)
                .with_dma(pins.lights.1);
        // The line is low between two pictures (else the first light sees a 1).
        p::SPI3::regs().ctrl().modify(|_, w| w.d_pol().clear_bit());
        let chain = Chain::Idle(spi, dma_tx_buffer!(LIGHT_BYTES + 4).unwrap());

        let mut ledc = Ledc::new(pins.backlight.0);
        ledc.set_global_slow_clock(LSGlobalClkSource::APBClk);
        // It stays for ever.
        let timer = alloc::boxed::Box::leak(alloc::boxed::Box::new(ledc.timer::<LowSpeed>(timer::Number::Timer0)));
        timer
            .configure(timer::config::Config {
                duty: timer::config::Duty::Duty10Bit,
                clock_source: timer::LSClockSource::APBClk,
                frequency: Rate::from_khz(20),
            })
            .unwrap();
        let mut backlight = ledc.channel(channel::Number::Channel0, pins.backlight.1);
        backlight
            .configure(channel::config::Config { timer, duty_pct: 0, drive_mode: DriveMode::PushPull })
            .unwrap();

        // The receiver takes both clocks from the transmitter.
        let config = TdmConfig::new_tdm_philips()
            .with_sample_rate(Rate::from_hz(I2S_HZ))
            .with_data_format(DataFormat::Data16Channel16)
            .with_channels(Channels::STEREO)
            .with_signal_loopback(true);
        let i2s = I2s::new(pins.sound.0, pins.sound.1, config).unwrap();
        let tx = i2s.i2s_tx.with_bclk(pins.sound.4).with_ws(pins.sound.5).with_dout(pins.sound.3).build();
        let rx = i2s.i2s_rx.with_din(pins.sound.2).build();
        let mut w = Wires {
            i2c,
            key_int: Input::new(pins.key_int, up),
            knobs,
            analog,
            chain,
            out: Out::Idle(tx, dma_tx_stream_buffer!(OUT_BYTES, PIECE_BYTES)),
            ins: In::Idle(rx, dma_rx_stream_buffer!(IN_BYTES, 256)),
            backlight,
        };
        w.sound_room(); // the codec needs the bit clock before anything else
        w
    }

    pub fn write(&mut self, chip: u8, data: &[u8]) -> bool {
        self.i2c.write(chip, data).is_ok()
    }

    pub fn read(&mut self, chip: u8, register: u8, data: &mut [u8]) -> bool {
        self.i2c.write_read(chip, &[register], data).is_ok()
    }

    /// Has a line of the expanders changed since it was read?
    pub fn key_changed(&self) -> bool {
        self.key_int.is_low()
    }

    /// Steps of the two knobs since the start (they wrap around).
    pub fn knobs(&self) -> [i16; 2] {
        [self.knobs.0.get(), self.knobs.1.get()]
    }

    /// One reading after the other, in mV: 0 to 3 the batteries, 4 the
    /// temperature, 5 the volume slider (every second time).
    pub fn analog(&mut self) -> Option<(usize, u16)> {
        let a = &mut self.analog;
        let which = if a.turn & 1 == 0 { 5 } else { a.turn / 2 };
        let v = match which {
            0 => a.adc.read_oneshot(&mut a.c1),
            1 => a.adc.read_oneshot(&mut a.c2),
            2 => a.adc.read_oneshot(&mut a.c3),
            3 => a.adc.read_oneshot(&mut a.c4),
            4 => a.adc.read_oneshot(&mut a.ntc),
            _ => a.adc.read_oneshot(&mut a.vol),
        }
        .ok()?;
        a.turn = (a.turn + 1) % 10;
        Some((which, v))
    }

    /// False: the last picture is still on its way.
    pub fn lights(&mut self, bits: &[u8; LIGHT_BYTES]) -> bool {
        let (spi, mut buf) = match core::mem::replace(&mut self.chain, Chain::Gone) {
            Chain::Idle(s, b) => (s, b),
            Chain::Busy(t) if t.is_done() => t.wait(),
            t => {
                self.chain = t;
                return false;
            }
        };
        buf.set_length(LIGHT_BYTES);
        buf.as_mut_slice()[..LIGHT_BYTES].copy_from_slice(bits);
        self.chain = match spi.write_buffer(LIGHT_BYTES, buf) {
            Ok(t) => Chain::Busy(t),
            Err((_, s, b)) => Chain::Idle(s, b),
        };
        true
    }

    pub fn backlight(&mut self, percent: u8) {
        let _ = self.backlight.set_duty(percent.min(100));
    }

    /// Is there room for the next piece? Starts the stream again if it ran dry.
    pub fn sound_room(&mut self) -> bool {
        if let Out::Busy(t) = &mut self.out {
            let room = t.available_bytes();
            if room < OUT_BYTES - PIECE_BYTES {
                return room >= PIECE_BYTES;
            }
        }
        let (tx, mut buf) = match core::mem::replace(&mut self.out, Out::Gone) {
            Out::Idle(tx, buf) => (tx, buf),
            Out::Busy(t) => t.stop(),
            Out::Gone => return false,
        };
        buf.push_with(|b| {
            b.fill(0);
            b.len()
        });
        self.out = match tx.write(buf) {
            Ok(t) => Out::Busy(t),
            Err((_, tx, buf)) => Out::Idle(tx, buf),
        };
        false
    }

    pub fn sound_put(&mut self, frames: &[[i16; 2]]) {
        if let Out::Busy(t) = &mut self.out {
            // SAFETY: any bytes are fine.
            t.push(unsafe { core::slice::from_raw_parts(frames.as_ptr() as *const u8, core::mem::size_of_val(frames)) });
        }
    }

    /// Fetch what the converter has sent, or begin with it.
    pub fn sound_take(&mut self, frames: &mut [[i16; 2]]) -> usize {
        if let In::Busy(t) = &mut self.ins {
            if t.available_bytes() < IN_BYTES - 512 {
                // SAFETY: any bytes are fine.
                let b = unsafe {
                    core::slice::from_raw_parts_mut(frames.as_mut_ptr() as *mut u8, core::mem::size_of_val(frames))
                };
                return t.pop(b) / 4;
            }
        }
        // The first time, or nobody came for too long.
        self.ins = match core::mem::replace(&mut self.ins, In::Gone) {
            In::Idle(rx, buf) => match rx.read(buf) {
                Ok(t) => In::Busy(t),
                Err((_, rx, buf)) => In::Idle(rx, buf),
            },
            In::Busy(t) => {
                let (rx, buf) = t.stop();
                In::Idle(rx, buf)
            }
            In::Gone => In::Gone,
        };
        0
    }
}
