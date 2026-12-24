# 置き場所と配線の結果から KiCad 7 の基板を作る。4 層：表 / GND / 3.3 V / 裏
import sys, json, math, os, pcbnew, numpy as np, cv2
from pcbnew import FromMM as MM, ToMM, VECTOR2I
import design, place, fplib
OUT='../'; NAME='retro-game-pad-16'; OX,OY=50.0,40.0
rec=json.load(open(OUT+'symbol_records.json')); BW,BH=place.BW,place.BH
MM=lambda v:pcbnew.FromMM(float(v))
def V(x,y): return VECTOR2I(MM(round(float(OX+x),4)),MM(round(float(OY+y),4)))
F,I1,I2,B=pcbnew.F_Cu,pcbnew.In1_Cu,pcbnew.In2_Cu,pcbnew.B_Cu; FS,BS=pcbnew.F_SilkS,pcbnew.B_SilkS
b=pcbnew.BOARD(); b.SetCopperLayerCount(4)
b.SetLayerName(I1,'GND'); b.SetLayerName(I2,'PWR_3V3')
ds=b.GetDesignSettings(); ds.SetBoardThickness(MM(1.6)); ds.m_TrackMinWidth=MM(.15); ds.m_ViasMinSize=MM(.6); ds.m_MinThroughDrill=MM(.2); ds.m_MinClearance=MM(.15); ds.m_CopperEdgeClearance=MM(.3); ds.m_HoleClearance=MM(.2); ds.m_HoleToHoleMin=MM(.25); ds.m_SilkClearance=0; ds.m_NetSettings.m_DefaultNetClass.SetClearance(MM(.15)); ds.m_HoleClearance=MM(.18)
nets={}
for p in design.PARTS:
    for n in p['pins'].values():
        if n and n not in nets: ni=pcbnew.NETINFO_ITEM(b,n); b.Add(ni); nets[n]=ni
PL={p['ref']:p for p in place.PARTS}; mx=0
for p in design.PARTS:
    lib,name=p['fp'].split(':'); q=PL[p['ref']]
    f=pcbnew.FootprintLoad(OUT+'lib/NeoParts.pretty' if lib=='NeoParts' else f'/usr/share/kicad/footprints/{lib}.pretty',name); f.SetFPID(pcbnew.LIB_ID(lib,name)); f.SetReference(p['ref']); f.SetValue(p['value'])
    x,y=q['pos']; cen=(0,0)
    if q['kind'] in('ENC','RV'): c=fplib.fp(p['fp'])['fab']; cen=((c[0]+c[2])/2,(c[1]+c[3])/2)
    dx,dy=place.rotp(-cen[0],-cen[1],q['rot']); x+=dx if q['side']=='F' else -dx; y+=dy
    b.Add(f); f.SetPosition(V(x,y)); f.SetOrientationDegrees(q['rot'])
    if q['side']=='B': f.Flip(V(x,y),True)
    r=rec[p['ref']]; f.SetPath(pcbnew.KIID_PATH('/'+r['sheet']+'/'+r['sym'])); f.SetProperty('Sheetname',r['sheetname']); f.SetProperty('Sheetfile',r['sheetfile'])
    if p['mpn']: f.SetProperty('MPN',p['mpn'])
    if p['nobom']: f.SetAttributes(f.GetAttributes()|pcbnew.FP_EXCLUDE_FROM_BOM|pcbnew.FP_EXCLUDE_FROM_POS_FILES)
    for a in f.Pads():
        n=p['pins'].get(a.GetNumber())
        if n: a.SetNet(nets[n])
    # 計算に使った位置と KiCad の位置が同じか
    G=sorted((round(a['x'],2),round(a['y'],2)) for a in q['g']['pads'] if not(a['s']=='rect' and a['t']=='np_thru_hole')); H=sorted((round(ToMM(a.GetPosition().x)-OX,2),round(ToMM(a.GetPosition().y)-OY,2)) for a in f.Pads())
    e=max((math.hypot(u[0]-v[0],u[1]-v[1]) for u,v in zip(G,H)),default=0); mx=max(mx,e)
    if len(G)!=len(H) or e>.03: print('位置の違い',p['ref'],len(G),len(H),e)
    t=f.Reference(); t.SetTextSize(VECTOR2I(MM(.8),MM(.8))); t.SetTextThickness(MM(.12)); f.Value().SetVisible(False)
    t.SetVisible(False)
