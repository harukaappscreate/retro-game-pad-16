# 標準に無い部品の記号と足形を作る。寸法は各社の図面から（2026-12-24 に内蔵ブラウザで図を見て読んだ）
import os, math, uuid
from sexp import *
OUT='../lib/'; os.makedirs(OUT+'NeoParts.pretty',exist_ok=True)
S=Sym; G=2.54
def U(): return str(uuid.uuid4())
def font(h=False): return [S('effects'),[S('font'),[S('size'),1.27,1.27]]]+([S('hide')] if h else [])
def symbol(name,ref,left,right,w,fp,desc,url=''):
    n=max(len(left),len(right)); top=round((n-1)/2)*G
    body=[S('symbol'),name+'_0_1',[S('rectangle'),[S('start'),-w/2,top+G],[S('end'),w/2,top-n*G],[S('stroke'),[S('width'),.254],[S('type'),S('default')]],[S('fill'),[S('type'),S('background')]]]]
    ps=[S('symbol'),name+'_1_1']
    for sd,lst in((0,left),(1,right)):
        for i,p in enumerate(lst):
            if not p: continue
            num,nm,ty=p; ps.append([S('pin'),S(ty),S('line'),[S('at'),(-w/2-G) if sd==0 else (w/2+G),top-i*G,0 if sd==0 else 180],[S('length'),G],[S('name'),nm,font()],[S('number'),str(num),font()]])
    pr=lambda k,v,x,y,h=False:[S('property'),k,v,[S('at'),x,y,0],font(h)]
    return [S('symbol'),name,[S('pin_names'),[S('offset'),1.016]],[S('in_bom'),S('yes')],[S('on_board'),S('yes')],pr('Reference',ref,0,top+2*G),pr('Value',name,0,top-(n+1)*G),pr('Footprint',fp,0,0,True),pr('Datasheet',url,0,0,True),pr('ki_description',desc,0,0,True),body,ps]
P='passive'; I='input'; PI='power_in'; PO='power_out'; O='output'; OC='open_collector'; N='no_connect'
SY=[
 symbol('TPS2121','U',[(7,'IN1',PI),None,(6,'PR1',I),(5,'OV1',I),None,(2,'IN2',PI),None,(3,'CP2',I),(4,'OV2',I)],[(1,'OUT',PO),(8,'OUT',P),None,(9,'ST',OC),None,(10,'ILIM',P),(11,'SS',P),None,(12,'GND',PI)],17.78,'Package_DFN_QFN:Texas_VQFN-HR-12_2x2.5mm_P0.5mm','2.7-22 V priority power mux, RUX-12','https://www.ti.com/lit/ds/symlink/tps2121.pdf'),
 symbol('TPS63070','U',[(12,'VIN',PI),(13,'VIN',P),None,(14,'EN',I),(1,'PS/SYNC',I),(15,'VSEL',I),(3,'VAUX',P),(11,'L1',P),(9,'L2',P)],[(7,'VOUT',PO),(8,'VOUT',P),None,(5,'FB',I),(6,'FB2',P),(2,'PG',OC),None,(4,'GND',PI),(10,'PGND',PI)],17.78,'NeoParts:TI_RNM0015A','2-16 V buck-boost, RNM-15','https://www.ti.com/lit/ds/symlink/tps63070.pdf'),
 symbol('SK6812MINI-E','D',[(4,'DIN',I),None,(1,'VDD',PI)],[(2,'DOUT',O),None,(3,'GND',PI)],12.7,'NeoParts:SK6812MINI-E_reverse','RGB LED, reverse mount, shines through the board','https://cdn-shop.adafruit.com/product-files/4960/4960_SK6812MINI-E_REV02_EN.pdf'),
 symbol('Keystone_1078','BT',[(1,'A-',P),None,(3,'B+',P)],[(2,'A+',P),None,(4,'B-',P)],15.24,'NeoParts:Keystone_1078','2x AAA polarized holder, SMT','https://www.keyelco.com'),
 symbol('SPH8878LR5H-1','MK',[(5,'VDD',P),None,(2,'GND',P),(3,'GND',P),(4,'GND',P)],[(1,'OUT+',P),None,(6,'OUT-',P)],15.24,'NeoParts:Knowles_SPH8878LR5H','Analog bottom-port MEMS microphone','https://cdn.sparkfun.com/assets/0/5/8/b/1/SPH8878LR5H-1_Lovato_DS.pdf'),
 symbol('EC11_SW','ENC',[('A','A',P),('C','C',P),('B','B',P)],[('S1','S1',P),('S2','S2',P),('MP','MP',P)],12.7,'Rotary_Encoder:RotaryEncoder_Alps_EC11E-Switch_Vertical_H20mm','Rotary encoder with push switch'),
 symbol('Slide_Pot','RV',[(3,'3',P),(1,'1',P)],[(2,'W',P),('MP','MP',P)],10.16,'Potentiometer_THT:Potentiometer_Bourns_PTA3043_Single_Slide','Slide potentiometer 30 mm'),
]
open(OUT+'NeoParts.kicad_sym','w').write(dump([S('kicad_symbol_lib'),[S('version'),S('20220914')],[S('generator'),S('kicad_symbol_editor')]]+SY)+'\n')
# ---- 足形
def pad(n,t,s,x,y,w,h,layers,drill=None,extra=None,rr=None):
    a=[S('pad'),str(n),S(t),S(s),[S('at'),x,y],[S('size'),w,h]]
    if drill: a.append([S('drill'),drill])
    a.append([S('layers')]+layers)
    if rr: a.append([S('roundrect_rratio'),rr])
    return a+(extra or [])+[[S('tstamp'),S(U())]]
