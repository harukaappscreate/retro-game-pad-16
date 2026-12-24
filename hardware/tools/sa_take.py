import json,sys,os
b=min((float(open(f'/tmp/sa{s}.out').readline().split()[0]),s) for s in sys.argv[1:]); refs=json.load(open('/tmp/sa.refs')); L=open(f'/tmp/sa{b[1]}.out').read().split('\n')[1:]
os.environ['NO_PL']='1'; import design
pos={p['ref'] for p in design.PARTS if p['pos']}
json.dump({r:[round(float(a),3) for a in l.split()[:2]]+[int(l.split()[2])] for r,l in zip(refs,L) if r not in pos},open('placement.json','w')); print(b)
