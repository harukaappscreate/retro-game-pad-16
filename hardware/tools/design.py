# RETRO GAME PAD 16：部品とつながりの「正」。回路図・配置・点検はすべてここから作る。
# 端子番号は各社の資料の図面と KiCad 標準の記号から。確認の記録は research1.md
R3='Resistor_SMD:R_0603_1608Metric'; R8='Resistor_SMD:R_0805_2012Metric'
C3='Capacitor_SMD:C_0603_1608Metric'; C8='Capacitor_SMD:C_0805_2012Metric'; C12='Capacitor_SMD:C_1210_3225Metric'
S23='Package_TO_SOT_SMD:SOT-23'; S5='Package_TO_SOT_SMD:SOT-23-5'; S6='Package_TO_SOT_SMD:SOT-23-6'; T6='Package_TO_SOT_SMD:TSOT-23-6'
SOD='Diode_SMD:D_SOD-323'; IND='Inductor_SMD:L_Coilcraft_XxL4020'; L='NeoParts'
PARTS=[]; _n={}; _g=['']
def G(t): _g[0]=t
def add(pre,lib,sym,val,fp,pins,block,pos=None,rot=0,near=None,side='B',kind=None,mpn='',ref=None,note='',nobom=False):
    if not ref: _n[pre]=_n.get(pre,0)+1; ref=f'{pre}{_n[pre]}'
    PARTS.append(dict(ref=ref,lib=lib,sym=sym,value=val,fp=fp,pins={str(k):v for k,v in pins.items()},block=block,pos=pos,rot=rot,near=near,side=side,kind=kind or pre,mpn=mpn,note=note,nobom=nobom,grp=_g[0])); return ref
def R(v,a,b,bl,near,fp=R3,note=''): return add('R','Device','R',v,fp,{1:a,2:b},bl,near=near,note=note)
def C(v,a,bl,near,b='GND',fp=None,note=''):
    if not fp: fp=C3 if v.split()[0] in('100n','10n','1n','1u','100p') else C8
    return add('C','Device','C',v,fp,{1:a,2:b},bl,near=near,kind='CB' if fp==C12 else 'C',note=note)
def Q(sym,g,s,d,bl,near,note=''): return add('Q','Transistor_FET',sym,sym,S23,{1:g,2:s,3:d},bl,near=near,mpn=sym,note=note)

# ---- 位置の基準（表から見た mm、左上が 0,0）
BW,BH=190.0,126.0
PX=[21.4+i*21.03 for i in range(8)]; PY=[90.9,110.7]
FX=[19.9,36.5,56.9,73.5,90.1,106.7,126.2,141,155.8,170.6]
ICON=(152.0,53.4,27.6)
LCDC=(95.0,33.5)                       # 液晶の中心（69.2 x 50.0 mm、横向き、帯は左から裏へ折り込む）
SWY=12.0; SWX={'BOOT':80.0,'RESET':90.0} # 裏のスイッチ 2 つ：高さをそろえて固定（ずらさない）