SM=['F.Cu','F.Paste','F.Mask']; TH=['*.Cu','*.Mask']
def smd(n,x,y,w,h,rr=.15): return pad(n,'smd','roundrect',x,y,w,h,SM,rr=rr)
def npth(x,y,d): return pad('','np_thru_hole','circle',x,y,d,d,TH,drill=d)
def line(x1,y1,x2,y2,ly,w=.12): return [S('fp_line'),[S('start'),x1,y1],[S('end'),x2,y2],[S('stroke'),[S('width'),w],[S('type'),S('solid')]],[S('layer'),ly],[S('tstamp'),S(U())]]
def arc(cx,cy,r,a0,ly,w=.05):
    q=lambda a:(cx+r*math.cos(math.radians(a)),cy+r*math.sin(math.radians(a)))
    return [S('fp_arc'),[S('start'),*q(a0)],[S('mid'),*q(a0+45)],[S('end'),*q(a0+90)],[S('stroke'),[S('width'),w],[S('type'),S('solid')]],[S('layer'),ly],[S('tstamp'),S(U())]]
def circ(x,y,r,ly,w=.12): return [S('fp_circle'),[S('center'),x,y],[S('end'),x+r,y],[S('stroke'),[S('width'),w],[S('type'),S('solid')]],[S('fill'),S('none')],[S('layer'),ly],[S('tstamp'),S(U())]]
def rect(x0,y0,x1,y1,ly,w=.12): return [line(x0,y0,x1,y0,ly,w),line(x1,y0,x1,y1,ly,w),line(x1,y1,x0,y1,ly,w),line(x0,y1,x0,y0,ly,w)]
def txt(k,v,x,y,ly,sz=1,hide=False): return [S('fp_text'),S(k),v,[S('at'),x,y],[S('layer'),ly]]+([S('hide')] if hide else [])+[[S('effects'),[S('font'),[S('size'),sz,sz],[S('thickness'),sz*.15]]],[S('tstamp'),S(U())]]
def foot(name,attr,desc,items,ry=-4,vy=4):
    m=[S('footprint'),name,[S('version'),S('20221018')],[S('generator'),S('pcbnew')],[S('layer'),'F.Cu'],[S('descr'),desc]]
    if attr: m.append([S('attr')]+[S(a) for a in attr.split()])
    open(OUT+f'NeoParts.pretty/{name}.kicad_mod','w').write(dump(m+[txt('reference','REF**',0,ry,'F.SilkS'),txt('value',name,0,vy,'F.Fab')]+items)+'\n')
