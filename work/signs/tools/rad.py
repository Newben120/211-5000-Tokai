import numpy as np, cv2
from side import load
# outer boxes from win.py: left, right, top, bottom
import subprocess
O={'jinryo-n':(25.3,460.3,127,211),'r-nagoya-n':(21.3,465.3,124.7,210.4),'nakatsugawa-n':(24,453.7,133,216),'yokkaichi':(28,453.7,115.7,232.7),'mizunami':(22,456,113,234),'nagoya':(28.7,455.7,116.3,234.3)}
def rr(l,r,t,b,rad,n=24):
    P=[]
    for cx,cy,a in ((r-rad,t+rad,-90),(r-rad,b-rad,0),(l+rad,b-rad,90),(l+rad,t+rad,180)):
        for k in np.linspace(0,90,n): u=np.radians(a+k); P.append((cx+rad*np.cos(u),cy+rad*np.sin(u)))
    return np.array(P)
T=[]
for n,(l,r,t,b) in O.items():
    im=load(n); g=cv2.GaussianBlur(im.mean(2),(0,0),.7); best=[]
    from scipy.ndimage import map_coordinates as mc
    for dx in (-1,0,1):
      for dy in (-1.5,-.75,0,.75,1.5):
        for rad in np.arange(15,(b-t)/2+.1,.5):
            s=0
            for q,sg in ((rr(l+dx-1.2,r+dx+1.2,t+dy-1.2,b+dy+1.2,rad+1.2),1),(rr(l+dx+1.5,r+dx-1.5,t+dy+1.5,b+dy-1.5,rad-1.5),-1)): s+=sg*np.clip(mc(g,[q[:,1],q[:,0]],order=1),0,140).mean()
            best.append((s,rad,dx,dy))
    best.sort(reverse=True); w=r-l; print(n,'radius',best[0][1:],'= %.1f mm'%(best[0][1]*715/w),'next',[round(x[1]*715/w,1) for x in best[1:6]])
    z=cv2.resize(im[int(t)-12:int(b)+13,int(l)-10:int(l)+70],None,fx=5,fy=5,interpolation=cv2.INTER_CUBIC).copy(); q=(rr(l+best[0][2],r+best[0][2],t+best[0][3],b+best[0][3],best[0][1])-[int(l)-10,int(t)-12]+.5)*5
    cv2.polylines(z,[q.astype(np.int32).reshape(-1,1,2)],True,(255,0,0),1,cv2.LINE_AA); z=np.pad(z,((0,740-z.shape[0]) if z.shape[0]<740 else (0,0),(0,6),(0,0))); T.append(z[:740])
cv2.imwrite('rad.png',np.hstack(T)[:,:,::-1])
