# checks

Reports of KiCad 10.0.9 for the files in this repository (2026-12-24).

- `ERC.rpt` (schematic): 0 errors, 7 warnings. Seven symbols come from KiCad 7 and differ from the library of KiCad 10.
- `DRC.rpt` (board): 0 errors, 0 unconnected pads, 182 warnings:
  175 footprints differ from the library of KiCad 10, 6 parts at the edge have their outline cut by the edge,
  and one line of the display's frame is cut by a hole.

A clean report does not mean that the board works. It has not been manufactured.
