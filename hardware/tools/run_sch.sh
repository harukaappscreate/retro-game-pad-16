set -e
python3 check.py > /tmp/chk.txt; grep -E "誤り" /tmp/chk.txt; python3 make_sch.py; cd ..
kicad-cli sch export pdf retro-game-pad-16.kicad_sch -o retro-game-pad-16-schematic.pdf >/dev/null 2>&1; kicad-cli sch export netlist retro-game-pad-16.kicad_sch -o retro-game-pad-16.net >/dev/null 2>&1; cd tools; python3 netcmp.py
rm -f /tmp/pg*; pdftoppm -r 90 -png ../retro-game-pad-16-schematic.pdf /tmp/pg; pdfinfo -f 1 -l 10 ../retro-game-pad-16-schematic.pdf | grep "size:" | sort | uniq -c | head -12
