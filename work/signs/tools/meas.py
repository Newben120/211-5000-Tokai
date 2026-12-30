# Ink boxes of every kanji and of the romaji, as fractions of the window outline.
import sys, json, numpy as np, cv2
from vec import contours
LAY={ # expected centres of the kanji (fraction of the width) for each photo group
 '3':[.2,.5,.8],'2':[.25,.75],'r3':[.47,.67,.87],'r2':[.51,.84]}
G={'3':['nagoya','kozoji','tajimi','nakatsugawa','tokishi','yokkaichi'],'2':['mizunami','kuwana','kameyama','nis'],'r3':['r-nagoya','r-nakatsugawa','r-tajimi'],'r2':['r-mizunami']}
Gn={'3':['nagoya-n','kozoji-n','tajimi-n','nakatsugawa-n','tokishi-n'],'2':['mizunami-n','jinryo-n','nis-n'],'r3':['r-nagoya-n','r-nakatsugawa-n','r-tajimi-n'],'r2':['r-mizunami-n','sr-kameyama']}
def ink(n):
    im=cv2.imread(f's_{n}.png').astype(np.float32); r=im[...,2]; H=im.shape[0]
    bg=cv2.GaussianBlur(cv2.dilate(cv2.GaussianBlur(r,(0,0),2),np.ones((9,75))),(0,0),14); d=np.percentile(r[int(H*.2):int(H*.75),300:1200],3)
    return np.clip((bg-r)/np.maximum(bg-d,25),0,1.2),im
def boxes(n,kind):
    a,im=ink(n); H,W=a.shape; hh=H-40.; y0,y1=20,H-20; m=np.zeros_like(a); m[y0+14:y1-12,52:W-52]=1
    if kind[0]=='r': m[:, :int(.445*1430)+20 if n!='sr-kameyama' else int(.44*1430)+20]=0
    a=a*m; C=[c for c in contours(cv2.GaussianBlur(a,(0,0),1.2)) if abs(cv2.contourArea(c.astype(np.float32)))>90]
    # romaji line: small shapes in the lower part
    B=[(c[:,0].min(),c[:,1].min(),c[:,0].max(),c[:,1].max()) for c in C]; big=[b for b in B if b[3]-b[1]>.3*hh]; yk=np.median([b[3] for b in big]); 
    K=[b for b in B if (b[1]+b[3])/2<yk-2 or b[3]<=yk+.06*hh]; Rm=[b for b in B if b not in K and b[1]>yk-.02*hh and b[3]-b[1]<.24*hh]
    ctr=[20+c*1430 for c in LAY[kind]]; half=.115*1430 if kind in('3','2') else .096*1430; out=[]
    for c in ctr:
        s=[b for b in K if abs((b[0]+b[2])/2-c)<half and b[2]-b[0]<.17*1430]
        s=np.array(s); out.append(None if not len(s) else [(s[:,0].min()-20)/1430,(s[:,1].min()-20)/hh,(s[:,2].max()-20)/1430,(s[:,3].max()-20)/hh])
    rm=None
    if Rm: s=np.array(Rm); rm=[(s[:,0].min()-20)/1430,(s[:,1].min()-20)/hh,(s[:,2].max()-20)/1430,(s[:,3].max()-20)/hh]
    return out,rm
if __name__=='__main__':
    f=lambda b:'-' if b is None else '[%.3f %.3f %.3f %.3f c%.3f w%.3f h%.3f]'%(*b,(b[0]+b[2])/2,b[2]-b[0],b[3]-b[1])
    for t,g in (('大型',G),('細長',Gn)):
        for k,L in g.items():
            for n in L:
                o,rm=boxes(n,k); print(t,k,n); print('    ','  '.join(f(b) for b in o)); print('     romaji',f(rm))
