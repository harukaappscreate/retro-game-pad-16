#!/bin/bash
# Build the firmware of RETRO GAME PAD 16: ./build.sh  ->  dist/*.bin
#
# It fetches esp32-pyxel (v0.3.5, same author), changes it with
# esp32-pyxel.patch, adds the files of this folder and the four programs of
# ../app, and builds that. What the computer needs is listed in README.md.
#
# ./build.sh test   also makes a version for the board of esp32-pyxel.
#
# Copyright (c) 2026 haruka_apps. MIT License.
set -e
cd "$(dirname "$0")"
HERE=$PWD
APP=$HERE/../docs
BASE=${BASE:-$HERE/work/esp32-pyxel}
COMMIT=ff006ce

if [ ! -d "$BASE" ]; then
    mkdir -p "$(dirname "$BASE")"
    git clone -q https://github.com/harukaappscreate/esp32-pyxel "$BASE"
    git -C "$BASE" checkout -q $COMMIT
    git -C "$BASE" apply "$HERE/esp32-pyxel.patch"
fi
cp src/*.rs test/*.rs "$BASE/firmware/src/"
cp python/* "$BASE/python/"

# The programs; the numbers are their places in the list, and their pads.
ROMS=$BASE/roms
rm -rf "$ROMS"
program() { # FOLDER MAIN.PY
    mkdir -p "$ROMS/$1"
    cp "$APP/$2" "$ROMS/$1/main.py"
    cp "$APP/pad16.py" "$APP/haruka_apps_8.bdf" "$ROMS/$1/"
}
program 1_retro_game_pad_16 main.py
program 2_pad_defense defense.py
program 3_knob_breaker breaker.py
program 4_gal_reversi_twilight reversi.py
mkdir "$ROMS/4_gal_reversi_twilight/reversi"
cp "$APP"/reversi/*.png "$APP/reversi/lines.json" "$ROMS/4_gal_reversi_twilight/reversi/"
cp rom/dsp.py "$ROMS/1_retro_game_pad_16/"
python3 tools/make_sounds.py "$APP" "$ROMS/1_retro_game_pad_16"

"$BASE/build.sh" "$@"
mkdir -p dist
rm -f dist/*
cp "$BASE"/dist/* dist/
