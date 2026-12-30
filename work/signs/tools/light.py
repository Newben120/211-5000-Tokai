import cv2,numpy as np
def prof(n):
    im=cv2.imread(f's_{n}.png')[:,:,::-1].astype(np.float32); H=im.shape[0]-40; xs=[.03,.06,.09,.12,.15,.2,.25,.3,.4,.5,.6,.7,.75,.8,.85,.88,.91,.94,.97]; out=[]
    for y in (.09,.5,.72,.93):
        r=[]
        for x in xs:
            c=im[20+int((y-.015)*H):20+int((y+.015)*H)+1,20+int((x-.012)*1430):20+int((x+.012)*1430)].reshape(-1,3); l=c.mean(1); r.append(c[l>=np.percentile(l,70)].mean(0))
        out.append(np.array(r))
    ref=np.percentile(np.array(out)[1:3,6:13].mean(-1),90); return xs,out,ref
for n in ('yokkaichi','mizunami','nagoya','kuwana','kozoji','mizunami-n','jinryo-n','tajimi-n','kozoji-n','tokishi-n','nakatsugawa-n'):
    xs,o,ref=prof(n); print(n,'ref %.0f'%ref)
    for y,r in zip((.09,.5,.72,.93),o): print('   y%.2f'%y,' '.join('%3d'%(v/ref*100) for v in r.mean(1)))
print('x ',' '.join('%3d'%(x*100) for x in xs))
import json
from src_glyphs import table,flat
def ink(n,ch,th=None):
    im=cv2.imread(f's_{n}.png')[:,:,::-1].astype(np.float32); H=im.shape[0]-40; L=json.load(open(f'l_{n}.json')); r=[]
    from ov import mask
    for c,b,e in L:
        m=mask(c,[20+b[0]*1430,20+b[1]*H,20+b[2]*1430,20+b[3]*H],im.shape[:2],2); m=cv2.erode(m,np.ones((9,9)))>.99; p=im[m]; r.append((c,np.median(p,0).round()))
    return r
for n in ('yokkaichi','mizunami','kuwana','nagoya','jinryo-n','mizunami-n','tajimi-n','r-mizunami','r-mizunami-n','r-nagoya-n','sr-kameyama'): print(n,[(c,[int(v) for v in p]) for c,p in ink(n,None)])
for n,x in (('r-nagoya',.375),('r-mizunami',.375),('r-nagoya-n',.39),('r-tajimi-n',.39),('r-mizunami-n',.39),('r-nakatsugawa-n',.39),('sr-kameyama',.4)):
    im=cv2.imread(f's_{n}.png')[:,:,::-1].astype(np.float32); H=im.shape[0]-40; g=lambda x,y: [int(v) for v in np.median(im[20+int((y-.04)*H):20+int((y+.04)*H),20+int((x-.004)*1430):20+int((x+.004)*1430)].reshape(-1,3),0)]; print(n,'colour',g(x,.5),g(.21 if 'n' in n[-2:] else .19,.5),g(.05,.5),'white beside',g(x+.045,.5))
