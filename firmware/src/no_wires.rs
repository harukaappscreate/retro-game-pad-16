//! With the feature `ili9341` the program runs on the board that esp32-pyxel
//! was made for (FREENOVE ESP32-S3 and a panel ILI9341). It has none of the
//! parts of RETRO GAME PAD 16: buttons come from the page, sound goes to USB.
//!
//! Copyright (c) 2026 haruka_apps. MIT License.

use crate::parts::LIGHT_BYTES;

pub struct Wires;

impl Wires {
    pub fn write(&mut self, _: u8, _: &[u8]) -> bool {
        false
    }
    pub fn read(&mut self, _: u8, _: u8, _: &mut [u8]) -> bool {
        false
    }
    pub fn key_changed(&self) -> bool {
        false
    }
    pub fn knobs(&self) -> [i16; 2] {
        [0; 2]
    }
    pub fn analog(&mut self) -> Option<(usize, u16)> {
        None
    }
    pub fn lights(&mut self, _: &[u8; LIGHT_BYTES]) -> bool {
        true
    }
    pub fn backlight(&mut self, _: u8) {}
    pub fn sound_room(&mut self) -> bool {
        false
    }
    pub fn sound_put(&mut self, _: &[[i16; 2]]) {}
    pub fn sound_take(&mut self, _: &mut [[i16; 2]]) -> usize {
        0
    }
}
