# Fit the window outline (fixed proportions) to every side photo and save a front view: 1430 px = 0.715 m wide.
import sys, json, numpy as np, cv2
from scipy.ndimage import map_coordinates as mc
from side import load, window
S=2000.  # px per metre
def rr(w,h,rad,off,n=16,m=60):
    w+=2*off; h+=2*off; rad+=off; P=[]
    for cx,cy,a in ((w/2-rad,-h/2+rad,-90),(w/2-rad,h/2-rad,0),(-w/2+rad,h/2-rad,90),(-w/2+rad,-h/2+rad,180)):
        for k in np.linspace(0,90,n): u=np.radians(a+k); P.append((cx+rad*np.cos(u),cy+rad*np.sin(u)))
    P=np.array(P); Q=np.vstack([P,P[:1]]); d=np.r_[0,np.cumsum(np.hypot(*np.diff(Q,axis=0).T))]; t=np.linspace(0,d[-1],240,endpoint=False); return np.c_[np.interp(t,d,Q[:,0]),np.interp(t,d,Q[:,1])]
def T(p,P):
    cx,cy,s,a,gx,gy=p; c,q=np.cos(a),np.sin(a); x=P[:,0]*s; y=P[:,1]*s; w=1+gx*P[:,0]+gy*P[:,1]; return np.c_[cx+(x*c-y*q)/w,cy+(x*q+y*c)/w]
M={'kozoji-n':(58.3,441.4,133.6,206.3),'nis':(44,438,113,222),'r-nakatsugawa-n':(41.4,439.7,130,202),'sr-kameyama':(54,425,137,208),'nakatsugawa':(31.5,456.7,110,231),'k-setoguchi':(64.6,422.7,130,229.6),'k-setoguchi-n':(71.9,416,148.8,214.8)}
def fit(n):
    if n in M:
        l,r,t,b=M[n]; im=load(n); x,y,w,h=l+4,t+4,(r-l)*.697/.715,b-t-8
    else: im,b=window(n); r,th,x,y,w,h=b
    nar=n.endswith('-n') or n=='sr-kameyama'; H,R=(.138,.048) if nar else (.198,.060); g=cv2.GaussianBlur(im.mean(2),(0,0),.6); g=np.minimum(g,np.percentile(g,90))
    k=1/600.; Pi=[rr(.715,H,R,-o) for o in (.002,.0045)]; Po=[rr(.715,H,R,o) for o in (.0025,.006)]
    def sc(p):
        s=0
        for q in Po: u=T(p,q); s+=np.clip(mc(g,[u[:,1],u[:,0]],order=1,mode='nearest'),0,130).mean()
        for q in Pi: u=T(p,q); s-=np.clip(mc(g,[u[:,1],u[:,0]],order=1,mode='nearest'),0,130).mean()
        return s
    best=(-1e9,None); s0=w/.697
    for s in s0*np.linspace(.97,1.06,10):
        for dx in np.arange(-5,5.1,1.25):
            for dy in np.arange(-5,5.1,1.25):
                p=np.array([x+w/2+dx,y+h/2+dy,s,0,0,0]); v=sc(p)
                if v>best[0]: best=(v,p)
    v,p=best; rng=np.random.default_rng(0); sg=np.array([1.5,1.5,5,.008,.02,.05])
    for i in range(3500):
        q=p+rng.normal(size=6)*sg*rng.choice([1,.3,.1,.03]); q[4]=np.clip(q[4],-.12,.12); q[5]=np.clip(q[5],-.25,.25); u=sc(q)
        if u>v: v,p=u,q
    return im,p,v,H
if __name__=='__main__':
    for n in sys.argv[1:]:
        im,p,v,H=fit(n); W0,H0=int(.735*S),int((H+.02)*S); X,Y=np.meshgrid(np.arange(W0),np.arange(H0)); P=np.c_[(X.ravel()+.5)/S-.735/2,(Y.ravel()+.5)/S-(H+.02)/2]; u=T(p,P)
        o=np.stack([mc(im[...,c],[u[:,1],u[:,0]],order=3,mode='nearest').reshape(H0,W0) for c in range(3)],-1); cv2.imwrite(f's_{n}.png',np.clip(o,0,255).astype(np.uint8)[:,:,::-1])
        print(n,'score %.0f'%v,'scale %.1f px/m rot %.2f persp %.3f %.3f'%(p[2],np.degrees(p[3]),p[4],p[5]),flush=True)
