# design.py のつながりを点検する
import sys; from collections import defaultdict
import libinfo, design as d, pcbnew
from sexp import *
_nl=parse(open('../lib/NeoParts.kicad_sym').read())[0]
def sym(l,n):
    if l=='NeoParts': return next(s for s in find(_nl,'symbol') if s[1]==n)
    return libinfo.resolve(l,n)
def fpt(name):
    l,n=name.split(':'); p='../lib/NeoParts.pretty' if l=='NeoParts' else f'/usr/share/kicad/footprints/{l}.pretty'
    return pcbnew.FootprintLoad(p,n)
err=[];warn=[]
nets=defaultdict(list); fc={}
for p in d.PARTS:
    try: ps=libinfo.pins(sym(p['lib'],p['sym']))
    except Exception as e: err.append((p['ref'],'記号が無い',p['lib'],p['sym'])); continue
    nums={q['num'] for q in ps}
    for k in p['pins']:
        if k not in nums: err.append((p['ref'],'記号に無い端子',k))
    for q in ps:
        if q['num'] not in p['pins'] and q['type']!='no_connect': err.append((p['ref'],p['sym'],'つなぎ先を決めていない端子',q['num'],q['name']))
    if p['fp'] not in fc: fc[p['fp']]=fpt(p['fp'])
    f=fc[p['fp']]
    if f is None: err.append((p['ref'],'足形が無い',p['fp'])); continue
    pads={q.GetNumber() for q in f.Pads() if q.GetNumber()}
    for k,n in p['pins'].items():
        if k not in pads: err.append((p['ref'],p['fp'],'足形に無い端子',k,n))
        if n: nets[n].append((p['ref'],k))
    for k in pads-set(p['pins']): warn.append((p['ref'],'使っていないパッド',k))
for n,v in sorted(nets.items()):
    if len({r for r,_ in v})<2: err.append(('NET',n,'相手がいない',v))
refs=[p['ref'] for p in d.PARTS]; assert len(refs)==len(set(refs))
used=[g for g in d.GPIO.values() if g]; assert len(used)==len(set(used)),'GPIO 重複'
assert sorted(d.S3PIN)==[k for k in range(4,40)],'S3 の端子が足りない'
ex=[n for e in d.EXP for n in e if n]; assert len(ex)==len(set(ex))
sw={list(p['pins'].values())[0] for p in d.PARTS if p['sym']=='SW_Push'}
miss=[s for s in sw if s not in ex and s not in('BOOT','EN')]
if miss: err.append(('読み取り先の無いボタン',miss))
V=dict(BAT=6.0)
def R(net_a,net_b):
    o=[p for p in d.PARTS if p['sym']=='R' and set(p['pins'].values())=={net_a,net_b}]
    f=lambda s:float(s.rstrip('kMR'))*({'k':1e3,'M':1e6,'R':1}[s[-1]]); g=[f(p['value']) for p in o]; return 1/sum(1/x for x in g)
a=lambda top,mid:(R(top,mid)+R(mid,'GND'))/R(mid,'GND')
print('PR1  USB 優先  %.2f V (%.2f-%.2f)'%tuple(x*a('VBUS','PR1') for x in(1.06,1.01,1.10)))
print('OV1  USB 上限  %.2f V (%.2f-%.2f)'%tuple(x*a('VBUS','OV1') for x in(1.06,1.01,1.10)))
print('OV2  電池上限  %.2f V (%.2f-%.2f)'%tuple(x*a('BAT_SW','OV2') for x in(1.06,1.01,1.10)))
print('ILIM %.2f A'%(65.2*(R('ILIM','GND')/1e3)**-.861)); print('5V0 = %.3f V'%(.8*a('5V0','FB5')))
print('EN5  入 %.2f V / 切 %.2f V'%(.8*a('VSYS','EN5'),.7*a('VSYS','EN5')))
I=0
for k,(n,v,hi) in enumerate((('CELL1',1.5,4.2),('CELL2',3,8.4),('CELL3',4.5,12.6),('BAT_RAW',6,16.8)),1):
    r=a(n,f'ADC_C{k}'); I+=v/(R(n,f'ADC_C{k}')+R(f'ADC_C{k}','GND')); print(f'ADC_C{k} 乾電池 {v/r:.2f} V / 10440 を 4 本入れたとき {hi/r:.2f} V')
print('切っているときの見張りの電流 %.1f uA → 1 年で %.0f mAh'%(I*1e6,I*8766e3)); 
rb=39/2; print('明かり %.0f mA、抵抗 1 本 %.0f mW'%((4.985-3.1)/rb*1e3,((4.985-3.1)/rb/2)**2*39e3))
print('部品',len(d.PARTS),'ネット',len(nets),'端子',sum(map(len,nets.values()))); 
from collections import Counter
print('誤り',len(err)); [print('  ',e) for e in err]; print('注意',Counter((w[1],w[2]) for w in warn)); print([w for w in warn][:12])
