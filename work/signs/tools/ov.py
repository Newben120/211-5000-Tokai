# Overlay the clean outlines on the photos: fit box (4 params) by maximising agreement with the ink map.
import sys,json,numpy as np,cv2
from scipy.optimize import minimize
from src_glyphs import table,flat
import sbig
G=table()
def mask(ch,box,shape,ss=4):
    m=np.zeros((shape[0]*ss,shape[1]*ss),np.uint8); x0,y0,x1,y1=box
    for sh in G[ch][1]:
        t=np.zeros_like(m); cv2.fillPoly(t,[((np.array([p[:2] for p in flat(o)])/1000*[x1-x0,y1-y0]+[x0,y0])*ss*16).astype(np.int32).reshape(-1,1,2) for o in sh],255,cv2.LINE_8,4); m=np.maximum(m,t)
    return cv2.resize(m,(shape[1],shape[0]),interpolation=cv2.INTER_AREA).astype(np.float32)/255
def fit(ch,a,b0,blur=1.5):
    f=lambda b: float(((cv2.GaussianBlur(mask(ch,b,a.shape),(0,0),blur)-a)**2).sum())
    b=np.array(b0,float); step=np.array([4,4,4,4.]); v=f(b)
    while step.max()>.1:
        ok=False
        for i in range(4):
            for s in (step[i],-step[i]):
                c=b.copy(); c[i]+=s; u=f(c)
                if u<v: v,b,ok=u,c,True; break
        for T in ([1,0,1,0],[0,1,0,1]):
            for s in (step[0],-step[0]):
                c=b+np.array(T)*s; u=f(c)
                if u<v: v,b,ok=u,c,True
        if not ok: step=step/2
    return b,v/max(mask(ch,b,a.shape).sum(),1)
def show(ch,c,b,h=420):
    s=h/c.shape[0]; z=cv2.resize(c,None,fx=s,fy=s,interpolation=cv2.INTER_CUBIC).copy(); z=np.ascontiguousarray(np.clip(z,0,255).astype(np.uint8)); x0,y0,x1,y1=b
    for sh in G[ch][1]:
        for o in sh: cv2.polylines(z,[((np.array([p[:2] for p in flat(o)])/1000*[x1-x0,y1-y0]+[x0,y0])*s*16).astype(np.int32).reshape(-1,1,2)],True,(0,0,255),1,cv2.LINE_AA,4)
    return z
if __name__=='__main__':
    T=[]
    for ch in sys.argv[2:]:
        key=ch; ch=ch[0]
        if key in sbig.B and ch not in '名古屋': c=sbig.cut(key); a=np.clip(sbig.prof(key),0,1)
        else:
            import front; k,b=json.load(open('fg.json'))[key]['src'],json.load(open('fg.json'))[key]['box']; x0,y0,x1,y1=[int(t) for t in b]; sl=(slice(y0-15,y1+16),slice(x0-15,x1+16)); c=cv2.imread(f'../rev/r{k}.png')[sl].astype(np.float32); a=front.ink(k)[sl]
        ys,xs=np.where(cv2.GaussianBlur(a,(0,0),2)>.6); b0=(np.percentile(xs,.5),np.percentile(ys,.5),np.percentile(xs,99.5),np.percentile(ys,99.5))
        b,e=fit(ch,a.astype(np.float32),b0); z=show(ch,c,b); T.append(np.pad(z,((0,8),(0,8),(0,0)))); print(key,'err %.3f'%e,np.round(b,1),flush=True)
    rows=[];r=[];w=0
    for t in T:
        if w+t.shape[1]>2000: rows.append(np.hstack(r)); r=[]; w=0
        r.append(t); w+=t.shape[1]
    rows.append(np.hstack(r)); W=max(t.shape[1] for t in rows); cv2.imwrite(sys.argv[1],np.vstack([np.pad(t,((0,0),(0,W-t.shape[1]),(0,0))) for t in rows]))
