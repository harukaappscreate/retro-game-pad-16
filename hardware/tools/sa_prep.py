# 置き場所の最適化の入力を作る。電源 IC のまわりは手で決めた並び（TI・Diodes の資料の考え方：入力と出力のコンデンサをすぐ横に）
import os, json; os.environ['NO_PL']='1'
import place as q
P={p['ref']:p for p in q.PARTS}
T={}
def tmpl(ic,cx,cy,items):   # 位置は「裏から見た」IC からのずれ
    T[ic]=(cx,cy,0)
    for r,(dx,dy,rot) in items.items(): T[r]=(cx-dx,cy+dy,rot)
tmpl('U3',24.5,38.6,dict(L1=(4.05,0,270),C15=(1.0,-3.08,0),C13=(1.5,-4.9,0),C14=(1.5,-6.95,0),C16=(1.5,3.35,0),C17=(1.5,5.4,0),C18=(1.5,7.45,0),C19=(-3.3,.25,180),R23=(-3.3,-1.25,0),R25=(-3.3,1.75,180),R24=(-1.05,3.6,90),R26=(-1.25,-3.5,270),R27=(-2.8,-3.5,90),Q3=(-5.5,-3.95,0)))
tmpl('U4',10.8,40.0,dict(C20=(0,2.75,0),L2=(4.5,0,0),C21=(0.65,-2.6,0),C22=(5.0,3.35,180),C23=(5.0,5.35,180)))
T['U1']=(41.5,34.5,0)
# LED のコンデンサは LED のすぐ横に、同じ向きでそろえる
leds=[p for p in q.PARTS if p['kind']=='LED']; caps=[p for p in q.PARTS if p['block']=='PADS' and p['kind']=='C' and p['pins']=={'1':'5V_LED','2':'GND'}][:16]
for l,c in zip(leds,caps): T[c['ref']]=(l['pos'][0]-5.6,l['pos'][1]+.1,270)
ATT=[ # (部品, 自分の端子, 相手, 相手の端子, 重み)
 ('C2','1','U1','2',4),('C4','1','U1','1',4),('C5','1','U1','8',5),('C12','1','U1','7',5),('C11','1','F2','2',2),('D3','1','F2','2',3),
 ('C24','1','U5','1',3),('C25','1','U5','5',4),('C26','1','U6','2',3),('C27','1','U6','2',4),('C28','1','U6','2',4),
 ('C30','1','J2','8',1.5),('C31','1','J2','7',3),('C32','1','J3','4',2),('C33','1','J3','4',4),
 ('C34','1','U7','2',4),('C35','1','U7','3',3),('C36','1','U7','3',5),('C37','1','U7','17',2.5),('C38','1','U7','17',5),('C39','1','U7','28',2.5),('C40','1','U7','28',5),('C41','1','U7','21',2.5),('C42','1','U7','21',5),('C43','1','U7','24',5),('C44','1','U7','12',4),
 ('C45','1','MK1','5',5),('C69','1','U8','5',4),('C77','1','U9','24',4),('C78','1','U10','24',4),('C79','1','U11','24',4),
 ('C46','2','U7','13',.3),('C47','2','U7','15',.3),('U5','5','U7','3',.6),('Q5','3','D9','1',.6),('Q5','2','U8','5',.4),('C68','1','Q5','2',2)]
