# 印刷（黒）。表は見た目の案 A-2 と同じ場所。キートップは無地なので、文字は全部基板に入れる
FXY={'USB-C':(30,2.4),'microSD':(64,2.4),'MIC':(91.6,2.6),'AUDIO IN':(134.9,1.75),'PHONES':(158.75,1.75),'POWER':(173.8,5.3),'VOLUME':(30.6,10.7),'FX 1':(147,8.4),'FX 2':(171,8.4)}
for s,(x,y) in FXY.items(): text(s,x,y,1.3,FS,True)
circ(96.3,4.4,.95,FS,.2)
# 部品を載せると隠れる場所（B ボタンの下、パッドの下）には置かない。BANK は左のすき間に縦書き
for n,x in zip(['PLAY / START','REC','ONE SHOT','LOOP','EDIT / SELECT','DEL'],place.FX): text(n,x,63.9,1.25,FS,True)
for n,x in zip(['BANK A','BANK B','BANK C','BANK D'],place.FX[6:]): text(n,x-7.4,73.2,1.25,FS,True,0,90)
for s,x,y in(('X',168.6,28.6),('Y',138.7,39.9),('A',179.3,39.9),('B',169.6,54.4)): text(s,x,y,2.0,FS,True)
for i in range(16): text(str(i+1),place.PX[i%8],100.8 if i<8 else 120.6,1.3,FS,True)
for i in range(11): x=15.6+3*i; line(x,25.0,x,26.6 if i%5==0 else 25.8,FS,.2)
for cx in(147,171):
    for a in range(-135,136,30):
        if abs(a)<20: continue
        t=math.radians(a-90); u=9.6; line(cx+u*math.cos(t),18.8+u*math.sin(t),cx+(u+.9)*math.cos(t),18.8+(u+.9)*math.sin(t),FS,.2)
# 画面のふち（黒い枠）。まん中は液晶でかくれるので塗らない
o=(57,6,133,62.6); i_=(61.2,9.3,128.8,57.7)
poly([(o[0],o[1]),(o[2],o[1]),(o[2],i_[1]),(o[0],i_[1])],FS); poly([(o[0],i_[3]),(o[2],i_[3]),(o[2],o[3]),(o[0],o[3])],FS); poly([(o[0],i_[1]),(i_[0],i_[1]),(i_[0],i_[3]),(o[0],i_[3])],FS); poly([(i_[2],i_[1]),(o[2],i_[1]),(o[2],i_[3]),(i_[2],i_[3])],FS)
text('RETRO GAME PAD 16',95,123.4,1.7,FS,True); text('Unofficial device for Pyxel',176,123.6,1.0,FS,False,1); text('haruka_apps',14,123.6,1.2,FS,True,-1)
# 裏
for s,x,y in(('USB-C',21.6,3),('AUDIO IN',145.4,2.2),('PHONES',149.6,4.6),('POWER',174,8.4),('MIC',101,1.7)): text(s,x,y,1.2,BS,True)
for n in place.SWX: text(n,place.SWX[n],place.SWY-4.1,1.2,BS,True)
for p in place.PARTS:
    if p['kind']=='TP': text(p['value'].replace('UART_',''),p['pos'][0],p['pos'][1]+1.7,.8,BS)
text('4 x AAA (alkaline or NiMH). No 3.7 V cells.',92.5,64.4,1.2,BS,True)
text('RETRO GAME PAD 16',95,119.3,2.4,BS,True)
text('Unofficial device for Pyxel. Not affiliated with Pyxel or its author.  MIT License (c) 2026 haruka_apps',95,122.4,1.1,BS)
text('github.com/harukaappscreate/retro-game-pad-16    rev 0.1',95,124.4,1.0,BS)
