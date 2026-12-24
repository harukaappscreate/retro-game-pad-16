import sys,io,subprocess,numpy as np,cairosvg
from PIL import Image,ImageDraw,ImageFont
import pcbnew
P='../retro-game-pad-16.kicad_pcb'; x0,y0,x1,y1=map(float,sys.argv[1:5]); out=sys.argv[5]; W=1500
subprocess.run(['kicad-cli','pcb','export','svg',P,'-o','/tmp/cu.svg','-l','B.Cu','--page-size-mode','0','--exclude-drawing-sheet'],capture_output=True)
b=pcbnew.LoadBoard(P); T=pcbnew.ToMM; s=W/(x1-x0); im=Image.new('RGB',(W,int((y1-y0)*s)),(20,24,30)); d=ImageDraw.Draw(im,'RGBA'); f=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',15)
import zlib
def col(n): 
    if n=='GND': return (52,74,64)
    h=zlib.crc32(n.encode()); return (110+h%145,110+(h>>8)%145,110+(h>>16)%145)
X=lambda v:((v-50)-x0)*s; Y=lambda v:((v-40)-y0)*s
for z in b.Zones():
    if z.IsOnLayer(pcbnew.B_Cu) and z.GetNetname():
        ps=z.GetFilledPolysList(pcbnew.B_Cu)
        for i in range(ps.OutlineCount()):
            o=ps.Outline(i); pts=[(X(T(o.CPoint(k).x)),Y(T(o.CPoint(k).y))) for k in range(o.PointCount())]
            if len(pts)>2: d.polygon(pts,fill=col(z.GetNetname()))
for t in b.GetTracks():
    if t.Type()!=pcbnew.PCB_VIA_T and t.GetLayer()==pcbnew.B_Cu: a,c=t.GetStart(),t.GetEnd(); w=T(t.GetWidth())*s; p=[(X(T(a.x)),Y(T(a.y))),(X(T(c.x)),Y(T(c.y)))]; d.line(p,fill=col(t.GetNetname()),width=max(1,int(w))); [d.ellipse((u-w/2,v-w/2,u+w/2,v+w/2),fill=col(t.GetNetname())) for u,v in p]
seen=set()
for fp in b.GetFootprints():
    for a in fp.Pads():
        if not a.IsOnLayer(pcbnew.B_Cu): continue
        bb=a.GetBoundingBox(); r=(X(T(bb.GetLeft())),Y(T(bb.GetTop())),X(T(bb.GetRight())),Y(T(bb.GetBottom()))); d.rectangle(r,fill=col(a.GetNetname()),outline=(255,255,255)); 
        if 0<r[0]<W: d.text((r[0]+1,r[1]+1),a.GetNetname()[:9],fill=(0,0,0),font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',11))
for t in b.GetTracks():
    if t.Type()==pcbnew.PCB_VIA_T: p=t.GetPosition(); u,v,r=X(T(p.x)),Y(T(p.y)),.3*s; d.ellipse((u-r,v-r,u+r,v+r),fill=col(t.GetNetname()),outline=(255,255,255)); d.ellipse((u-r/2,v-r/2,u+r/2,v+r/2),fill=(0,0,0))
for fp in b.GetFootprints():
    if fp.IsFlipped(): p=fp.GetPosition(); d.text((X(T(p.x))-10,Y(T(p.y))-8),fp.GetReference(),fill=(255,240,90),font=f)
im.transpose(Image.FLIP_LEFT_RIGHT) if 0 else im.save(out)