# ==== 電池 ====
K='BAT'
BATX=92.5
# Keystone 1078（2 本用、表面実装）。1=A- 2=A+ 3=B+ 4=B-。極性は溝とばねで決まり、逆には接触しない
G('Cells: 4 x AAA in series, polarized holders')
add('BT',L,'Keystone_1078','2x AAA (cell 1, 2)','NeoParts:Keystone_1078',{1:'GND',2:'CELL1',3:'CELL2',4:'CELL1'},K,pos=(BATX,51.45),rot=180,kind='BT',mpn='1078')
add('BT',L,'Keystone_1078','2x AAA (cell 3, 4)','NeoParts:Keystone_1078',{1:'CELL2',2:'CELL3',3:'BAT_RAW',4:'CELL3'},K,pos=(BATX,28.65),rot=180,kind='BT',mpn='1078')
bat=(49,29); mux=(38,37)
G('Short circuit (PTC), reversed battery (Q1), power switch (Q2). The FETs are back to back, so USB can never charge the dry cells')
add('F','Device','Polyfuse','PTC 1.1A 16V','Fuse:Fuse_1812_4532Metric',{1:'BAT_RAW',2:'BAT_F'},K,near=(56,56),kind='F',mpn='MF-MSMF110/16-2')
Q('AO3401A','PWR_G','BAT_M','BAT_F',K,bat,'reverse battery')
Q('AO3401A','PWR_G','BAT_M','BAT_SW',K,bat,'on/off, no charging into dry cells')
R('100k','PWR_G','BAT_M',K,bat); C('100n 25V','BAT_M',K,bat,b='PWR_G')
add('D','Device','D_Zener','10V 200mW',SOD,{1:'BAT_M',2:'PWR_G'},K,near=bat,kind='D',mpn='BZT52C10S-7-F')
R('10k','PWR_G','SW_N',K,bat)
add('SW','Switch','SW_SPDT','POWER','Button_Switch_SMD:SW_SPDT_PCM12',{1:'GND',2:'SW_N',3:None},K,pos=(174,2.7),rot=180,kind='SLIDE',mpn='PCM12SMTR')
add('D','Diode','1N4148WS','1N4148WS',SOD,{2:'VSYS',1:'SW_PU'},K,near=mux,kind='D',mpn='1N4148WS')
R('100k','SW_PU','SW_N',K,mux)
G('USB / battery switchover: USB first. Battery is cut above 7.6 V (for example 3.7 V Li-ion cells of the same size)')
C('10u 25V','BAT_SW',K,mux)
add('U',L,'TPS2121','TPS2121RUXR','Package_DFN_QFN:Texas_VQFN-HR-12_2x2.5mm_P0.5mm',{1:'VSYS',2:'BAT_SW',3:'GND',4:'OV2',5:'OV1',6:'PR1',7:'VBUS',8:'VSYS',9:'MUX_ST',10:'ILIM',11:'SS',12:'GND'},K,near=mux,kind='IC',mpn='TPS2121RUXR')
R('27k','VBUS','PR1',K,mux); R('10k','PR1','GND',K,mux)
R('47k','VBUS','OV1',K,mux); R('10k','OV1','GND',K,mux)
R('62k','BAT_SW','OV2',K,mux); R('10k','OV2','GND',K,mux)
R('82k','ILIM','GND',K,mux); C('100n 25V','SS',K,mux); R('100k','3V3','MUX_ST',K,mux)
C('22u 25V','VSYS',K,mux); C('100n 25V','VSYS',K,mux)
G('Monitor: every cell voltage and the temperature go to the ADC (about 12 uA)')
for k,(net,top) in enumerate((('CELL1','330k'),('CELL2','680k'),('CELL3','1M'),('BAT_RAW','1.5M'))):
    at=(57,21+k*9) if k in(1,3) else (128,68)
    R(top,net,f'ADC_C{k+1}',K,at); R('330k',f'ADC_C{k+1}','GND',K,at); C('100n',f'ADC_C{k+1}',K,at)
add('TH','Device','Thermistor_NTC','10k NTC',R3,{1:'ADC_NTC',2:'GND'},K,near=(92.5,68),kind='R',mpn='NCP18XH103F03RB')
R('10k','3V3','ADC_NTC',K,(92.5,68)); C('100n','ADC_NTC',K,(92.5,68))

# ==== USB と電源 ====
K='PWR'; usb=(30,12); bb=(22,40); bk=(12,44)
G('USB-C input: ESD, PTC and surge protection')
add('J','Connector','USB_C_Receptacle_USB2.0_16P','USB-C','Connector_USB:USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal',
    {**{a:'GND' for a in('A1','A12','B1','B12','S1')},**{a:'VBUS_USB' for a in('A4','A9','B4','B9')},'A5':'CC1','B5':'CC2','A6':'USB_DP','B6':'USB_DP','A7':'USB_DM','B7':'USB_DM','A8':None,'B8':None},K,pos=(30,3.3),rot=180,kind='USB',mpn='USB4105-GF-A')
