import json, math
import place as q
from collections import defaultdict
PARTS=q.PARTS; BW,BH=q.BW,q.BH; bad=[p['ref'] for p in PARTS if not p['pos']]; assert not bad
POWER={'BAT_RAW','BAT_F','BAT_M','BAT_SW','VBUS','VBUS_USB','VSYS','5V0','5V_LED','CELL1','CELL2','CELL3','LX1','LX2','SW33'}
CL={**{n:3 for n in POWER},**{n:2 for n in('LCD_A','LCD_K','SPK_P','SPK_N','SPKO_P','SPKO_N','3V3','GND')},**{n:1 for n in('1V8','3V3A','3V3HP','HPL','HPR','HP_L','HP_R','BST33','VAUX','MICBIAS')}}
names=sorted({n for p in PARTS for n in p['pins'].values() if n}); nid={n:i for i,n in enumerate(names)}
K=[]   # 物：kind a b c d r mask tr vi clr net
def obj(kind,a,b,c,d,r,mask,tr,vi,clr,net=-1): K.append((kind,a,b,c,d,r,mask,int(tr),int(vi),clr,net))
for b in((-10,-10,BW+10,0),(-10,BH,BW+10,BH+10),(-10,-10,0,BH+10),(BW,-10,BW+10,BH+10)): obj(0,*b,0,7,1,1,.45)
for cx,cy in((0,0),(BW,0),(0,BH),(BW,BH)): obj(0,cx-2.2,cy-2.2,cx+2.2,cy+2.2,0,7,1,1,0)
obj(1,q.ICON[0],q.ICON[1],0,0,q.ICON[2]+.2,4,1,1,.1)
u6=next(p for p in PARTS if p['ref']=='U6'); f=u6['g']['fab']; ANT=(f[0]-.5,f[1]-1,f[2]+.5,f[1]+6.3); obj(0,40.6,*ANT[1:],0,7,1,1,0)
# 部品の足形が「線を引くな」と決めている所（microSD の下など）
from sexp import parse,find,find1
for p in PARTS:
    if p['kind']!='SD': continue
    L_,N_=p['fp'].split(':'); z_=parse(open(f'/usr/share/kicad/footprints/{L_}.pretty/{N_}.kicad_mod').read())[0]
    for z in find(z_,'zone'):
        P_=[q.rotp(float(a[1]),float(a[2]),p['rot']) for a in find(find1(find1(z,'polygon'),'pts'),'xy')]; P_=[(p['pos'][0]-x,p['pos'][1]+y) for x,y in P_]; xs=[a for a,_ in P_]; ys=[b_ for _,b_ in P_]
        obj(0,min(xs),min(ys),max(xs),max(ys),0,4,1,1,.03)
PRE=[]  # 先に決めておくビア (x,y,net)
def pre(x,y,n): PRE.append((round(x,2),round(y,2),n)); obj(1,x,y,0,0,.3,7,1,1,.16,nid[n]); obj(1,x,y,0,0,0,7,0,1,.3)
u7=next(p for p in PARTS if p['ref']=='U7'); ep=next(a for a in u7['g']['pads'] if a['n']=='33')
for i in(-1,0,1):
    for j in(-1,0,1): pre(ep['x']+i*1.1,ep['y']+j*1.1,'GND')
