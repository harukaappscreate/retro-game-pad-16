# 製造用ファイル：ガーバー・穴・部品の位置・部品表
import subprocess,os,csv,shutil,glob,zipfile,re,pcbnew
from collections import OrderedDict
import design as d
P='../'; N='retro-game-pad-16'; O=P+'manufacturing/'; shutil.rmtree(O,ignore_errors=True); os.makedirs(O+'gerber')
r=lambda *a:subprocess.run(['kicad-cli',*a],capture_output=True,text=True)
print(r('pcb','export','gerbers',P+N+'.kicad_pcb','-o',O+'gerber/','-l','F.Cu,In1.Cu,In2.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts').stdout[-60:])
r('pcb','export','drill',P+N+'.kicad_pcb','-o',O+'gerber/','--format','excellon','--excellon-separate-th','--generate-map','--map-format','gerberx2')
r('pcb','export','pos',P+N+'.kicad_pcb','-o',O+N+'_positions.csv','--format','csv','--units','mm','--side','both','--exclude-dnp') if 0 else r('pcb','export','pos',P+N+'.kicad_pcb','-o',O+N+'_positions.csv','--format','csv','--units','mm','--side','both')
g=OrderedDict()
for p in d.PARTS:
    if p['nobom']: continue
    g.setdefault((p['value'],p['fp'].split(':')[-1],p['mpn'],p['side']),[]).append(p['ref'])
with open(O+N+'_bom.csv','w',newline='') as f:
    w=csv.writer(f); w.writerow(['Refs','Qty','Value','Package','MPN','Side'])
    for (v,fp,m,s),x in g.items(): w.writerow([' '.join(x),len(x),v,fp,m or 'any (see value)','bottom' if s=='B' else 'top'])
z=zipfile.ZipFile(O+N+'_gerbers.zip','w',zipfile.ZIP_DEFLATED); [z.write(x,os.path.basename(x)) for x in sorted(glob.glob(O+'gerber/*'))]; z.close()
for x in sorted(glob.glob(O+'**',recursive=True)): 
    if os.path.isfile(x): print(os.path.getsize(x),x[len(O):])