R('5.1k','CC1','GND',K,usb); R('5.1k','CC2','GND',K,usb)
add('U','Power_Protection','USBLC6-2SC6','USBLC6-2SC6',S6,{1:'USB_DP',6:'USB_DP',3:'USB_DM',4:'USB_DM',2:'GND',5:'VBUS_USB'},K,near=usb,kind='IC',mpn='USBLC6-2SC6')
add('F','Device','Polyfuse','PTC 1.1A 16V','Fuse:Fuse_1812_4532Metric',{1:'VBUS_USB',2:'VBUS'},K,near=usb,kind='F',mpn='MF-MSMF110/16-2')
add('D','Diode','SMF5V0A','SMF5.0A','Diode_SMD:D_SMF',{1:'VBUS',2:'GND'},K,near=usb,kind='D',mpn='SMF5.0A')
C('4.7u 25V','VBUS',K,usb); C('100n 25V','VBUS',K,usb)
G('5 V buck-boost: off below about 3.4 V so the cells are not over-discharged. SW_N turns it off with the power switch')
add('U',L,'TPS63070','TPS63070RNMR','NeoParts:TI_RNM0015A',{1:'PSSYNC',2:None,3:'VAUX',4:'GND',5:'FB5',6:'GND',7:'5V0',8:'5V0',9:'LX2',10:'GND',11:'LX1',12:'VSYS',13:'VSYS',14:'EN5',15:'GND'},K,near=bb,kind='IC',mpn='TPS63070RNMR')
add('L','Device','L','1.5uH 4.6A',IND,{1:'LX1',2:'LX2'},K,near=bb,kind='L',mpn='XFL4020-152MEC')
for v in('10u 25V','10u 25V'): C(v,'VSYS',K,bb)
C('100n 25V','VSYS',K,bb)
for v in('22u 10V','22u 10V','22u 10V'): C(v,'5V0',K,bb)
C('100n','VAUX',K,bb); R('10k','5V0','PSSYNC',K,bb,note='power save on')
R('680k','5V0','FB5',K,bb); R('130k','FB5','GND',K,bb)
R('390k','VSYS','EN5',K,bb); R('100k','EN5','GND',K,bb)
Q('2N7002','SW_N','GND','EN5',K,bb,'switch OFF stops USB power too')
G('3.3 V, 1.8 V and the power lamp')
add('U','Regulator_Switching','AP63203WU','AP63203WU-7',T6,{1:'3V3',2:'5V0',3:'5V0',4:'GND',5:'SW33',6:'BST33'},K,near=bk,kind='IC',mpn='AP63203WU-7')
add('L','Device','L','4.7uH 2.7A',IND,{1:'SW33',2:'3V3'},K,near=bk,kind='L',mpn='XFL4020-472MEC')
C('10u 25V','5V0',K,bk); C('100n','BST33',K,bk,b='SW33'); C('22u 10V','3V3',K,bk); C('22u 10V','3V3',K,bk)
v18=(112,77)
add('U','Regulator_Linear','AP2112K-1.8','AP2112K-1.8',S5,{1:'3V3',2:'GND',3:'3V3',4:None,5:'1V8'},K,near=v18,kind='IC',mpn='AP2112K-1.8TRG1')
C('1u','3V3',K,v18); C('1u','1V8',K,v18)
add('D','Device','LED','POWER green','LED_SMD:LED_0603_1608Metric',{1:'GND',2:'PWR_LED'},K,pos=(179.4,4.3),side='F',kind='R',mpn='150060GS75000')
R('1k','3V3','PWR_LED',K,(179.4,9))

# ==== 頭脳 ====
K='MCU'; s3=(47,48)
GPIO={0:'BOOT',1:'LCD_RST',2:'LCD_DC',3:'LCD_CS',4:'ADC_C1',5:'ADC_C2',6:'ADC_C3',7:'ADC_C4',8:'ADC_NTC',9:'ADC_VOL',10:'SD_D3',11:'SD_CMD',12:'SD_CLK_R',13:'SD_D0',
 14:'ENC1_A',21:'ENC1_B',47:'ENC2_A',48:'ENC2_B',15:'I2S_DOUT',16:'I2S_DIN',17:'I2S_BCLK',18:'I2S_WS',19:'USB_DM',20:'USB_DP',38:'KEY_INT',39:'I2C_SDA',40:'I2C_SCL',41:'LCD_SCK',42:'LCD_MOSI',45:'LCD_BL',46:'LED_DATA',43:'UART_TX',44:'UART_RX',35:None,36:None,37:None}
