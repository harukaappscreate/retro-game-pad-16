# 層を重ねて、できあがりに近い絵を作る
import subprocess,sys,io,numpy as np,cairosvg
from PIL import Image; Image.MAX_IMAGE_PIXELS=None
P='../retro-game-pad-16.kicad_pcb'; WPX=int(sys.argv[1]) if len(sys.argv)>1 else 2280
def lay(l,mir):
    subprocess.run(['kicad-cli','pcb','export','svg',P,'-o','/tmp/v.svg','-l',l,'--page-size-mode','2','--exclude-drawing-sheet','--black-and-white']+(['--mirror'] if 0 else []),capture_output=True)
    im=Image.open(io.BytesIO(cairosvg.svg2png(url='/tmp/v.svg',output_width=WPX))).convert('RGBA'); a=np.asarray(im).astype(np.float32)/255; m=a[...,3]*(1-a[...,:3].mean(-1)); return m[:,::-1] if mir else m
def comp(side,MASK=(238,232,214),INK=(38,37,34)):
    s=side; mir=s=='B'; cu,ma,si,ed=[lay(x,mir) for x in(f'{s}.Cu',f'{s}.Mask',f'{s}.SilkS','Edge.Cuts')]
    h,w=cu.shape; f=lambda c:np.array(c,np.float32)
    from scipy import ndimage as nd
    lab,_=nd.label(ed<.12); inside=(lab!=lab[2,2])&(lab!=0); ids=np.bincount(lab[inside]); main=ids.argmax(); board=nd.binary_dilation(lab==main,iterations=1).astype(np.float32)
    base=f(MASK)*(1-.055*cu[...,None]); img=base
    ex=ma*cu; img=img*(1-ex[...,None])+f((201,158,74))*ex[...,None]; bare=ma*(1-cu); img=img*(1-bare[...,None])+f((196,184,140))*bare[...,None]
    sk=si*(1-ma); img=img*(1-sk[...,None])+f(INK)*sk[...,None]; img=img*board[...,None]+f((96,108,116))*(1-board[...,None])
    return Image.fromarray(img.clip(0,255).astype('uint8'))
if __name__=='__main__':
    for s in "FB":
        comp(s).save(f"/tmp/view_{s}.png"); comp(s,MASK=(246,246,243)).save(f"/tmp/viewW_{s}.png")
    for l,n in(('F.Cu','cF'),('In2.Cu','c2'),('B.Cu','cB')): Image.fromarray((255-lay(l,l[0]=='B')*255).astype('uint8')).save(f'/tmp/{n}.png')
