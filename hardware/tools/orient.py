# 向きを間違えると動かない部品を、できあがった基板のファイルから確かめる（座標は表から見た mm）
import pcbnew; b=pcbnew.LoadBoard('../retro-game-pad-16.kicad_pcb'); T=pcbnew.ToMM; F={f.GetReference():f for f in b.GetFootprints()}
def P(r,n): return [(round(T(a.GetPosition().x)-50,2),round(T(a.GetPosition().y)-40,2),a.GetNetname()) for a in F[r].Pads() if a.GetNumber()==str(n)]
ok=lambda s,c:print('OK ' if c else 'NG ',s)
a,z,m=P('J2',1)[0],P('J2',40)[0],P('J2','MP')[0]; ok('液晶：1 番が上、差し込み口が左 %s %s'%(a,z),a[1]<z[1] and m[0]<a[0]); ok('液晶：7・8 番が 3.3 V、9 が MOSI、11 が SCK、12 が DC、30 が RST',[P('J2',k)[0][2] for k in(7,8,9,10,11,12,30,31,32,33,38)]==['3V3','3V3','LCD_MOSI','LCD_CS','LCD_SCK','LCD_DC','LCD_RST','GND','3V3','3V3','LCD_A'])
bad=0
for r,f in F.items():
    if f.GetValue()=='SK6812MINI-E':
        p={k:P(r,k)[0] for k in(1,2,3,4)}; cx=sum(q[0] for q in p.values())/4; cy=sum(q[1] for q in p.values())/4
        bad+=not(p[1][0]<cx and p[1][1]<cy and p[1][2]=='5V_LED' and p[2][0]<cx and p[2][1]>cy and p[3][0]>cx and p[3][1]>cy and p[3][2]=='GND' and p[4][0]>cx and p[4][1]<cy)
ok('LED 16 個：表から見て 1 VDD 左上・2 DOUT 左下・3 GND 右下・4 DIN 右上（資料の図と同じ）',bad==0)
for r in('BT1','BT2'):
    p={k:P(r,k)[0] for k in(1,2,3,4)}; h=[(T(a.GetPosition().x)-50,T(a.GetPosition().y)-40) for a in F[r].Pads() if not a.GetNumber()][0]
    # 裏から見る（x を反転）。カタログの図：固定穴の側の列は「穴の側の端が -」、もう一方の列は「穴の側の端が +」
    near=[k for k in p if abs(p[k][0]-h[0])<15]; row=sorted(near,key=lambda k:abs(p[k][1]-h[1])); ok(f'{r}：固定穴の側の端で、穴に近い列が 1(-)、遠い列が 3(+)  '+str(p),row==[1,3])
ok('電池は直列 GND→CELL1→CELL2→CELL3→BAT_RAW',[P('BT1',1)[0][2],P('BT1',2)[0][2],P('BT1',4)[0][2],P('BT1',3)[0][2],P('BT2',1)[0][2],P('BT2',2)[0][2],P('BT2',4)[0][2],P('BT2',3)[0][2]]==['GND','CELL1','CELL1','CELL2','CELL2','CELL3','CELL3','BAT_RAW'])
for r in('Q1','Q2'): print('  ',r,{n:P(r,k)[0][2] for k,n in((1,'G'),(2,'S'),(3,'D'))})
