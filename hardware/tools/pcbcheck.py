# できた基板を design.py と突き合わせる＋電源の線の太さを見る
import pcbnew,math,collections,design as d
b=pcbnew.LoadBoard('../retro-game-pad-16.kicad_pcb'); T=pcbnew.ToMM
want={(p['ref'],k):n for p in d.PARTS for k,n in p['pins'].items()}; bad=0; cnt=0
fps={f.GetReference():f for f in b.GetFootprints()}
for p in d.PARTS:
    for a in fps[p['ref']].Pads():
        if a.GetNumber()=='' : continue
        cnt+=1; n=a.GetNetname(); 
        if (want.get((p['ref'],a.GetNumber())) or '')!=n: bad+=1; print('違い',p['ref'],a.GetNumber(),n)
print('基板のパッド',cnt,'設計との違い',bad,'部品',len(fps))
s2,s3=fps['SW2'].GetPosition(),fps['SW3'].GetPosition(); print('BOOT (%.2f, %.2f)  RESET (%.2f, %.2f) 向き %g %g'%(T(s2.x)-50,T(s2.y)-40,T(s3.x)-50,T(s3.y)-40,fps['SW2'].GetOrientationDegrees(),fps['SW3'].GetOrientationDegrees()))
L=collections.defaultdict(lambda:collections.Counter()); v=collections.Counter(); vn=collections.Counter()
for t in b.GetTracks():
    if t.Type()==pcbnew.PCB_VIA_T: v['via']+=1; vn[t.GetNetname()]+=1
    else: L[t.GetNetname()][round(T(t.GetWidth()),2)]+=T(t.GetLength())
for n in('BAT_RAW','BAT_F','BAT_M','BAT_SW','VBUS_USB','VBUS','VSYS','LX1','LX2','5V0','SW33','5V_LED','CELL1','CELL2','CELL3','LCD_A','LCD_K','SPK_P','SPK_N','3V3','USB_DP','USB_DM'): print(n,{k:round(x,1) for k,x in sorted(L[n].items())},'via',vn[n])
print('ビア',v['via'],'線の合計 %.0f mm'%sum(sum(c.values()) for c in L.values()))
