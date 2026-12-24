# design.py の部品を置く。pos があるものは固定、near のものは近くの空きへ自動で置く
import math, json, sys
import fplib
from design import *
B,F='B','F'
# ---- 置く
import os
PL=os.path.join(os.path.dirname(os.path.abspath(__file__)),'placement.json')
if os.path.exists(PL) and not os.environ.get('NO_PL'):
    _pl=json.load(open(PL))
    for p in PARTS:
        if not p['pos'] and p['ref'] in _pl: p['pos']=tuple(_pl[p['ref']][:2]); p['rot']=_pl[p['ref']][2]; p['auto']=1
def rotb(b,r):
    x0,y0,x1,y1=b
    return {0:(x0,y0,x1,y1),90:(y0,-x1,y1,-x0),180:(-x1,-y1,-x0,-y0),270:(-y1,x0,-y0,x1)}[r%360]
def rotp(x,y,r): return {0:(x,y),90:(y,-x),180:(-x,-y),270:(-y,x)}[r%360]
def geom(p):
    f=fplib.fp(p['fp']); o={}
    cen=(0,0)
    if p['kind'] in('ENC','RV'): b=f['fab']; cen=((b[0]+b[2])/2,(b[1]+b[3])/2)
    flip=-1 if p['side']==B else 1
    def tr(x,y):
        x,y=rotp(x-cen[0],y-cen[1],p['rot']); return flip*x+p['pos'][0], y+p['pos'][1]
    def trb(b):
        a=tr(b[0],b[1]); c=tr(b[2],b[3]); return (min(a[0],c[0]),min(a[1],c[1]),max(a[0],c[0]),max(a[1],c[1]))
    crt=f['crt']
    if p['kind']=='S3': b=f['fab']; crt=(b[0]-1.2,b[1]-.6,b[2]+1.2,b[3]+1.2)
    if p['kind']=='JACK': crt=(-5.3,-6.2,5.3,8.7)
    if p['kind']=='SD': b=f['fab']; crt=(b[0]-1,b[1]-.9,b[2]+1,8.2)
    pads=[]
    for q in f['pads']:
        x,y=tr(q['x'],q['y']); w,h=(q['w'],q['h']) if p['rot']%180==0 else (q['h'],q['w']); d=q['d'] and (q['d'] if p['rot']%180==0 else q['d'][::-1])
        pads.append(dict(n=q['n'],t=q['t'],s=q['s'],x=x,y=y,w=w,h=h,d=d))
    return dict(crt=trb(crt),fab=trb(f['fab']),pads=pads)
hit=lambda a,b,g=0:a[0]<b[2]+g and b[0]<a[2]+g and a[1]<b[3]+g and b[1]<a[3]+g
ICON=(152.0,53.4,27.6)
legs=[(5.6,5.6),(BW-5.6,5.6),(5.6,BH-5.6),(BW-5.6,BH-5.6)]
occ=[]   # 裏で使えない箱
circ=[(ICON[0],ICON[1],ICON[2]+.4)]+[(x,y,4.8) for x,y in legs]
def circhit(b,c):
    x=min(max(c[0],b[0]),b[2]); y=min(max(c[1],b[1]),b[3]); return math.hypot(x-c[0],y-c[1])<c[2]
for p in PARTS:
    if p['pos']:
        g=geom(p); p['g']=g
        if p['side']==B:
            occ.append(g['crt'])
            if p['kind']=='JACK': occ+= [(q['x']-q['w']/2-.2,q['y']-q['h']/2-.2,q['x']+q['w']/2+.2,q['y']+q['h']/2+.2) for q in g['pads'] if q['n']=='TN']
        for q in g['pads']:
            if q['t'] in('thru_hole','np_thru_hole') : occ.append((q['x']-q['w']/2-.3,q['y']-q['h']/2-.3,q['x']+q['w']/2+.3,q['y']+q['h']/2+.3))
fail=[]
for p in PARTS:
    if p['pos']: continue
    nx,ny=p['near']; best=None
    for rad in [x*.5 for x in range(0,130)]:
        n=max(1,int(2*math.pi*rad/.6)); c=[]
        for k in range(n):
            a=2*math.pi*k/n; x,y=round((nx+rad*math.cos(a))*4)/4,round((ny+rad*math.sin(a))*4)/4
            for r in(0,90):
                p['pos']=(x,y); p['rot']=r; b=geom(p)['crt']
                if b[0]<1 or b[1]<1 or b[2]>BW-1 or b[3]>BH-1: continue
                if any(hit(b,o,.12) for o in occ) or any(circhit(b,q) for q in circ): continue
                c.append((math.hypot(x-nx,y-ny),r,x,y))
        if c: best=min(c); break
    if not best: fail.append(p['ref']); p['pos']=None; continue
    _,p['rot'],x,y=best; p['pos']=(x,y); p['g']=geom(p); occ.append(p['g']['crt']); p['dist']=round(best[0],1)
if __name__=='__main__':
    # 確かめる：裏の部品どうし・表どうし・穴との重なり
    err=[]
    for s in(B,F):
        L=[p for p in PARTS if p['side']==s and p['pos']]
        for i,a in enumerate(L):
            for b in L[i+1:]:
                if hit(a['g']['crt'],b['g']['crt'],-.02): err.append((a['ref'],a['value'],b['ref'],b['value'],s))
    for a in PARTS:
        if a['side']==F and a['pos']:
            for q in a['g']['pads']:
                if q['t']=='smd': continue
                h=(q['x']-q['w']/2,q['y']-q['h']/2,q['x']+q['w']/2,q['y']+q['h']/2)
                if circhit(h,circ[0]): err.append(('icon',a['ref'],a['value']))
                for b in PARTS:
                    if b['side']==B and b['pos'] and hit(h,b['g']['crt'],-.02) and not(b['kind']=='LED' and a['kind']=='CHOC'): err.append(('hole',a['ref'],a['value'],b['ref'],b['value']))
    for b in PARTS:
        if b['side']==B and b['pos'] and circhit(b['g']['crt'],(ICON[0],ICON[1],ICON[2])): err.append(('icon',b['ref'],b['value']))
    print('parts',len(PARTS),'back',sum(p['side']==B for p in PARTS),'front',sum(p['side']==F for p in PARTS),'fail',fail)
    print('overlaps',len(err)); [print(e) for e in err[:40]]
    far=sorted([(p.get('dist',0),p['ref'],p['value'],p['block']) for p in PARTS],reverse=True)[:14]; print('far',far)
    npads=sum(len([q for q in p['g']['pads'] if q['n']]) for p in PARTS if p['pos']); nth=sum(len([q for q in p['g']['pads'] if q['t']!='smd']) for p in PARTS if p['pos'])
    print('pads',npads,'holes',nth); blk={}
    for p in PARTS: blk[p['block']]=blk.get(p['block'],0)+1
    print(blk)
