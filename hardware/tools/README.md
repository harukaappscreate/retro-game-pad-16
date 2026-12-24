# tools

The scripts that made this board. They were written for KiCad 7.0.11 on Linux (`pcbnew`, `kicad-cli`), with NumPy,
Pillow and CairoSVG, and run in this folder. Comments are in Japanese.

1. `design.py`: every part, what it is wired to, and the places that are fixed. The rest is made from this file.
2. `make_lib.py`: symbols and footprints that KiCad does not have (`../lib`).
3. `check.py`: does every pin exist, is every net used twice, are there two outputs on one net?
4. `make_sch.py`: the schematic, one page for each block. `netcmp.py` compares its netlist (exported to
   `../retro-game-pad-16.net`) with `design.py`.
5. `sa_prep.py`, `sa.cpp`, `sa_take.py`, `place.py`: small parts move next to what they belong to (simulated annealing).
6. `route_prep.py`, `route.cpp`: the router. `make_pcb.py` puts the result, the copper planes, the silkscreen
   (`silk.py`) and the icon (`icon.npz`) into the board. `fill.py` runs KiCad's design rule check.
7. `orient.py`, `pcbcheck.py`: reads the finished board again: polarity of the batteries, pin 1 of the display,
   all 16 lights, every pad against `design.py`.
8. `fab.py`: Gerber and drill files, parts list, positions. `view.py`: the flat pictures.

`route.cpp`'s results are not in this folder; the finished board is.
