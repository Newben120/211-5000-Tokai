# Straighten the side sign photos and measure the letters inside the window.
import sys, json, numpy as np, cv2
from vec import *
D='../research/new8/ji/jinryo-211-%s.jpg'
def load(n): return cv2.imread(D%n)[:,:,::-1].astype(np.float32)
def window(n):
    im=load(n); H,W=im.shape[:2]; g=im.mean(2)
    # bright film inside a dark rim: biggest bright blob in the middle band
    f=im[...,1]; t=np.percentile(f[int(H*.25):int(H*.75)],50); best=None
    for th in np.linspace(60,200,15):
        m=(im.max(2)>th).astype(np.uint8); m[:int(H*.18)]=0; m[int(H*.82):]=0; m[:, :3]=0; m[:,-3:]=0
        nl,lab,st,ce=cv2.connectedComponentsWithStats(m,connectivity=4)
        for i in range(1,nl):
            x,y,w,h,a=st[i]
            if w>230 and 40<h<125 and w<455 and 3.2<w/h<6.6 and abs(ce[i][1]-H/2)<60 and a>.5*w*h:
                r=(a/(w*h)); 
                if best is None or r>best[0]: best=(r,th,x,y,w,h)
    return im,best
if __name__=='__main__':
    for n in sys.argv[1:]: im,b=window(n); print(n,b and [round(float(v),2) for v in b])