S3PIN={4:4,5:5,6:6,7:7,8:15,9:16,10:17,11:18,12:8,13:19,14:20,15:3,16:46,17:9,18:10,19:11,20:12,21:13,22:14,23:21,24:47,25:48,26:45,27:0,28:35,29:36,30:37,31:38,32:39,33:40,34:41,35:42,36:44,37:43,38:2,39:1}
G('ESP32-S3 (GPIO 35-37 are used inside the module by the PSRAM)')
add('U','RF_Module','ESP32-S3-WROOM-1','ESP32-S3-WROOM-1-N16R8','NeoParts:ESP32-S3-WROOM-1_no_radio',{1:'GND',40:'GND',41:'GND',2:'3V3',3:'EN',**{p:GPIO[g] for p,g in S3PIN.items()}},K,pos=(47.3,63),kind='S3',mpn='ESP32-S3-WROOM-1-N16R8')
C('22u 10V','3V3',K,s3); C('100n','3V3',K,s3); C('100n','3V3',K,s3)
R('10k','3V3','EN',K,s3); C('1u','EN',K,s3); R('10k','3V3','BOOT',K,s3); R('10k','3V3','KEY_INT',K,s3)
G('BOOT and RESET on the back, side by side at the same height. Test points')
for n,net in(('BOOT','BOOT'),('RESET','EN')): add('SW','Switch','SW_Push',n,'Button_Switch_SMD:SW_SPST_TL3342',{1:net,2:'GND'},K,pos=(SWX[n],SWY),kind='TACT',mpn='TL3342F160QG')
TP='TestPoint:TestPoint_Pad_D1.5mm'
for i,(n) in enumerate(('3V3','5V0','VSYS','1V8','GND','UART_TX','UART_RX','GND')): add('TP','Connector','TestPoint',n,TP,{1:n},K,pos=(105+(i%4)*4.5,9.5+(i//4)*5),kind='TP',nobom=True)

# ==== 液晶 ====
K='LCD'; lc=(63,36)
lcd={1:'GND',2:None,3:None,4:None,5:None,6:None,7:'3V3',8:'3V3',9:'LCD_MOSI',10:'LCD_CS',11:'LCD_SCK',12:'LCD_DC',13:'GND',**{p:'GND' for p in range(14,30)},30:'LCD_RST',31:'GND',32:'3V3',33:'3V3',**{p:'LCD_K' for p in range(34,38)},38:'LCD_A',39:'GND',40:None,'MP':'GND'}
G("LCD connector: IM2-0 = 110 (4-wire SPI), unused bus pins to GND as in the maker's wiring diagram")
add('J','Connector_Generic_MountingPin','Conn_01x40_MountingPin','LCD NHD-2.8-240320AF-CSXP-F','Connector_FFC-FPC:Omron_XF2M-4015-1A_1x40-1MP_P0.5mm_Horizontal',lcd,K,pos=(85.5,LCDC[1]),rot=270,side='F',kind='FPC',mpn='XF2M-4015-1A')
C('10u 25V','3V3',K,lc); C('100n','3V3',K,lc); R('10k','3V3','LCD_CS',K,lc); R('10k','3V3','LCD_RST',K,lc)
G('Backlight: about 100 mA, PWM, off while booting')
R('39R','5V0','LCD_A',K,lc,fp=R8); R('39R','5V0','LCD_A',K,lc,fp=R8)
Q('AO3400A','BL_G','GND','LCD_K',K,lc,'backlight'); R('100R','LCD_BL','BL_G',K,lc); R('10k','LCD_BL','GND',K,lc)

# ==== microSD ====
K='SD'; sd=(64,19)
G('microSD')
add('J','Connector','Micro_SD_Card_Det_Hirose_DM3AT','microSD','Connector_Card:microSD_HC_Hirose_DM3AT-SF-PEJM5',{1:'SD_D2',2:'SD_D3',3:'SD_CMD',4:'3V3',5:'SD_CLK',6:'GND',7:'SD_D0',8:'SD_D1',9:'GND',10:'SD_DET',11:'GND'},K,pos=(64,8.65),rot=180,kind='SD',mpn='DM3AT-SF-PEJM5')
for n in('SD_CMD','SD_D0','SD_D1','SD_D2','SD_D3'): R('10k','3V3',n,K,sd)
R('22R','SD_CLK_R','SD_CLK',K,sd); C('10u 25V','3V3',K,sd); C('100n','3V3',K,sd)

# ==== 音 ====
K='AUDIO'; cx=(100,76.8)
G('Codec: I2S slave, PLL from BCLK, I2C 0x18, held in reset until the firmware starts it')
add('U','Audio','TLV320AIC3100','TLV320AIC3100IRHB','Package_DFN_QFN:Texas_RHB0032E_VQFN-32-1EP_5x5mm_P0.5mm_EP3.45x3.45mm',
 {1:'GND',2:'3V3',3:'1V8',4:'I2S_DIN',5:'I2S_DOUT',6:'I2S_WS',7:'I2S_BCLK',8:'GND',9:'I2C_SDA',10:'I2C_SCL',11:'GND',12:'MICBIAS',13:'MIC_P',14:'LINE_IN',15:'MIC_N',16:'GND',17:'3V3A',18:'GND',19:'SPK_N',20:'GND',21:'5V0',22:'SPK_P',23:'SPK_N',24:'5V0',25:'GND',26:'SPK_P',27:'HPL',28:'3V3HP',29:'GND',30:'HPR',31:'CODEC_RST',32:None,33:'GND'},K,pos=cx,kind='IC',mpn='TLV320AIC3100IRHBR')
def FB(a,b,near): return add('FB','Device','FerriteBead','600R 0603',R3,{1:a,2:b},K,near=near,mpn='BLM18KG601SN1D')
FB('3V3','3V3A',cx); FB('3V3','3V3HP',cx)
for v,n in(('100n','3V3'),('1u','1V8'),('100n','1V8'),('10u 25V','3V3A'),('100n','3V3A'),('10u 25V','3V3HP'),('100n','3V3HP'),('22u 10V','5V0'),('100n','5V0'),('100n','5V0'),('1u','MICBIAS')): C(v,n,K,cx)
R('10k','CODEC_RST','GND',K,cx)
G('Microphone (differential)')
mk=(100,6)
add('MK',L,'SPH8878LR5H-1','MIC','NeoParts:Knowles_SPH8878LR5H',{1:'MIC_OP',2:'GND',3:'GND',4:'GND',5:'MICBIAS',6:'MIC_ON'},K,pos=(96.3,4.4),kind='MIC',mpn='SPH8878LR5H-1')
C('100n','MICBIAS',K,mk); C('1u','MIC_OP',K,mk,b='MIC_P'); C('1u','MIC_ON',K,mk,b='MIC_N')
G('AUDIO IN (line level) and PHONES')
JK='Connector_Audio:Jack_3.5mm_CUI_SJ-3524-SMT_Horizontal'
add('J','Connector_Audio','AudioJack3_SwitchT','AUDIO IN',JK,{'S':'GND','T':'IN_L','R':'IN_R','TN':'IN_SW'},K,pos=(134.9,6.3),kind='JACK',mpn='SJ-3524-SMT-TR')
add('J','Connector_Audio','AudioJack3_SwitchT','PHONES',JK,{'S':'GND','T':'HP_L','R':'HP_R','TN':'HP_SW'},K,pos=(158.75,6.3),kind='JACK',mpn='SJ-3524-SMT-TR')
li=(131,21); hp=(158.7,22)
R('22k','IN_L','IN_MIX',K,li); R('22k','IN_R','IN_MIX',K,li); R('4.7k','IN_MIX','GND',K,li); C('1n','IN_MIX',K,li); C('1u','IN_MIX',K,li,b='LINE_IN'); R('10k','IN_L','GND',K,li); R('10k','IN_R','GND',K,li); R('10k','IN_SW','LINE_DET',K,li)
C('100u 6.3V','HPL',K,hp,b='HP_L',fp=C12); C('100u 6.3V','HPR',K,hp,b='HP_R',fp=C12); R('10k','HP_L','GND',K,hp); R('10k','HP_R','GND',K,hp); R('10k','HP_SW','HP_DET',K,hp)
for n,x in(('IN_L',128),('IN_R',141),('HP_L',152),('HP_R',165.5)): add('D','Device','D_TVS','ESD 5V bidir',SOD,{1:n,2:'GND'},K,near=(x,18),kind='D',mpn='PESD5V0S1BA')
G('Speaker')
FB('SPK_P','SPKO_P',(86,77)); FB('SPK_N','SPKO_N',(86,77))
add('J','Connector_Generic_MountingPin','Conn_01x02_MountingPin','SPEAKER 8R 1W','Connector_JST:JST_PH_S2B-PH-SM4-TB_1x02-1MP_P2.00mm_Horizontal',{1:'SPKO_P',2:'SPKO_N','MP':'GND'},K,near=(76,77),kind='JST',mpn='S2B-PH-SM4-TB')

# ==== パッドと光 ====
K='PADS'
G('16 pads')
for j in range(2):
    for i in range(8): add('SW','Switch','SW_Push',f'PAD{j*8+i+1}','NeoParts:Kailh_Choc_V1',{1:f'PAD{j*8+i+1}',2:'GND'},K,pos=(PX[i],PY[j]),side='F',kind='CHOC',mpn='CPG135001D01')
G('16 RGB LEDs, one chain: upper row left to right, lower row right to left')
order=[(i,0) for i in range(8)]+[(i,1) for i in reversed(range(8))]   # 上の段を左→右、下の段を右→左
for k,(i,j) in enumerate(order):
    add('D',L,'SK6812MINI-E','SK6812MINI-E','NeoParts:SK6812MINI-E_reverse',{1:'5V_LED',2:f'LED{k+1}' if k<15 else None,3:'GND',4:f'LED{k}' if k else 'LED_IN'},K,pos=(PX[i],PY[j]+4.7),kind='LED',mpn='SK6812MINI-E')
    C('100n','5V_LED',K,(PX[i]+6.6,PY[j]+4.7))
G('LED power switch (off at power-on) and 5 V level buffer')
lb=(12,82)
Q('AO3401A','LEDP_G','5V0','5V_LED',K,lb,'LED power, default off'); R('100k','5V0','LEDP_G',K,lb); C('100n','5V0',K,lb,b='LEDP_G',note='soft start'); R('10k','LEDP_G','LEDP_D',K,lb)
Q('2N7002','LED_EN','GND','LEDP_D',K,lb); R('10k','LED_EN','GND',K,lb)
add('U','74xGxx','74AHCT1G125','74AHCT1G125',S5,{1:'GND',2:'LED_DATA',3:'GND',4:'LED_BUF',5:'5V_LED'},K,near=lb,kind='IC',mpn='SN74AHCT1G125DBVR')
C('100n','5V_LED',K,lb); R('330R','LED_BUF','LED_IN',K,lb)
C('100u 6.3V','5V_LED',K,(73.6,100.8),fp=C12); C('100u 6.3V','5V_LED',K,(115.6,100.8),fp=C12)

# ==== ボタンとつまみ ====
K='KEYS'; B3='NeoParts:Omron_B3FS-4055P'
G('Function keys, D-pad and A / B / X / Y. PLAY is also START, EDIT is also SELECT')
FKEY=['PLAY','REC','ONE_SHOT','LOOP','EDIT','DEL','BANK_A','BANK_B','BANK_C','BANK_D']
for n,x in zip(FKEY,FX): add('SW','Switch','SW_Push',n.replace('_',' '),B3,{1:n,2:'GND'},K,pos=(x,73.2),rot=90,side='F',kind='SW12',mpn='B3FS-4055P')
D=12.5
for n,dx,dy in(('UP',0,-D),('DOWN',0,D),('LEFT',-D,0),('RIGHT',D,0)): add('SW','Switch','SW_Push',n,B3,{1:'BTN_'+n,2:'GND'},K,pos=(32+dx,43.2+dy),side='F',kind='SW12',mpn='B3FS-4055P')
for n,dx,dy in(('X',0,-D),('Y',-D,0),('A',D,0),('B',0,D)): add('SW','Switch','SW_Push',n,B3,{1:'BTN_'+n,2:'GND'},K,pos=(159+dx,45.4+dy),side='F',kind='SW12',mpn='B3FS-4055P')
G('Two encoders with push switch, and the volume slider')
for k,x in enumerate((147,171),1):
    add('ENC',L,'EC11_SW',f'FX {k}','Rotary_Encoder:RotaryEncoder_Alps_EC11E-Switch_Vertical_H20mm',{'A':f'ENC{k}_A','B':f'ENC{k}_B','C':'GND','S1':f'ENC{k}_SW','S2':'GND','MP':'GND'},K,pos=(x,18.8),side='F',kind='ENC',mpn='EC11E15244B2')
    for n in 'AB': R('10k','3V3',f'ENC{k}_{n}',K,(x+2,31)); C('10n',f'ENC{k}_{n}',K,(x+2,31))
add('RV',L,'Slide_Pot','VOLUME 10k','Potentiometer_THT:Potentiometer_Bourns_PTA3043_Single_Slide',{1:'GND',2:'VOL_W',3:'3V3','MP':'GND'},K,pos=(30.6,17.4),side='F',kind='RV',mpn='PTA3043-2015CPB103')
R('1k','VOL_W','ADC_VOL',K,(50,15)); C('100n','ADC_VOL',K,(50,15))
G('I/O expanders: 36 switches and the detect lines. Any change pulls KEY_INT low')
P0=[4,5,6,7,8,9,10,11,13,14,15,16,17,18,19,20]
EXP=[['PAD1','PAD2','PAD3','PAD9','PAD10','PAD11','PLAY','REC','ONE_SHOT','BTN_UP','BTN_DOWN','BTN_LEFT','BTN_RIGHT','LED_EN','MUX_ST','SD_DET'],
     ['PAD4','PAD5','PAD6','PAD12','PAD13','PAD14','LOOP','EDIT','DEL','BANK_A','CODEC_RST',None,None,None,None,None],
     ['PAD7','PAD8','PAD15','PAD16','BANK_B','BANK_C','BANK_D','BTN_X','BTN_Y','BTN_A','BTN_B','ENC1_SW','ENC2_SW','HP_DET','LINE_DET',None]]
for k,(a,nets) in enumerate(zip((0,3,6),EXP)):
    add('U','Interface_Expansion','TCA9555PWR','TCA9555PWR','Package_SO:TSSOP-24_4.4x7.8mm_P0.65mm',{1:'KEY_INT',21:'3V3' if k&1 else 'GND',2:'3V3' if k&2 else 'GND',3:'GND',12:'GND',24:'3V3',22:'I2C_SCL',23:'I2C_SDA',**dict(zip(P0,nets))},K,pos=(PX[a]+10.35,PY[0]+.4),kind='IC',mpn='TCA9555PWR',note=f'I2C 0x{0x20+k:02X}')
    C('100n','3V3',K,(PX[a]+10.35,PY[0]+7))
for n in('I2C_SDA','I2C_SCL'): R('4.7k','3V3',n,K,(PX[0]+10.35,PY[0]+8))

# ==== 固定 ====
K='MECH'
G('Legs and speaker. The flags below only tell the rule check where power comes from')
for k,(x,y) in enumerate(((5.6,5.6),(BW-5.6,5.6),(5.6,BH-5.6),(BW-5.6,BH-5.6))): add('H','Mechanical','MountingHole_Pad','M3 leg','MountingHole:MountingHole_3.2mm_M3_Pad',{1:'GND'},K,pos=(x,y),kind='HOLE',nobom=True)
add('LS','Mechanical','MountingHole','Speaker 28mm (glued)','NeoParts:Speaker_28mm_outline',{},K,pos=(21.6,64),kind='SPK',mpn='28 mm 8 ohm 1 W')
PWR_FLAGS=['GND','VBUS_USB','VBUS','BAT_SW','BAT_RAW','3V3','5V_LED','3V3A','3V3HP']
