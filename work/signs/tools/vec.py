# Outline of printed characters from a photo: sub-pixel contour -> straight edges and smooth curves -> clean polygon.
import numpy as np, cv2
from contourpy import contour_generator
from shapely.geometry import Polygon
from shapely.ops import unary_union
def contours(ink, up=1, sm=0.0):
    a=ink.astype(np.float32)
    if up>1: a=cv2.resize(a,None,fx=up,fy=up,interpolation=cv2.INTER_CUBIC)
    if sm: a=cv2.GaussianBlur(a,(0,0),sm)
    a=np.pad(a,3); L=contour_generator(z=a).lines(.5); return [(l-3+.5)/up-.0 for l in L if len(l)>8]
def resample(P,s=1.):
    P=P[:-1] if np.allclose(P[0],P[-1]) else P; Q=np.vstack([P,P[:1]]); d=np.r_[0,np.cumsum(np.hypot(*np.diff(Q,axis=0).T))]; n=max(int(d[-1]/s),8); t=np.linspace(0,d[-1],n,endpoint=False)
    return np.c_[np.interp(t,d,Q[:,0]),np.interp(t,d,Q[:,1])]
def simplify(P,eps,Lmin,snap=3.0):
    """P: closed contour. Returns vertices [(x,y,smooth)]. eps: tolerance, Lmin: shortest straight edge (same unit)."""
    P=resample(P,eps/3); c=cv2.approxPolyDP((P*64).astype(np.int32).reshape(-1,1,2),eps*64,True).reshape(-1,2)/64.
    idx=[int(np.argmin(((P-q)**2).sum(1))) for q in c]; idx=sorted(set(idx)); n=len(P); m=len(idx)
    if m<3: return None
    E=[]
    for k in range(m):
        i,j=idx[k],idx[(k+1)%m]; j=j if j>i else j+n; S=P[np.arange(i,j+1)%n]; L=np.hypot(*(S[-1]-S[0]))
        t=S[max(1,int(len(S)*.18)):max(3,int(len(S)*.82)+1)] if L>Lmin else S
        ctr=t.mean(0); u=np.linalg.svd(t-ctr)[2][0]; u=u if u@(S[-1]-S[0])>0 else -u
        a=np.degrees(np.arctan2(u[1],u[0])); r=round(a/90)*90
        if L>Lmin and abs(a-r)<snap: u=np.array([np.cos(np.radians(r)),np.sin(np.radians(r))])
        E.append([L,ctr,u,S[0],S[-1]])
    # short edges between two long ones are rounded corners: drop them and let the neighbours meet
    out=[]; keep=[e[0]>Lmin for e in E]; k=0; V=[]
    def meet(a,b):
        A=np.array([a[2],-b[2]]).T
        if abs(np.linalg.det(A))<.17: return None
        t=np.linalg.solve(A,b[1]-a[1]); return a[1]+t[0]*a[2]
    for k in range(m):
        a=E[k]; nx=(k+1)%m; b=E[nx]
        if keep[k] and keep[nx]:
            q=meet(a,b); V.append((*(q if q is not None and np.hypot(*(q-a[4]))<4*eps+Lmin*.6 else a[4]),0))
        elif keep[k] and not keep[nx]:
            # run of short edges up to the next long one
            j=nx; run=[]
            while not keep[j] and len(run)<m: run.append(j); j=(j+1)%m
            c=E[j]; q=meet(a,c); chord=sum(E[r][0] for r in run)
            if q is not None and chord<Lmin*1.15 and np.hypot(*(q-E[run[0]][3]))<Lmin*1.2: V.append((*q,0))
            else:
                V.append((*E[run[0]][3],1))
                for r in run[:-1]: V.append((*E[r][4],1))
                V.append((*E[run[-1]][4],1))
    if not any(keep): V=[(*e[3],1) for e in E]
    return V