# Keystone 1078（カタログ M70.1 26 ページ、DWG 2）：L 61.5 / W 22.2 / B 54.4 / F 10.9 / G 4.6、固定穴 2.0。上の段は左が -、下の段は左が +
Lx=61.5/2; pw=4.9; px=Lx+.3-pw/2; F2=10.9/2; it=[smd(1,-px,-F2,pw,6,.05),smd(2,px,-F2,pw,6,.05),smd(3,-px,F2,pw,6,.05),smd(4,px,F2,pw,6,.05),npth(-49.1/2,-F2-4.6,2.0)]
it+=rect(-27.2,-11.1,27.2,11.1,'F.Fab',.1)+rect(-31.5,-11.15,31.5,11.15,'F.CrtYd',.05)+[line(-27.2,-11.25,27.2,-11.25,'F.SilkS'),line(-27.2,11.25,27.2,11.25,'F.SilkS')]
for sx,yy in((-1,-F2),(1,F2)): it.append(line(sx*24-1.2,yy,sx*24+1.2,yy,'F.SilkS',.25))
for sx,yy in((1,-F2),(-1,F2)): it+=[line(sx*24-1.2,yy,sx*24+1.2,yy,'F.SilkS',.25),line(sx*24,yy-1.2,sx*24,yy+1.2,'F.SilkS',.25)]
foot('Keystone_1078','smd','Keystone 1078, 2x AAA polarized coil-spring holder, SMT. Catalog M70.1 p.26 DWG 2',it,-12.4,12.4)
# TI RNM0015A の推奨ランド（SLVSC58B の 40 ページ）
it=[smd(i+1,-1.15,-.75+.5*i,.6,.25) for i in range(4)]+[smd(5,-.725,1.4,.25,.6),smd(6,-.225,1.4,.25,.6),smd(15,-.725,-1.4,.25,.6),smd(14,-.225,-1.4,.25,.6)]
it+=[smd(7,.275,1.4,.25,.6),smd(8,.775,1.4,.25,.6),pad(7,'smd','rect',.525,1.225,.75,.25,SM),smd(13,.275,-1.4,.25,.6),smd(12,.775,-1.4,.25,.6),pad(13,'smd','rect',.525,-1.225,.75,.25,SM)]
it+=[smd(9,.775,.5,1.35,.25),smd(10,.6,0,1.7,.25),smd(11,.775,-.5,1.35,.25)]+rect(-1.25,-1.5,1.25,1.5,'F.Fab',.1)+rect(-1.7,-1.95,1.7,1.95,'F.CrtYd',.05)+[circ(-1.75,-1.2,.1,'F.SilkS',.2)]
foot('TI_RNM0015A','smd','TI RNM0015A VQFN-HR 15 pin 2.5x3.0 mm, land pattern example from TPS63070 datasheet',it,-2.9,2.9)
# Knowles SPH8878LR5H-1 の推奨ランド（6 ページ）。原点は音の穴
it=[smd(1,-.8175,-2.054,.685,.482),smd(2,-.8175,-1.2515,.685,.523),smd(5,.8175,-2.054,.685,.482),smd(4,.8175,-1.2515,.685,.523),pad(6,'smd','circle',0,-1.663,.4,.4,SM)]
it+=[pad(3,'smd','custom',.6625,0,.3,.3,SM,extra=[[S('options'),[S('clearance'),S('outline')],[S('anchor'),S('circle')]],[S('primitives'),[S('gr_circle'),[S('center'),-.6625,0],[S('end'),0,0],[S('width'),.3],[S('fill'),S('none')]]]]),npth(0,0,.6)]
it+=rect(-1.325,-2.46,1.325,1.04,'F.Fab',.1)+rect(-1.6,-2.75,1.6,1.3,'F.CrtYd',.05)+[circ(-1.6,-2.4,.1,'F.SilkS',.2)]
foot('Knowles_SPH8878LR5H','smd','Knowles SPH8878LR5H-1 3.5x2.65 mm bottom port microphone, land pattern from datasheet p.6',it,-3.6,2.2)
# Kailh Choc V1（PG1350 図面の P.C.B Layout）
it=[npth(0,0,3.4),npth(-5.5,0,1.9),npth(5.5,0,1.9),pad(1,'thru_hole','circle',0,-5.9,2.2,2.2,TH,drill=1.2),pad(2,'thru_hole','circle',5,-3.8,2.2,2.2,TH,drill=1.2)]+rect(-7.5,-7.5,7.5,7.5,'F.Fab',.1)+rect(-7.75,-7.75,7.75,7.75,'F.CrtYd',.05)
foot('Kailh_Choc_V1','through_hole','Kailh Choc V1 PG1350 key switch, PCB layout from maker drawing CPG135001D01-12',it,-8.6,8.6)
# SK6812MINI-E：基板の裏に付けて、穴から表を照らす。足形は「付ける面」から見た向き（1 番は右上）
it=[smd(1,2.82,-.75,1.4,.82),smd(2,2.82,.75,1.4,.82),smd(3,-2.82,.75,1.4,.82),smd(4,-2.82,-.75,1.4,.82)]
hx,hy,r=1.8,1.6,.4
it+=[line(-hx+r,-hy,hx-r,-hy,'Edge.Cuts',.05),line(hx,-hy+r,hx,hy-r,'Edge.Cuts',.05),line(hx-r,hy,-hx+r,hy,'Edge.Cuts',.05),line(-hx,hy-r,-hx,-hy+r,'Edge.Cuts',.05),arc(hx-r,-hy+r,r,-90,'Edge.Cuts'),arc(hx-r,hy-r,r,0,'Edge.Cuts'),arc(-hx+r,hy-r,r,90,'Edge.Cuts'),arc(-hx+r,-hy+r,r,180,'Edge.Cuts')]
it+=rect(-1.6,-1.4,1.6,1.4,'F.Fab',.1)+rect(-3.75,-1.9,3.75,1.9,'F.CrtYd',.05)+[line(-3.7,1.35,-3.7,1.75,'F.SilkS'),line(-3.7,1.75,-2.6,1.75,'F.SilkS')]
foot('SK6812MINI-E_reverse','smd','SK6812MINI-E mounted from the back, light goes through a 3.6x3.2 mm cutout',it,-2.8,2.8)
# Omron B3FS-4055P（B3FS-4 資料の PCB Pad 例：12 / 16.6 / 2.6 / 7.4）。上の 2 つ、下の 2 つがそれぞれつながっている
it=[smd(2,-7.15,-2.5,2.3,2.4,.05),smd(2,7.15,-2.5,2.3,2.4,.05),smd(1,-7.15,2.5,2.3,2.4,.05),smd(1,7.15,2.5,2.3,2.4,.05)]+rect(-6,-6,6,6,'F.Fab',.1)+rect(-8.55,-6.25,8.55,6.25,'F.CrtYd',.05)
foot('Omron_B3FS-4055P','smd','Omron B3FS-4055P 12x12x7.3 mm tactile switch, pads from datasheet',it,-7.1,7.1)
foot('Speaker_28mm_outline','board_only exclude_from_pos_files','28 mm speaker, glued, no pads',[circ(0,0,14,'F.SilkS'),circ(0,0,14.2,'F.CrtYd',.05),circ(0,0,14,'F.Fab',.1)],0,2)
print(sorted(os.listdir(OUT+'NeoParts.pretty')))
# ESP32-S3-WROOM-1：標準の足形は、アンテナのまわり 48x21 mm を使用禁止にしている。この機械は無線を使わないので、アンテナの下だけに縮める
s=open('/usr/share/kicad/footprints/RF_Module.pretty/ESP32-S3-WROOM-1.kicad_mod').read()
import re
n0=s.count('(xy -24 -6.75)'); assert n0==1
s=s.replace('(xy -24 -6.75)','(xy -9 -6.75)').replace('(xy 24 -6.75)','(xy 6.5 -6.75)').replace('(xy 24 -27.75)','(xy 6.5 -12.75)').replace('(xy -24 -27.75)','(xy -9 -12.75)')
w=parse(s)[0]; w=[e for e in w if not(isinstance(e,list) and e and e[0]=='fp_line' and find1(e,'layer')[1]=='F.CrtYd')]+rect(-9.75,-13.1,9.75,13.45,'F.CrtYd',.05); s=dump(w)+'\n'
s=s.replace('(footprint "ESP32-S3-WROOM-1"','(footprint "ESP32-S3-WROOM-1_no_radio"',1)
open(OUT+'NeoParts.pretty/ESP32-S3-WROOM-1_no_radio.kicad_mod','w').write(s)
