# 快速 / 区間快速 on the side signs: white letters on colour
import sys,json,numpy as np,cv2
from ov import fit,mask,show
def ink(n):
    im=cv2.imread(f's_{n}.png').astype(np.float32); r=im[...,2]; 
    if n=='sr-kameyama': r=im[...,0]
    H=im.shape[0]-40; sp=int(20+.40*1430); bg=cv2.GaussianBlur(cv2.erode(cv2.GaussianBlur(r,(0,0),2),np.ones((41,81))),(0,0),12); pk=cv2.GaussianBlur(cv2.dilate(cv2.GaussianBlur(r,(0,0),2),np.ones((41,91))),(0,0),16)
    return np.clip((r-bg)/np.maximum(pk-bg,30),0,1),im,H
def split(n):
    im=cv2.imread(f's_{n}.png').astype(np.float32); H=im.shape[0]-40; r=im[...,2]; o=[]
    for y in range(20+int(.72*H),20+int(.88*H),3): p=np.convolve(r[y,20+500:20+760],np.ones(5)/5,'same'); d=np.diff(p)[5:-5]; o.append((d.argmax()+5.5+500)/1430)
    return float(np.median(o))
if __name__=='__main__':
    T=[]
    for n in sys.argv[2:]:
        a,im,H=ink(n); S=split(n); nar=H<300; y=(.27,.71) if nar else (.30,.74); W1=S*1430
        if n=='sr-kameyama': L=[('区',.10,.175,.31,.72),('間',.17,.25,.31,.72),('快',.235,.32,.31,.72),('速',.31,.39,.31,.72)]
        else: L=[('快',.10,.20,*y),('速',.24,.37,*y)]
        out=[]; z=np.ascontiguousarray(im.astype(np.uint8)); s=.5
        for c,x0,x1,t,b in L:
            best=None
            X0,X1,Y0,Y1=int(max(20+x0*1430-45,22)),int(20+x1*1430+30),int(20+t*H-30),int(20+b*H+30); q=cv2.resize(a[Y0:Y1,X0:X1].astype(np.float32),None,fx=s,fy=s,interpolation=cv2.INTER_AREA)
            for dx in (-16,-8,0,8):
                for dy in (-6,0,6):
                    r,e=fit(c,q,(np.array([20+x0*1430-X0,20+t*H-Y0,20+x1*1430-X0,20+b*H-Y0])*s+[dx,dy,dx,dy]),1.2)
                    if best is None or e<best[1]: best=(r,e)
            r,e=best; r=r/s+[X0,Y0,X0,Y0]; out.append((c,[float((r[0]-20)/1430),float((r[1]-20)/H),float((r[2]-20)/1430),float((r[3]-20)/H)],float(e)))
            from src_glyphs import table,flat
            for sh in table()[c][1]:
                for o in sh: cv2.polylines(z,[((np.array([p[:2] for p in flat(o)])/1000*[r[2]-r[0],r[3]-r[1]]+[r[0],r[1]])*16).astype(np.int32).reshape(-1,1,2)],True,(0,0,255),1,cv2.LINE_AA,4)
        json.dump(dict(split=S,boxes=out),open(f'v_{n}.json','w'),ensure_ascii=False); print(n,'split %.3f'%S,'  '.join('%s x %.3f-%.3f y %.3f-%.3f e%.2f'%(c,b[0],b[2],b[1],b[3],e) for c,b,e in out),flush=True); T.append(z[:,:700])
    W=max(t.shape[1] for t in T); cv2.imwrite(sys.argv[1],np.vstack([np.pad(t,((0,6),(0,W-t.shape[1]),(0,0))) for t in T]))
