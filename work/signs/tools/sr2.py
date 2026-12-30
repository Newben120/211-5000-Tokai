import json,numpy as np,cv2
import srv; from src_glyphs import table,flat
G=table(); a,im,H=srv.ink('sr-kameyama'); a=a.astype(np.float32); a[:, :20+int(.07*1430)]=0; a[:, 20+int(.402*1430):]=0
X0,X1,Y0,Y1=20+int(.06*1430),20+int(.405*1430),20+int(.2*H),20+int(.78*H); q=cv2.resize(a[Y0:Y1,X0:X1],None,fx=.5,fy=.5,interpolation=cv2.INTER_AREA)
b=np.array([[.094,.175],[.161,.245],[.238,.325],[.31,.387]])*1430+20-X0; b=np.c_[b[:,0],np.full(4,.268*H+20-Y0),b[:,1],np.full(4,.712*H+20-Y0),np.full(4,22.)]/2
def pts(o,k): p=np.array([p[:2] for p in flat(o)])/1000; u=p[:,0]+0; x=k[0]+(k[2]-k[0]-k[4])*p[:,0]+k[4]*(1-p[:,1]); return np.c_[x,k[1]+(k[3]-k[1])*p[:,1]]
def f(b,ss=4):
    m=np.zeros((q.shape[0]*ss,q.shape[1]*ss),np.uint8)
    for c,k in zip('区間快速',b):
        for sh in G[c][1]: t=np.zeros_like(m); cv2.fillPoly(t,[(pts(o,k)*ss*16).astype(np.int32).reshape(-1,1,2) for o in sh],255,cv2.LINE_8,4); m=np.maximum(m,t)
    m=cv2.resize(m,(q.shape[1],q.shape[0]),interpolation=cv2.INTER_AREA).astype(np.float32)/255
    return float(((cv2.GaussianBlur(m,(0,0),1.2)-q)**2).sum())
v=f(b); st=4.
while st>.1:
    ok=False
    for i in list(range(4))+[slice(None)]:
        for T in ([1,0,1,0,0],[1,0,0,0,0],[0,0,1,0,0],[0,1,0,1,0],[0,1,0,0,0],[0,0,0,1,0],[0,0,0,0,1],[-1,0,0,0,1],[0,0,1,0,1]):
            if T[4] and not isinstance(i,slice): continue
            if (T[1] or T[3]) and not isinstance(i,slice): continue
            for s in (st,-st):
                c=b.copy(); c[i]=c[i]+np.array(T)*s; u=f(c)
                if u<v-1e-5: v,b,ok=u,c,True
    if not ok: st/=2
k=b*2; r=[[float((p[0]+X0-20)/1430),float((p[1]+Y0-20)/H),float((p[2]+X0-20)/1430),float((p[3]+Y0-20)/H),float(p[4]/1430)] for p in k]; print('err %.3f'%(v/q.sum())); [print(c,np.round(p,3)) for c,p in zip('区間快速',r)]; json.dump(r,open('v_sr.json','w'))
z=np.ascontiguousarray(im.astype(np.uint8))
for ch,p in zip('区間快速',k):
    for sh in G[ch][1]:
        for o in sh: cv2.polylines(z,[((pts(o,p)+[X0,Y0])*16).astype(np.int32).reshape(-1,1,2)],True,(0,0,255),1,cv2.LINE_AA,4)
cv2.imwrite('srv3.png',cv2.resize(z[:,:680],None,fx=1.6,fy=1.6,interpolation=cv2.INTER_CUBIC))
