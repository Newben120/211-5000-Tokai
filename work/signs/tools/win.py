# Outer edge (black rim against steel), film edge, corner radius and band distances of the side signs, in px of the 480 px photos.
import sys, numpy as np, cv2
from side import load, window
def edge(p,i0,i1,sgn):
    """sub-pixel position of the strongest step between i0 and i1"""
    q=np.interp(np.arange(i0,i1,.1),np.arange(len(p)),p); q=np.convolve(np.pad(q,8,'edge'),np.ones(17)/17,'valid'); d=np.diff(q)*sgn; return i0+.1*(d.argmax()+.5)
rows=[]
for n in sys.argv[1:]:
    im,b=window(n); g=im.mean(2); r,th,x,y,w,h=b; x,y,w,h=map(int,(x,y,w,h))
    T=[];B=[];ti=[];bi=[]
    for c in range(x+int(w*.25),x+int(w*.75),4):
        p=g[:,c-2:c+3].mean(1)
        T.append((c,edge(p,y-14,y-1,-1))); B.append((c,edge(p,y+h+1,y+h+14,1))); ti.append(edge(p,y-4,y+5,1)); bi.append(edge(p,y+h-5,y+h+4,-1))
    T,B=np.array(T),np.array(B); ft=np.polyfit(T[:,0],T[:,1],1); fb=np.polyfit(B[:,0],B[:,1],1); cy=slice(int(y+h*.4),int(y+h*.6)); p=g[cy].mean(0)
    l=edge(p,max(x-14,0),x-1,-1); rr=edge(p,x+w+1,min(x+w+14,479),1); li=edge(p,x-4,x+6,1); ri=edge(p,x+w-6,x+w+4,-1); m=x+w/2
    H=np.median(B[:,1]-T[:,1]); W=rr-l; hi=np.median(np.array(bi)-np.array(ti)); wi=ri-li
    rows.append((n,W/H,wi/hi)); print('%-16s outer %.1f x %.1f = %.2f  film %.1f x %.1f = %.2f  rim L %.1f R %.1f T %.1f B %.1f  tilt %.2f %.2f deg'%(n,W,H,W/H,wi,hi,wi/hi,li-l,rr-ri,np.median(np.array(ti)-T[:,1]),np.median(B[:,1]-np.array(bi)),np.degrees(ft[0]),np.degrees(fb[0])))
