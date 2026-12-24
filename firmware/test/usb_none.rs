//! Instead of usb_composite.rs in the machine that QEMU imitates: it has no
//! USB. The log goes to its serial port (main.rs: console_write).
//!
//! Copyright (c) 2026 haruka_apps. MIT License.

use core::sync::atomic::{AtomicBool, AtomicU32, Ordering};
use esp_hal::usb::otg::Usb;

pub const SAMPLE_RATE: u32 = 32_000;
pub static USB_CDC_ACTIVE: AtomicBool = AtomicBool::new(false);
pub static USB_AUDIO_STREAMING: AtomicBool = AtomicBool::new(false);
pub static USB_STATUS: AtomicU32 = AtomicU32::new(1);
pub static USB_BOOTLOADER_REQ: AtomicBool = AtomicBool::new(false);
pub static USB_ISO_PACKETS: AtomicU32 = AtomicU32::new(0);
pub static USB_ISO_UNDERRUNS: AtomicU32 = AtomicU32::new(0);
pub static USB_ISO_RESETS: AtomicU32 = AtomicU32::new(0);
pub static USB_LONGEST_GAP: AtomicU32 = AtomicU32::new(0);

pub fn cdc_write(_: &[u8]) {}
pub fn cdc_tx_is_empty() -> bool {
    true
}
pub fn cdc_read_byte() -> Option<u8> {
    None
}
pub fn leave_bus() {}
pub fn soft_disconnect(_: bool) {}
pub fn other_device_off() -> u32 {
    USB_CDC_ACTIVE.store(false, Ordering::Release); // the serial port stays
    0
}
pub fn other_device_done(_: u32) {}
pub fn enter_download_mode() -> ! {
    panic!("no download mode here");
}
pub fn ep_out_buf() -> &'static mut [u8] {
    &mut []
}

pub struct UsbComposite;

impl UsbComposite {
    pub fn new(usb: Usb<'static>) -> Self {
        core::mem::forget(usb);
        UsbComposite
    }
    pub fn poll(&mut self) {}
    pub fn pcm_len_frames(&self) -> usize {
        0
    }
    pub fn push_pcm(&self, _: &[i16]) {}
    pub fn clear_pcm(&self) {}
}