ux,uy=next(p for p in PARTS if p['ref']=='U3')['pos']
for d in(2.3,3.1,3.9): pre(ux-d,uy,'GND')
vx,vy=next(p for p in PARTS if p['ref']=='U4')['pos']
for d in(2.3,3.1,3.9,4.7): pre(vx-7.5,vy+d,'3V3')
pads=[]; units=[]; bynet=defaultdict(list)
fine={'U7','J2','U6','U9','U10','U11','J1','U3','U1','U2'}
for p in PARTS:
    seen=0
    for a in p['g']['pads']:
        mask={'F':1,'B':4}[p['side']]; d=a['d']
        if a['t']=='np_thru_hole':
            w,h=a['w'],a['h']
            if a['s']=='rect': obj(0,a['x']-w/2,a['y']-h/2,a['x']+w/2,a['y']+h/2,0,7,1,1,.35)
            else: obj(1,a['x'],a['y'],0,0,w/2,7,1,1,.27)
            continue
        if a['t']!='smd': mask=7
        n=p['pins'].get(a['n']); w,h=a['w'],a['h']; md=min(w,h)
        if a['s']=='circle' : s=(1,a['x'],a['y'],0,0,w/2)
        elif a['s']=='oval': r=md/2; s=(2,a['x']-(w/2-r),a['y']-(h/2-r),a['x']+(w/2-r),a['y']+(h/2-r),r)
        elif a['s']=='custom': obj(1,p['pos'][0],p['pos'][1],0,0,.8125,4,1,1,.16,nid[n]); s=(1,a['x'],a['y'],0,0,.15)
        else: s=(0,a['x']-w/2,a['y']-h/2,a['x']+w/2,a['y']+h/2,0)
        cl=3 if md>=.75 else 2 if md>=.45 else 1 if md>=.29 else 0
        if p['kind']=='R' and n in POWER and p['value'] not in('39R',): cl=0
        if p['kind']=='R' and n in('GND','3V3'): cl=min(cl,1)
        i=len(pads); pads.append((nid[n] if n else -1,mask,*s,a['x'],a['y'],md,int(a['t']=='smd'),cl))
        if not n: continue
        if n in('GND','3V3'):
            if a['t']!='smd' or (p['ref']=='U7' and a['n']=='33') or p['kind']=='HOLE': continue
            if p['ref']=='J2' and n=='GND' and a['n'].isdigit() and int(a['n']) in(14,15,16,18,19,20,22,23,24,26,27,28): continue
            if p['ref']=='J1' and a['n'] in('B1','B12'): continue
            if p['ref']=='U6' and a['n']=='41': continue
            if False:
                seen+=1
                if seen>1: continue
            units.append((nid[n],1,CL[n],0 if p['ref'] in fine else 5,[i]))
        else: bynet[n].append(i)
crit={'LX1':-9,'LX2':-9,'SW33':-9,'BST33':-8,'FB5':-7,'VAUX':-7,'EN5':-6,'PSSYNC':-6,'USB_DP':-5,'USB_DM':-5,'ILIM':-4,'SS':-4,'PR1':-4,'OV1':-4,'OV2':-4,'MIC_OP':-3,'MIC_ON':-3,'VSYS':-2,'BAT_RAW':-5,'BAT_F':-5,'BAT_M':-5,'BAT_SW':-5,'VBUS':-5,'VBUS_USB':-5}
one=[]
for n,v in bynet.items():
    # 同じ位置に重なる端子（USB-C の A1/B12 など）はまとめて扱っても害はない
    pts=[pads[i][8:10] for i in v]
    if len(v)<2: one.append(n); continue
    L=max(a[0] for a in pts)-min(a[0] for a in pts)+max(a[1] for a in pts)-min(a[1] for a in pts)
    units.append((nid[n],0,CL.get(n,0),crit.get(n,10+L/10),v))
with open('/tmp/route.in','w') as f:
    f.write(f'{BW} {BH} {len(names)}\n{len(K)}\n'); [f.write(' '.join(f'{x:g}' for x in k)+'\n') for k in K]
    f.write(f'{len(pads)}\n'); [f.write(' '.join(f'{x:.6g}' for x in k)+'\n') for k in pads]
    f.write(f'{len(units)}\n'); [f.write(f'{a} {b} {c} {d:g} {len(v)} '+' '.join(map(str,v))+'\n') for a,b,c,d,v in units]
json.dump(dict(names=names,pre=PRE,ant=ANT),open('/tmp/route.json','w'))
if __name__=='__main__': print('物',len(K),'端子',len(pads),'まとまり',len(units),'1 点だけ',one)
