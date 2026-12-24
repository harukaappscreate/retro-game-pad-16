//! Only for QEMU: its ESP32-S3 has no instructions that begin a division or a
//! root (recip0.s and so on). Each of the known sequences gets its result from
//! the first instruction that can give it; the others do nothing.
//!
//! Copyright (c) 2026 haruka_apps. MIT License.

/// a / b, rounded, on the bits.
fn divide(a: u32, b: u32) -> u32 {
    let sign = (a ^ b) & 1 << 31;
    let (ea, eb) = ((a >> 23 & 255) as i32, (b >> 23 & 255) as i32);
    if ea == 0 {
        return if eb == 0 { 0x7FC0_0000 } else { sign };
    }
    if eb == 0 || ea == 255 {
        return sign | 0x7F80_0000;
    }
    if eb == 255 {
        return sign;
    }
    let (ma, mb) = ((a & 0x7F_FFFF | 0x80_0000) as u64, (b & 0x7F_FFFF | 0x80_0000) as u64);
    let mut e = ea - eb + 127;
    let mut q = (ma << 25) / mb; // 24 or 25 bits after the point
    if q < 1 << 25 {
        q <<= 1;
        e -= 1;
    }
    q = (q + 2) >> 2;
    if q == 1 << 24 {
        q >>= 1;
        e += 1;
    }
    match e {
        i32::MIN..=0 => sign,
        255.. => sign | 0x7F80_0000,
        _ => sign | (e as u32) << 23 | q as u32 & 0x7F_FFFF,
    }
}

fn root(a: u32) -> u32 {
    let e = (a >> 23 & 255) as i32;
    if e == 0 || a >> 31 != 0 || e == 255 {
        return if a >> 31 != 0 && e != 0 { 0x7FC0_0000 } else { a };
    }
    let mut m = (a & 0x7F_FFFF | 0x80_0000) as u64;
    let mut e = e - 127;
    if e & 1 != 0 {
        m <<= 1;
        e -= 1;
    }
    let want = m << 25; // its root has 24 bits and one more
    let (mut r, mut bit) = (0u64, 1u64 << 24);
    while bit != 0 {
        if (r | bit) * (r | bit) <= want {
            r |= bit;
        }
        bit >>= 1;
    }
    let r = (r + 1) >> 1;
    ((e / 2 + 127) as u32) << 23 | r as u32 & 0x7F_FFFF
}

const ONE: u32 = 0x3F80_0000;

/// Do what the instruction at `pc` means; `f`: the 16 registers in the frame of
/// the exception. False: it is an unknown one.
#[inline(never)]
pub unsafe fn does(pc: u32, f: *mut u32) -> bool {
    let get = |n: u32| f.add(n as usize).read();
    let set = |n: u32, v: u32| f.add(n as usize).write(v);
    let words = (pc & !3) as *const u32;
    let two = words.read_volatile() as u64 | (words.add(1).read_volatile() as u64) << 32;
    let code = (two >> ((pc & 3) * 8)) as u32 & 0xFF_FFFF;
    let (r, s, t) = (code >> 12 & 15, code >> 8 & 15, code >> 4 & 15);
    match (code >> 16, code & 15) {
        // maddn.s, divn.s: the result is there already
        (0x6A | 0x7A, 0) => {}
        (0xFA, 0) => match t {
            3 => set(r, [0, ONE, 0x4000_0000, 0x3F00_0000][s as usize & 3]), // const.s
            7 | 9 | 11 | 14 => {}                                           // div0, sqrt0, nexp01, addexp
            8 => set(r, divide(ONE, get(s))),                               // recip0.s
            10 => set(r, divide(ONE, root(get(s)))),                        // rsqrt0.s
            12 => set(r, root(get(s))),                                     // mksadj.s
            13 => set(r, divide(get(s), get(r))),                           // mkdadj.s
            15 => set(r, get(s)),                                           // addexpm.s
            _ => return false,
        },
        _ => return false,
    }
    true
}
