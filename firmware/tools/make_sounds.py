#!/usr/bin/env python3
"""Calculate the 48 sounds of the music machine for the firmware:

    make_sounds.py APP_FOLDER OUT_FOLDER

writes sounds.bin (a table of 48 x (offset, length), then 16-bit samples at
22,050 Hz) and names.py. The sounds come from app/dsp.py; there are no
recordings.

Copyright (c) 2026 haruka_apps. MIT License.
"""
import os
import struct
import sys
import types

import numpy as np

app, out = sys.argv[1], sys.argv[2]
sys.modules.setdefault("pyxel", types.ModuleType("pyxel"))  # only the class Player needs it
sys.path.insert(0, app)
import dsp  # noqa: E402

table, data, at = b"", b"", 48 * 8
for i in range(48):
    x = np.round(np.clip(dsp.make(*divmod(i, 16)), -1, 1) * 32767).astype("<i2")
    table += struct.pack("<II", at, len(x))
    data += x.tobytes()
    at += len(x) * 2
with open(os.path.join(out, "sounds.bin"), "wb") as f:
    f.write(table + data)
with open(os.path.join(out, "names.py"), "w") as f:
    f.write("# (name, creature) of banks A, B and C. Made by tools/make_sounds.py.\nNAMES = [\n")
    for bank in dsp.NAMES:
        f.write("    [" + ", ".join(repr(tuple(n)) for n in bank) + "],\n")
    f.write("]\n")
print("48 sounds,", at, "bytes,", round((at - 384) / 2 / dsp.SR, 1), "seconds")