print('KiCad と計算の位置の差 最大 %.3f mm'%mx)
def shp(layer,w,kind,*a):
    s=pcbnew.PCB_SHAPE(b); s.SetLayer(layer); s.SetWidth(MM(w)); s.SetShape(kind); return s
def line(x0,y0,x1,y1,layer=FS,w=.15): s=shp(layer,w,pcbnew.SHAPE_T_SEGMENT); s.SetStart(V(x0,y0)); s.SetEnd(V(x1,y1)); b.Add(s)
def circ(x,y,r,layer=FS,w=.15,fill=False): s=shp(layer,w,pcbnew.SHAPE_T_CIRCLE); s.SetStart(V(x,y)); s.SetEnd(V(x+r,y)); s.SetFilled(fill); b.Add(s)
def arc(cx,cy,sx,sy,layer,w): s=shp(layer,w,pcbnew.SHAPE_T_ARC); s.SetCenter(V(cx,cy)); s.SetStart(V(sx,sy)); s.SetArcAngleAndEnd(pcbnew.EDA_ANGLE(90,pcbnew.DEGREES_T)); b.Add(s)
def poly(pts,layer,w=0): 
    s=shp(layer,w,pcbnew.SHAPE_T_POLY); s.SetFilled(True); ps=pcbnew.SHAPE_POLY_SET(); ps.NewOutline()
    for x,y in pts: ps.Append(MM(round(OX+x,4)),MM(round(OY+y,4)))
    s.SetPolyShape(ps); b.Add(s)
def text(s,x,y,h=1.0,layer=FS,bold=False,just=0,rot=0):
    t=pcbnew.PCB_TEXT(b); t.SetText(s); t.SetPosition(V(x,y)); t.SetLayer(layer); t.SetTextSize(VECTOR2I(MM(h),MM(h))); t.SetTextThickness(MM(h*(.2 if bold else .15)))
    if layer==BS: t.SetMirrored(True)
    if just: t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT if just<0 else pcbnew.GR_TEXT_H_ALIGN_RIGHT)
    if rot: t.SetTextAngle(pcbnew.EDA_ANGLE(rot,pcbnew.DEGREES_T))
    b.Add(t)
R=5.0; E=pcbnew.Edge_Cuts
line(R,0,BW-R,0,E,.1); line(BW,R,BW,BH-R,E,.1); line(BW-R,BH,R,BH,E,.1); line(0,BH-R,0,R,E,.1); arc(R,R,0,R,E,.1); arc(BW-R,R,BW-R,0,E,.1); arc(BW-R,BH-R,BW,BH-R,E,.1); arc(R,BH-R,R,BH,E,.1)
# ---- 配線
J=json.load(open(sys.argv[2] if len(sys.argv)>2 else './route_best.json')); names=J['names']; LY=[F,I2,B]; nt=nv=0
if len(sys.argv)>1 and os.path.exists(sys.argv[1]):
    for l in open(sys.argv[1]):
        a=l.split(); n=nets[names[int(a[1])]]
        if a[0]=='S':
            t=pcbnew.PCB_TRACK(b); t.SetStart(V(float(a[2]),float(a[3]))); t.SetEnd(V(float(a[4]),float(a[5]))); t.SetWidth(MM(float(a[6]))); t.SetLayer(LY[int(a[7])]); t.SetNet(n); b.Add(t); nt+=1
        else: J['pre'].append((float(a[2]),float(a[3]),names[int(a[1])]))
seen=set()
for x,y,n in J['pre']:
    if (round(x,2),round(y,2)) in seen: continue
    seen.add((round(x,2),round(y,2)))
    v=pcbnew.PCB_VIA(b); v.SetPosition(V(x,y)); v.SetDrill(MM(.3)); v.SetWidth(MM(.6)); v.SetNet(nets[n]); b.Add(v); nv+=1