W={n:3 for n in('BAT_RAW','BAT_F','BAT_M','BAT_SW','VBUS','VBUS_USB','PWR_G')}
W.update({n:3 for n in('PR1','OV1','OV2','ILIM','SS','CC1','CC2','MIC_OP','MIC_ON','SPK_P','SPK_N','IN_MIX','LINE_IN','LED_BUF','LED_IN','ADC_C1','ADC_C2','ADC_C3','ADC_C4','ADC_NTC','SD_CLK_R','BL_G','LCD_A','USB_DP','USB_DM')})
W.update(CELL1=.3,CELL2=.3,CELL3=.3,BAT_RAW=3)
SKIP={'GND','3V3','5V0','5V_LED','VSYS','1V8','3V3A','3V3HP','MICBIAS'}
names=sorted({n for p in q.PARTS for n in p['pins'].values() if n}); nid={n:i for i,n in enumerate(names)}
parts=[];fixed=[]
for i,p in enumerate(q.PARTS):
    mv=1
    if p['auto'] if 'auto' in p else (p['near'] is None): mv=0
    if p['ref'] in T: p['pos']=T[p['ref']][:2]; p['rot']=T[p['ref']][2]; mv=0; p['tm']=1
    x0,y0=p['pos']; rot0=p['rot']; geo=[]
    for r in(0,90,180,270):
        p['pos']=(0,0); p['rot']=r; g=q.geom(p); geo.append((g['crt'],[(a['x'],a['y'],nid[p['pins'].get(a['n'])] if p['pins'].get(a['n']) else -1) for a in g['pads'] if a['n']],[a['n'] for a in g['pads'] if a['n']]))
    m={'U7':1.5,'U1':.5,'U9':.7,'U10':.7,'U11':.7,'U6':.9,'J3':.5}.get(p['ref'],0)
    if m: geo=[((c[0]-m,c[1]-m,c[2]+m,c[3]+m),a,b_) for c,a,b_ in geo]
    p['pos']=(x0,y0); p['rot']=rot0; p['g']=q.geom(p)
    parts.append(dict(ref=p['ref'],mv=mv,x=x0,y=y0,r=rot0//90,geo=geo,B=p['side']=='B',nx=(p['near'] or (x0,y0))[0],ny=(p['near'] or (x0,y0))[1]))
occ=[list(o) for o in q.occ]
idx={p['ref']:i for i,p in enumerate(q.PARTS)}
# 既存の occ には自動で置いた部品も入っているので作り直す
occ=[]
for p in q.PARTS:
    if p['side']=='B' and p['kind']=='JACK': occ+=[(a['x']-a['w']/2-.2,a['y']-a['h']/2-.2,a['x']+a['w']/2+.2,a['y']+a['h']/2+.2) for a in p['g']['pads'] if a['n']=='TN']
    for a in p['g']['pads']:
        if a['t']!='smd': occ.append((a['x']-a['w']/2-.3,a['y']-a['h']/2-.3,a['x']+a['w']/2+.3,a['y']+a['h']/2+.3))
for p in q.PARTS:
    if p['kind']=='JACK': x,y=p['pos']; occ.append((x-5.7,y-9,x+5.7,y+11.7))
occ+=[(61.5,62.6,123.5,65.8),(98.4,.8,103.6,2.6),(102.5,8.2,121.5,16.9),(75.5,6.9,94.5,8.8),(168,6.6,180,9.4),(144,.8,153,3.6)]   # 文字を入れる場所
with open('/tmp/sa.in','w') as f:
    f.write(f'{q.BW} {q.BH} {len(parts)} {len(names)} {len(occ)} {len(q.circ)}\n')
    for n in names: f.write(f"{0 if n in SKIP else W.get(n,1)}\n")
    for p in parts:
        f.write(f"{p['mv']} {int(p['B'])} {p['x']} {p['y']} {p['r']} {p['nx']} {p['ny']} {len(p['geo'][0][1])}\n")
        for c,pd,_ in p['geo']: f.write(' '.join(map(str,c))+' '+' '.join(f'{a} {b} {n}' for a,b,n in pd)+'\n')
    for o in occ: f.write(' '.join(map(str,o))+'\n')
    for c in q.circ: f.write(' '.join(map(str,c))+'\n')
    A=[]
    for a,ap,b,bp,w in ATT:
        ia,ib=idx[a],idx[b]; A.append((ia,parts[ia]['geo'][0][2].index(ap),ib,parts[ib]['geo'][0][2].index(bp),w))
    f.write(f'{len(A)}\n'); [f.write(' '.join(map(str,a))+'\n') for a in A]
json.dump([p['ref'] for p in parts],open('/tmp/sa.refs','w'))
if __name__=='__main__': print('動かす部品',sum(p['mv'] for p in parts),'固定',sum(1-p['mv'] for p in parts))
