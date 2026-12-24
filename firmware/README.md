# Firmware of RETRO GAME PAD 16

Built on **[esp32-pyxel](https://github.com/harukaappscreate/esp32-pyxel)**, my own port of
[Pyxel](https://github.com/kitao/pyxel) to the ESP32-S3. That one runs on real hardware
(FREENOVE ESP32-S3 + ILI9341). This board uses the same chip (ESP32-S3 N16R8) and the same wires to the
screen. What this folder adds are the parts that are new on this board, and a sound engine for the pads.

## What has been checked, and what has not

**The board has not been manufactured, so this firmware has never run on it.** Its programs have run on another
ESP32-S3.

| | |
|---|---|
| It builds from a fresh clone (`build.sh`) | yes |
| It runs in Espressif's QEMU, with stand-ins for the board's parts (`test/`) | yes: all four programs start, react to pads, buttons and knobs, and go back to the list |
| The four programs run on a real ESP32-S3 (FREENOVE with ILI9341, `./build.sh test`): 28.8 to 29.3 pictures per second, no errors in 6 minutes | yes, 2026-12-24 |
| Its music is the music of the browser version | yes: 3 seconds from QEMU and from NumPy differ by about -44 dB |
| The tables for switches, lights, batteries and the codec's clocks | checked by tests on a computer (`test/engine_test`) |
| Screen, codec, microphone, knobs, slider, lights, battery readings on the real parts | **not tested**. Written from the data sheets |
| The time from a pad to its sound | **not measured** |
| microSD | **not used yet** |

This is an unofficial project, not affiliated with Pyxel, its author or Espressif. No warranty.

## Put it on the board

`dist/retro_game_pad_16_full.bin` is for an empty board and goes to address `0x0`:

    esptool --chip esp32s3 write-flash 0x0 retro_game_pad_16_full.bin

The board gets no power while its POWER switch is off, also from USB. If the computer does not see it, hold BOOT (on the back), press RESET, let go of BOOT.
Later updates can use `retro_game_pad_16_app.bin` at `0x10000`; your own programs on the drive stay.

## Use

- Switch on: the music machine starts.
- Hold EDIT for a second: the list of programs. Hit pad 1 to 4 to start one, or use UP, DOWN and A.
- PUT IN GAMES (USB DRIVE): the board becomes a USB drive. Copy a folder with a `main.py` for Pyxel onto it
  and it is in the list. Most 2D programs work; esp32-pyxel's README says what does not.

## Your own program

    import pyxel
    import pad16                       # copy docs/pad16.py next to your main.py

    pad16.update()                     # once per frame
    pad16.pads()                       # pads hit in this frame, 0 to 15
    pad16.pad(3), pad16.hit("PLAY")    # held, and just pressed
    pad16.turn                         # clicks of the two knobs
    pad16.leds([0xFF0000] * 16)        # the lights

The same file works in the browser and on a computer. D-pad, A, B, X, Y, PLAY (= START) and EDIT (= SELECT)
are also Pyxel's gamepad, so ordinary games need no change.

## How it works

- Core 0 runs Python, Pyxel and the program. Core 1 sends the picture, reads the buttons and makes the sound.
- **A pad is heard without waiting for Python.** Python tells core 1 once what each pad plays. Core 1 starts the
  sound itself when the switch closes, and Python hears about it later, for lights and recording. By calculation
  (1 to 5 ms for the switch, 12 ms of sound buffer) that is under 20 ms. It has not been measured.
- The pattern player counts samples, not frames, so its rhythm does not depend on the picture.
- The 48 sounds have no recordings behind them: `../docs/dsp.py` calculates them when the firmware is built.
- Batteries: every cell is measured by itself. If one is much weaker than the others, the screen says that old and new
  ones are mixed. If one is empty, or it is 60 degrees warm, lights and speaker go off and the screen gets dark.

| File | |
|---|---|
| `src/parts.rs` | What is wired to what; the rules for switches, lights, batteries, codec. No hardware access |
| `src/wires.rs` | The pins: I2C, I2S, SPI, pulse counter, converter, backlight |
| `src/engine.rs` | 20 voices, pattern player, tone knob, echo |
| `src/board.rs` | Both cores meet here |
| `python/` | Python's module `_pad16`, and the search of the reversi game in C (the same moves as in Python) |
| `rom/dsp.py` | Takes the place of `docs/dsp.py` on the board |
| `esp32-pyxel.patch` | What changes in esp32-pyxel v0.3.5: display (ST7789), start-up, list, partitions |
| `test/` | Stand-ins for QEMU, and tests for a computer |

## Build

Needs Rust with the `esp` toolchain ([espup](https://github.com/esp-rs/espup)), `espflash`, git, make, gcc,
Python 3 and NumPy. `build.sh` fetches esp32-pyxel and MicroPython. One line of the toolchain's standard library must
be changed first; `build.sh` stops and says how.

    ./build.sh                                     # about 10 minutes, then dist/*.bin
    ./build.sh test                                # also for esp32-pyxel's own board: without the new parts
    cd test/engine_test && cargo test              # the rules of the board

For QEMU (`qemu-system-xtensa -M esp32s3`), build `work/esp32-pyxel/firmware` with the feature `qemu`.
`test/fake_script.rs` says which pads are pressed at which picture.

## License

MIT (c) 2026 haruka_apps. The images in `dist/` contain Pyxel, MicroPython and other software by others:
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) and `licenses/`, from esp32-pyxel.