# U7 の GND の足は、まん中の大きな面へまっすぐつなぐ
_u=PL['U7']; _e=next(a for a in _u['g']['pads'] if a['n']=='33')
for a in _u['g']['pads']:
    if a['n']!='33' and _u['pins'].get(a['n'])=='GND':
        dx,dy=_e['x']-a['x'],_e['y']-a['y']; q=(a['x']+(math.copysign(1.2,dx) if abs(dx)>abs(dy) else 0),a['y']+(math.copysign(1.2,dy) if abs(dy)>abs(dx) else 0))
        t=pcbnew.PCB_TRACK(b); t.SetStart(V(a['x'],a['y'])); t.SetEnd(V(*q)); t.SetWidth(MM(.2)); t.SetLayer(B); t.SetNet(nets['GND']); b.Add(t); nt+=1
print('線',nt,'ビア',nv)
# ---- SW4 の GND の足：面とのつながりが 1 本だけなので、短い線を足す（手で足すスポーク）
def sg(x0,y0,x1,y1,n=24): return [(x0+(x1-x0)*i/n,y0+(y1-y0)*i/n) for i in range(n+1)]
_a=next(a for a in PL['SW4']['g']['pads'] if a['n']=='2'); best=None
for k in range(24):
    t=k*math.pi/12; e=(_a['x']+1.9*math.cos(t),_a['y']+1.9*math.sin(t)); mn=9
    for q in b.GetTracks():
        if q.GetNetname()=='GND' or not q.IsOnLayer(F): continue
        p0,p1=q.GetStart(),q.GetEnd(); s=(ToMM(p0.x)-OX,ToMM(p0.y)-OY,ToMM(p1.x)-OX,ToMM(p1.y)-OY,ToMM(q.GetWidth())/2); dx,dy=s[2]-s[0],s[3]-s[1]; L_=dx*dx+dy*dy
        for x,y in sg(_a['x'],_a['y'],*e):
            u=0 if L_==0 else min(1,max(0,((x-s[0])*dx+(y-s[1])*dy)/L_)); mn=min(mn,math.hypot(x-s[0]-u*dx,y-s[1]-u*dy)-s[4]-.15)
    if not best or mn>best[0]: best=(mn,e)
print('SW4 の線 すき間 %.2f mm'%best[0]); t=pcbnew.PCB_TRACK(b); t.SetStart(V(_a['x'],_a['y'])); t.SetEnd(V(*best[1])); t.SetWidth(MM(.3)); t.SetLayer(F); t.SetNet(nets['GND']); b.Add(t)
# ---- 組み立て機の目印（表 3・裏 3）。ほかの銅から離れた所を探して置く
def cop(layer):
    o=[]
    for t in b.GetTracks():
        if t.Type()==pcbnew.PCB_VIA_T: p=t.GetPosition(); o.append((ToMM(p.x)-OX,ToMM(p.y)-OY,ToMM(p.x)-OX,ToMM(p.y)-OY,.3))
        elif t.GetLayer()==layer: p,q=t.GetStart(),t.GetEnd(); o.append((ToMM(p.x)-OX,ToMM(p.y)-OY,ToMM(q.x)-OX,ToMM(q.y)-OY,ToMM(t.GetWidth())/2))
    return o
def sd(x,y,s): dx,dy=s[2]-s[0],s[3]-s[1]; L=dx*dx+dy*dy; t=0 if L==0 else min(1,max(0,((x-s[0])*dx+(y-s[1])*dy)/L)); return math.hypot(x-s[0]-t*dx,y-s[1]-t*dy)-s[4]
fn=0
for ly,sd_ in((F,'F'),(B,'B')):
    C=cop(ly); PB=[]
    for p in place.PARTS:
        if p['side']==sd_: PB.append(p['g']['crt'])
        PB+= [(a['x']-a['w']/2,a['y']-a['h']/2,a['x']+a['w']/2,a['y']+a['h']/2) for a in p['g']['pads'] if a['t']!='smd' or p['side']==sd_]
    for gx,gy in((8,14),(182,14),(8,112)):
        best=None
        for i in range(-60,61):
            for j in range(-60,61):
                x,y=gx+i*.25,gy+j*.25
                if x<3 or y<3 or x>BW-3 or y>BH-3 or any(q[0]-1.3<x<q[2]+1.3 and q[1]-1.3<y<q[3]+1.3 for q in PB): continue
                k=math.hypot(x-gx,y-gy)
                if best and k>=best[0]: continue
                if min(sd(x,y,s) for s in C)<1.25: continue
                best=(k,x,y)
        _,x,y=best; fn+=1
        f=pcbnew.FootprintLoad('/usr/share/kicad/footprints/Fiducial.pretty','Fiducial_1mm_Mask2mm'); f.SetFPID(pcbnew.LIB_ID('Fiducial','Fiducial_1mm_Mask2mm')); f.SetReference(f'FID{fn}'); b.Add(f); f.SetPosition(V(x,y))
        if ly==B: f.Flip(V(x,y),True)
        f.SetAttributes(f.GetAttributes()|pcbnew.FP_BOARD_ONLY|pcbnew.FP_EXCLUDE_FROM_BOM|pcbnew.FP_EXCLUDE_FROM_POS_FILES); f.Reference().SetVisible(False); f.Value().SetVisible(False); print('目印',f.GetReference(),sd_,x,y)
