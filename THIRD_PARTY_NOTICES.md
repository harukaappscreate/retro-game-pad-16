# Third-party notices

## Hardware

- Most symbols and footprints come from the KiCad libraries (CC-BY-SA 4.0 with the KiCad library exception,
  https://www.kicad.org/libraries/license/). `ESP32-S3-WROOM-1_no_radio` in `hardware/lib` is a changed copy of KiCad's
  footprint: smaller keep-out area at the antenna, because no radio is used.
- The other parts in `hardware/lib` were drawn from the makers' data sheets.

## The page in the browser (`docs/`)

- Loads Pyxel 3.0.8 (https://github.com/kitao/pyxel, MIT, Copyright (c) 2018 Takashi Kitao) from cdn.jsdelivr.net,
  and through it Pyodide (MPL-2.0) and NumPy (BSD-3-Clause). None of them are copied into this repository.
- The font `haruka_apps_8.bdf` is by haruka_apps (MIT).

## Firmware (`firmware/dist/`)

The images contain Pyxel, MicroPython, ESP-IDF's boot program, Rust crates and others:
[firmware/THIRD_PARTY_NOTICES.md](firmware/THIRD_PARTY_NOTICES.md), texts in `firmware/licenses/`.
