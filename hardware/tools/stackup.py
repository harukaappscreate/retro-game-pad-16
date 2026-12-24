# 層の構成と色（白いレジスト・黒い印刷・金めっき）を書き足す
p='../retro-game-pad-16.kicad_pcb'; s=open(p).read()
L=lambda n,t,th,x='':f'      (layer "{n}" (type "{t}") (thickness {th}){x})\n'
D=' (material "FR4") (epsilon_r 4.5) (loss_tangent 0.02)'
S='    (stackup\n      (layer "F.SilkS" (type "Top Silk Screen") (color "Black"))\n      (layer "F.Paste" (type "Top Solder Paste"))\n      (layer "F.Mask" (type "Top Solder Mask") (color "White") (thickness 0.01))\n'+L('F.Cu','copper',.035)+L('dielectric 1','prepreg',.2,D)+L('In1.Cu','copper',.035)+L('dielectric 2','core',1.04,D)+L('In2.Cu','copper',.035)+L('dielectric 3','prepreg',.2,D)+L('B.Cu','copper',.035)+'      (layer "B.Mask" (type "Bottom Solder Mask") (color "White") (thickness 0.01))\n      (layer "B.Paste" (type "Bottom Solder Paste"))\n      (layer "B.SilkS" (type "Bottom Silk Screen") (color "Black"))\n      (copper_finish "ENIG")\n      (dielectric_constraints no)\n    )\n'
assert s.count('  (setup\n')==1
if 'stackup' not in s: s=s.replace('  (setup\n','  (setup\n'+S,1); open(p,'w').write(s)
print('stackup ok')