# ---- ベタ
def zone(layer,net,pts,pri=0,solid=False,clr=.2):
    z=pcbnew.ZONE(b); z.SetLayer(layer); z.SetNet(nets[net]); o=z.Outline(); o.NewOutline()
    for x,y in pts: o.Append(MM(OX+x),MM(OY+y))
    z.SetLocalClearance(MM(clr)); z.SetMinThickness(MM(.2)); z.SetThermalReliefGap(MM(.2)); z.SetThermalReliefSpokeWidth(MM(.3)); z.SetAssignedPriority(pri)
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL if solid else pcbnew.ZONE_CONNECTION_THT_THERMAL); z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS); b.Add(z)
box=lambda x0,y0,x1,y1:[(x0,y0),(x1,y0),(x1,y1),(x0,y1)]
full=box(.5,.5,BW-.5,BH-.5)
for ly,n in((F,'GND'),(I1,'GND'),(I2,'3V3'),(B,'GND')): zone(ly,n,full)
ux,uy=PL['U3']['pos']; vx,vy=PL['U4']['pos']
zone(B,'VSYS',box(ux-1.6,uy-8.1,ux+.35,uy-1.25),2,True); zone(B,'5V0',box(ux-1.6,uy+1.25,ux+.35,uy+8.6),2,True)
zone(B,'3V3',box(vx-8.4,vy-1.8,vx-5.1,vy+6.5),2,True)
for n_,a_,b_ in(('LX1',-1.72,-.35),('LX2',.35,1.72)): zone(B,n_,box(ux-5.6,uy+a_,ux-.95,uy+b_),3,True,.15)
# ---- アイコン：裏の GND の面の上に、レジストの窓を絵の形に開ける（金めっきが見える）
m=np.load('icon.npz')['a'].astype('uint8'); n=m.shape[0]; D=54.4; k=D/n
cs,h=cv2.findContours(cv2.copyMakeBorder(m,2,2,2,2,cv2.BORDER_CONSTANT),cv2.RETR_CCOMP,cv2.CHAIN_APPROX_NONE)
cxm,cym,_=place.ICON; ps=pcbnew.SHAPE_POLY_SET(); area=0
def conv(c):
    a=cv2.approxPolyDP(c,.6,True)[:,0,:].astype(float)-2; return [(cxm-(x+.5-n/2)*k, cym+(y+.5-n/2)*k) for x,y in a]
num=0
for i,c in enumerate(cs):
    if h[0][i][3]!=-1 or len(c)<4: continue
    q=conv(c)
    if len(q)<3: continue
    ps.NewOutline(); [ps.Append(MM(round(OX+x,4)),MM(round(OY+y,4))) for x,y in q]; oi=ps.OutlineCount()-1; j=h[0][i][2]; num+=1
    while j!=-1:
        q=conv(cs[j])
        if len(q)>=3: hi=ps.NewHole(oi); [ps.Append(MM(round(OX+x,4)),MM(round(OY+y,4)),oi,hi) for x,y in q]
        j=h[0][j][0]
ps.Fracture(pcbnew.SHAPE_POLY_SET.PM_FAST)
for i in range(ps.OutlineCount()):
    one=pcbnew.SHAPE_POLY_SET(); one.AddOutline(ps.Outline(i)); s=shp(pcbnew.B_Mask,0,pcbnew.SHAPE_T_POLY); s.SetFilled(True); s.SetPolyShape(one); b.Add(s)
print('アイコンの形',num,ps.OutlineCount())
exec(open('./silk.py').read())
out=OUT+NAME+'.kicad_pcb'; b.Save(out); print('保存',out)
