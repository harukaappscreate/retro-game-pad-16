import math, random, cairocffi as cairo
import place as Q
from place import *
S=14; M=56; GOLD=(.72,.53,.2)
def run(side,out,engr='icon.npz'):
    W,H=int(BW*S+2*M),int(BH*S+2*M); im=cairo.ImageSurface(cairo.FORMAT_ARGB32,W,H); c=cairo.Context(im)
    c.set_source_rgb(.41,.46,.49); c.paint(); c.translate(M,M); c.scale(S,S)
    if side=='B': c.translate(BW,0); c.scale(-1,1)
    def rr(x,y,w,h,r): c.new_sub_path(); c.arc(x+w-r,y+r,r,-math.pi/2,0); c.arc(x+w-r,y+h-r,r,0,math.pi/2); c.arc(x+r,y+h-r,r,math.pi/2,math.pi); c.arc(x+r,y+r,r,math.pi,1.5*math.pi); c.close_path()
    def box(b,col,r=.15,edge=None):
        rr(b[0],b[1],b[2]-b[0],b[3]-b[1],min(r,(b[2]-b[0])/2,(b[3]-b[1])/2)); c.set_source_rgb(*col); c.fill_preserve() if edge else c.fill()
        if edge: c.set_line_width(.08); c.set_source_rgb(*edge); c.stroke()
    def cir(x,y,r,col): c.arc(x,y,r,0,7); c.set_source_rgb(*col); c.fill()
    def text(x,y,s,h,col=(.2,.19,.17),bold=True,al='c',rot=0):
        c.save(); c.translate(x,y); 
        if side=='B': c.scale(-1,1)
        if rot: c.rotate(rot)
        c.select_font_face('Noto Sans CJK JP' if any(ord(k)>127 for k in s) else 'DejaVu Sans Condensed',cairo.FONT_SLANT_NORMAL,cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL); c.set_font_size(h); e=c.text_extents(s)
        c.move_to(-e[2]/2-e[0] if al=='c' else 0,h*.36); c.set_source_rgb(*col); c.show_text(s); c.restore()
    c.save(); c.translate(.5,1.2); rr(0,0,BW,BH,5); c.set_source_rgba(0,0,0,.25); c.fill(); c.restore()
    rr(0,0,BW,BH,5); c.set_source_rgb(.925,.915,.88); c.fill()
    # 反対の面の足と穴
    for p in PARTS:
        if p['side']==side: continue
        for q in p['g']['pads']:
            if q['t']=='smd' or not q['d']: continue
            if q['t']=='np_thru_hole': 
                cir(q['x'],q['y'],q['d'][0]/2,(.16,.16,.17)); 
                if q['d'][0]>3: cir(q['x'],q['y'],1.0,(.27,.27,.29))
            else:
                w,h=q['w'],q['h']; rr(q['x']-w/2,q['y']-h/2,w,h,min(w,h)/2*.98); c.set_source_rgb(*GOLD); c.fill(); cir(q['x'],q['y'],min(w,h)/2*.72,(.74,.75,.77)); cir(q['x']+.12,q['y']-.15,min(w,h)/2*.28,(.93,.94,.95))
    rnd=random.Random(3)
    if side=='B':
        import numpy as np
        m=np.load(engr)['a'].astype('uint8'); n=m.shape[0]; a=np.zeros((n,n,4),'uint8'); g=(int(.2*255),int(.47*255),int(.66*255)); 
        for k in range(3): a[...,k]=g[k]*m
        a[...,3]=255*m; a=np.ascontiguousarray(a); ic=cairo.ImageSurface.create_for_data(memoryview(a).cast('B'),cairo.FORMAT_ARGB32,n,n,n*4)
        d=54.4; c.save(); c.translate(ICON[0],ICON[1]); c.scale(-d/n,d/n); c.set_source_surface(ic,-n/2,-n/2); c.paint(); c.restore()
    K=(.13,.135,.15)
    for p in PARTS:
        if p['side']!=side: continue
        g=p['g']; f=g['fab']; k=p['kind']; cx,cy=(f[0]+f[2])/2,(f[1]+f[3])/2; w,h=f[2]-f[0],f[3]-f[1]
        if k not in('BT','HOLE'):
            for q in g['pads']:
                if q['t']=='np_thru_hole': continue
                r=min(q['w'],q['h'])/2 if q['s'] in('circle','oval') else .08
                box((q['x']-q['w']/2,q['y']-q['h']/2,q['x']+q['w']/2,q['y']+q['h']/2),(.74,.75,.76) if q['t']=='smd' else GOLD,r)
        if k in('R','FB','F'):
            box(f,(.8,.81,.82),.05); v=w>h; i=.22 if k!='F' else .5
            box((f[0]+i,f[1],f[2]-i,f[3]) if v else (f[0],f[1]+i,f[2],f[3]-i),K if k!='F' else (.16,.42,.3),.04)
        elif k in('C','CB','D') and p['fp'].startswith('Cap'):
            box(f,(.8,.81,.82),.05); v=w>h; i=.25 if k=='C' else .5
            box((f[0]+i,f[1],f[2]-i,f[3]) if v else (f[0],f[1]+i,f[2],f[3]-i),(.72,.6,.43),.04)
        elif k=='L': box(f,(.36,.37,.39),.5,(.2,.2,.21)); cir(cx,cy,1.3,(.45,.46,.48))
        elif k in('IC','Q','D'):
            box(f,K,.1); cir(f[2]-.45 if side=='B' else f[0]+.45,f[1]+.45,.17,(.45,.46,.48))
            if k=='IC' and w>4: text(cx,cy,p['value'].replace('TLV320',''),.95,(.75,.76,.77),False)
        elif k=='LED': box((cx-1.7,cy-1.5,cx+1.7,cy+1.5),(.2,.2,.2),.1); box((cx-1.6,cy-1.4,cx+1.6,cy+1.4),(.93,.93,.9),.2); box((cx-1,cy-.9,cx+1,cy+.9),(.96,.93,.72),.3)
        elif k=='S3':
            box(f,(.1,.12,.13),.2); box((f[0]+.8,f[1]+6.6,f[2]-.8,f[3]-.8),(.77,.79,.81),.3,(.55,.57,.6)); text(cx,cy+2,'ESP32-S3',1.9,(.25,.26,.28)); text(cx,cy+4.6,'WROOM-1 N16R8',1.1,(.35,.36,.38))
            c.set_line_width(.5); c.set_source_rgb(*GOLD); y=f[1]+1; c.move_to(f[0]+1.4,y+3.8)
            for i in range(6): c.line_to(f[0]+1.4+i*2.8,y+(0 if i%2 else 3.4)); c.line_to(f[0]+1.4+min(i+.5,5.4)*2.8,y+(0 if i%2 else 3.4))
            c.stroke()
        elif k=='BT':
            box(f,K,.6)
            for q in g['pads']:
                if q['n'] and q['t']=='smd': box((q['x']-q['w']/2,q['y']-q['h']/2,q['x']+q['w']/2,q['y']+q['h']/2),(.74,.75,.76),.1); box((min(q['x'],cx+(28.5 if q['x']>cx else -28.5))-1.9 if q['x']<cx else q['x']-2,q['y']-2.6,q['x']+1.9,q['y']+2.6),GOLD,.2)
            for r in(0,1):
                y=[v for v in g['pads'] if v['n']==('2' if r==0 else '3')][0]['y']; x0,x1=cx-22.4,cx+22.4; box((x0-2.6,y-5.35,x1+2.6,y+5.35),(.2,.205,.22),.3)
                box((x0,y-5.1,x1,y+5.1),(.83,.84,.86),.7); box((x0,y-5.1,x1,y-3.4),(.92,.93,.94),.6); box((x0,y+3.6,x1,y+5.1),(.68,.7,.72),.6)
                q=[v for v in g['pads'] if v['n']==('2' if r==0 else '3')][0]; left=q['x']<cx   # + の側
                pos,sx=(x0,1) if left else (x1,-1); u,v=sorted((pos,pos+sx*11)); box((u,y-5.1,v,y+5.1),(.11,.54,.5),.7); box((u,y-5.1,v,y-3.4),(.17,.64,.6),.6)
                nub=pos-sx*.9; box((min(nub,pos),y-1.9,max(nub,pos),y+1.9),(.75,.76,.78),.1)
                text((u+v)/2,y,'+',4,(1,1,1)); text((x1 if left else x0)+(-3 if left else 3),y,'−',4); text(cx,y,'AAA',2.6,(.3,.32,.34))
                c.set_line_width(.35); c.set_source_rgb(.78,.62,.25); w0=(x1+.2) if left else (x0-.2)
                for t in range(4): c.move_to(w0+(.55*t if left else -.55*t),y-2.6); c.line_to(w0+(.55*t+.3 if left else -.55*t-.3),y+2.6)
                c.stroke()
        elif k=='TP': cir(cx,cy,.75,(.74,.75,.77)); 
        elif k=='SPK': cir(cx,cy,14,(.16,.165,.18)); cir(cx,cy,12,(.23,.24,.25)); cir(cx,cy,5,(.34,.35,.37))
        elif k in('USB','SD'): 
            b=(f[0],f[1],f[2],f[3]) if k=='USB' else (f[0],1,f[2],f[3]); box(b,(.76,.78,.8),.5,(.55,.57,.6)); 
            if k=='SD': box((cx-5.5,-2.2,cx+5.5,1),(.13,.13,.14),.4); text(cx,cy+3,'microSD',1.7,(.25,.26,.28))
        elif k=='JACK': box(f,(.14,.145,.16),.3); 
        elif k=='JST': box(f,(.93,.92,.88),.2,(.7,.69,.65))
        elif k=='FPC': box(f,(.16,.165,.18),.3); box((f[0] if abs(f[0]-59)<abs(f[2]-59) else f[2]-1.6,f[1]+1.5,f[0]+1.6 if abs(f[0]-59)<abs(f[2]-59) else f[2],f[3]-1.5),(.3,.31,.33),.1); box((58.2,24.2,f[0]+.6,45.8),(.79,.55,.18),.2)
        elif k=='SLIDE': box(f,(.76,.78,.8),.2,(.55,.57,.6)); box((cx-1.6,-1.6,cx,.4),(.91,.27,.37),.2)
        elif k=='MIC': box(f,(.78,.64,.37),.2,(.55,.43,.2))
        elif k=='TACT': box(f,(.78,.79,.8),.3,(.55,.57,.6)); cir(cx,cy,1.4,(.2,.2,.21))
        if k not in('BT','SPK','S3','SD','LED','HOLE','TP','JACK','USB','SLIDE','MIC'):
            y=f[1]-.62 if k in('IC','L','Q','F','CB','JST') else None
            if y and y>.6: text(cx,y,p['ref'],.8,(.25,.24,.22),False)
    if side=='B':
        for x,y in legs: cir(x,y,4.4,(.17,.17,.18)); cir(x,y,3.2,(.23,.235,.25))
        for n in SWX: text(SWX[n],SWY-4,n,1.45)
        for p in PARTS:
            if p['kind']=='TP': text(p['pos'][0],p['pos'][1]+1.7,p['value'].replace('UART_',''),.8,(.25,.24,.22),False)
        for n,x,y in(('USB-C',22.4,3),('AUDIO IN',141,2),('PHONES',152,2),('POWER',174,7.6),('MIC',100.8,2.2)): text(x,y,n,1.45)
        text(95,122.4,'Unofficial device for Pyxel. Not affiliated with Pyxel or its author.  MIT License (c) 2026 haruka_apps',1.7)
    im.write_to_png(out)
if __name__=='__main__': run('B','./back2.png')
