# Trace the letters of the front film. Film unit: 1600 = position marks to right frame.
import sys, json, numpy as np, cv2
from vec import *
R='../rev/r%s.png'
def ink(k):
    im=cv2.imread(R%k)[:,:,::-1].astype(np.float32); r=im[...,0]
    if k in '23':
        a=np.minimum(r,im[...,2] if k=='3' else r); lo=np.percentile(a[250:650,200:1500],20); return np.clip((a-60-0)/(235-60),0,1)
    s=cv2.dilate(r,np.ones((61,61))); s=cv2.GaussianBlur(s,(0,0),20); d=30.; return np.clip((s-r)/(s-d),0,1)
BOX={'5':(180,170,1540,790),'6':(180,140,1560,760),'7':(180,110,1420,740),'4':(150,190,1560,740),'2':(280,240,1470,640),'3':(150,200,1560,700)}
if __name__=='__main__':
    out={}
    for k in sys.argv[1:]:
        a=ink(k); x0,y0,x1,y1=BOX[k]; a=a[y0:y1,x0:x1]; C=contours(a,1,.8); L=[]
        for P in C:
            if abs(cv2.contourArea(P.astype(np.float32)))<150: continue
            if P[:,0].min()<3 or P[:,1].min()<3 or P[:,0].max()>x1-x0-4 or P[:,1].max()>y1-y0-4: continue
            V=simplify(P,2.6,17,2.6)
            if V: L.append([(round(x+x0,1),round(y+y0,1),s) for x,y,s in V])
        out[k]=L; im=cv2.imread(R%k); im=cv2.resize(im,None,fx=1.2,fy=1.2)
        for V in L:
            q=(np.array([v[:2] for v in V])*1.2*16).astype(np.int32); cv2.polylines(im,[q.reshape(-1,1,2)],True,(0,0,255),1,cv2.LINE_AA,4)
            for v in V: cv2.circle(im,(int(v[0]*1.2),int(v[1]*1.2)),3,(0,255,0) if v[2] else (0,200,255),-1)
        cv2.imwrite(f't{k}.png',im)
    json.dump(out,open('front.json','w'))
