# RETRO GAME PAD 16 (rev 0.1)

**A 16-pad music machine that runs [Pyxel](https://github.com/kitao/pyxel), the retro game engine for Python.
Swap `main.py` and the same pads, knobs and lights belong to a game.**

### ▶ [Play it in your browser](https://harukaappscreate.github.io/retro-game-pad-16/)

[![The board with its music machine running](images/playing.gif)](https://harukaappscreate.github.io/retro-game-pad-16/)

The page draws the front of this board and runs the same `main.py` as the firmware. Hit the pads, turn the knobs, record your
voice, switch to the games.

An entry for **Retro Board Jam 2026** (fabPlane) by haruka_apps.

> **This is an unofficial project, not affiliated with Pyxel, its author, Espressif or fabPlane.**
> **The board has not been manufactured or tested yet.** Use at your own risk. No warranty.

## The firmware runs on a chip that I know

The firmware is built on **[esp32-pyxel](https://github.com/harukaappscreate/esp32-pyxel)**, my own port of Pyxel to the
ESP32-S3. It already runs on real hardware, and Pyxel's official samples run on it unchanged (some of the 3D ones slowly).
This board uses the same chip (ESP32-S3 N16R8) and the same wires to the screen.

The four programs of this board have run on a real ESP32-S3, a FREENOVE board with an ILI9341 display and none of this
board's other parts (2026-12-24):

| Program | What it does with the board | Pictures per second, measured |
|---|---|---|
| Music machine (`main.py`) | 48 sounds and 16 of your own, 8 patterns of 16 steps, knobs for pitch, tone, tempo and echo | 28.8 to 29.2 |
| PAD DEFENSE | The 16 pads are 16 parts of the sky. Hit the one that glows red | 29.3 |
| KNOB BREAKER | One knob moves the bat, the other tilts it. Two players: a knob each | 29.3 |
| GAL REVERSI TWILIGHT | Upper pads pick the column, lower pads the row. Only legal places are lit | 28.9 |

The display takes 31 ms for a full picture, so 30 is about the most it can show.

**What this does not show:** the pads, lights, knobs, codec, microphone and battery circuits of this board. Their drivers are
written, build, and have run in an emulator with stand-ins for the parts. [firmware/README.md](firmware/README.md) says
exactly what has been checked.

| | | |
|---|---|---|
| ![Pad Defense](images/pad_defense.png) | ![Knob Breaker](images/knob_breaker.png) | ![Gal Reversi Twilight](images/gal_reversi.png) |

## The board

| Front | Back |
|---|---|
| ![Front](images/board_front.png) | ![Back](images/board_back.png) |

190 x 126 mm, 4 layers, 243 parts. White solder mask, black silkscreen, ENIG. The picture on the back is drawn in gold.

| Part | What it does |
|---|---|
| ESP32-S3-WROOM-1 N16R8 | 16 MB flash, 8 MB PSRAM. No radio is used |
| 2.8" IPS display, 320 x 240 | Newhaven NHD-2.8-240320AF-CSXP-F (ST7789VI). Its flat cable plugs into a connector under the panel |
| 16 pads | Kailh Choc switches, each with an RGB light that shines through the board |
| 18 buttons | D-pad, A B X Y, PLAY (START), REC, ONE SHOT, LOOP, EDIT (SELECT), DEL, BANK A to D |
| 2 knobs and a slider | Endless knobs that can be pressed; the slider is the volume |
| TLV320AIC3100 codec | Speaker (28 mm, 8 Ω), PHONES, a microphone, and AUDIO IN for sampling from a cable |
| microSD | Wired. The firmware does not use it yet |
| USB-C | Power, programming, sound for a computer, and a drive for your own programs |
| 4 x AAA | Alkaline or NiMH, in two polarized holders |


### Batteries, and what can go wrong

- A cell the wrong way round makes no contact in the holder. Behind it, a FET blocks reversed voltage.
- USB comes first. When it is plugged in, the batteries are cut off. They are never charged.
- 3.7 V lithium cells have the same size as AAA. Four of them would be 16 V: the switch-over chip cuts them off above about 7.6 V.
- Every cell is measured by itself. The firmware says when old and new cells are mixed, or when one is empty.
- A resettable fuse, a temperature sensor, and a converter that stops below about 3.4 V.

These are design values from the data sheets. They have not been measured.

## Building one

Nobody has built it yet, so take this as the plan. No soldering by hand is planned: the factory places the parts of both sides.

1. **Order the board with assembly.** Upload `hardware/manufacturing/retro-game-pad-16_gerbers.zip`: 4 layers, 190 x 126 mm,
   1.6 mm, white solder mask, black silkscreen, ENIG. The parts list is `..._bom.csv`, the places are in `..._positions.csv`.
   Ask for assembly on both sides, and check in the preview that the polarized parts are turned the right way.
2. **Buy what the factory does not place:** the display (Newhaven NHD-2.8-240320AF-CSXP-F), a flat 28 mm speaker (8 Ω, 1 W, with
   a 2-pin JST-PH plug), 16 key caps for Kailh Choc V1, 18 caps for the Omron buttons (B32 series), 2 knobs for a 6 mm shaft,
   4 standoffs with screws (M3, about 15 mm: the battery holders are 11.3 mm high), 4 AAA cells.
   The battery holders (2 x Keystone 1078) are in the parts list, but can be hard to get: on 2026-12-26 DigiKey had none and
   Mouser had some. The board is designed to run from USB-C without them, so they can be left out and added later.
3. **Check the power first**, without display and batteries: plug in USB-C, switch POWER on, and measure at the test points on the
   back: 5V0, 3V3 and 1V8 against GND. The board does not say which way is on; the lamp next to POWER does.
4. **Display:** unplug USB. Fold the flat cable under the panel, push it into J2 (it has contacts on both sides), close the lock,
   and fix the panel inside the black frame with foam tape of about 3 mm. J2 is 2.1 mm high and sits under the panel.
5. **Speaker:** plug it into J6 and stick it into the circle on the back.
6. **Caps, knobs, legs.**
7. **Firmware:** connect USB-C and write `firmware/dist/retro_game_pad_16_full.bin` to address `0x0`
   ([how](firmware/README.md#put-it-on-the-board)). The music machine starts.
8. **Batteries:** four of the same kind and age, alkaline or NiMH, as printed on the back.

## Pins

| GPIO | | GPIO | |
|---|---|---|---|
| 1, 2, 3, 41, 42 | Display RST, DC, CS, SCK, MOSI | 39, 40 | I2C SDA, SCL: three TCA9555 (0x20 to 0x22), codec (0x18) |
| 45 | Backlight | 38 | A button has changed |
| 4 to 7, 8, 9 | Cells 1 to 4, temperature, volume | 46 | Lights |
| 10 to 13 | microSD D3, CMD, CLK, D0 | 14, 21 and 47, 48 | FX 1 and FX 2 |
| 15 to 18 | I2S: from the codec, to the codec, BCLK, WS | 19, 20 | USB |

Which button is on which line of the three TCA9555: [firmware/src/parts.rs](firmware/src/parts.rs).

## Files

| Folder | |
|---|---|
| [hardware](hardware) | KiCad project (made with KiCad 7, checked with KiCad 10), [schematic as PDF](hardware/retro-game-pad-16-schematic.pdf), `manufacturing/` with Gerbers, parts list and positions, [checks](hardware/checks): 0 errors, 0 unconnected |
| [firmware](firmware) | Source, how to build, and `dist/` with files to flash |
| [docs](docs) | The page in the browser. The firmware takes its programs from here |

To try the page on your computer: `cd docs; python3 -m http.server`, then http://localhost:8000 .
On the board, any program is a folder with a `main.py`: copy it to the USB drive. [How to use the pads in your own
program](firmware/README.md#your-own-program).

## How AI was used

I chose the idea, the look, the parts that must be there, the games and the names, tried the page and the programs on my own
hardware, and ran the checks in KiCad 10. An AI assistant, **Claude** (Anthropic), did the design work and wrote the code:

- It read the data sheets, picked the parts and wrote scripts that make the schematic and the board (`hardware/tools`).
  The router is one of these scripts, too.
- It wrote the programs, the page and the firmware, and tested them in a browser and in Espressif's QEMU.
- The portraits in GAL REVERSI TWILIGHT were made with an image AI, for my earlier game of that name.

What we learned:

- Drawing the parts at their real size early changed the design. Buttons with pins would have taken the place of the batteries;
  the board uses flat ones.
- Labels that look fine on an empty board can disappear under a key cap. We saw it in the browser version, not in KiCad.
- Python is quick enough for a picture 30 times per second, not for a drum. So the second core plays a pad by itself, and
  Python hears about it afterwards.
- Trying the programs on a real ESP32-S3 found what the emulator did not: a wrong button.

## License

MIT (c) 2026 haruka_apps. Parts by others: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
