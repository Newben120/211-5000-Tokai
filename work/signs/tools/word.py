import sys,json,numpy as np,cv2
from src_latin import T,W,flat
from meas import ink
WORD={'nagoya':'Nagoya','kozoji':'Kōzōji','tajimi':'Tajimi','nakatsugawa':'Nakatsugawa','tokishi':'Tokishi','yokkaichi':'Yokkaichi','mizunami':'Mizunami','kuwana':'Kuwana','kameyama':'Kameyama','jinryo':'Jinryō','k-setoguchi':'Setoguchi'}
G0={'T':-60}
def mask(word,pen,s,sx,y0,shape,ss=4):
    m=np.zeros((shape[0]*ss,shape[1]*ss),np.uint8)
    for c,x in zip(word,pen):
        for sh in T[c]:
            t=np.zeros_like(m); cv2.fillPoly(t,[((np.array([p[:2] for p in flat(o,8)])/1000*[s*sx,s]+[x,y0])*ss*16).astype(np.int32).reshape(-1,1,2) for o in sh],255,cv2.LINE_8,4); m=np.maximum(m,t)
    return cv2.resize(m,(shape[1],shape[0]),interpolation=cv2.INTER_AREA).astype(np.float32)/255
def run(n,front=None):
    if front:
        import front as F; k,word,(x0,y0,x1,y1)=front; a=F.ink(k)[y0:y1,x0:x1]; a=cv2.resize(a,None,fx=.4,fy=.4,interpolation=cv2.INTER_AREA); ux=uy=1600*.4; off=(x0-50,y0); H=None
    else:
        b=n[:-2] if n.endswith('-n') else n; rap=b.startswith(('r-','sr-')); b=b.split('-',1)[1] if rap else b; word=WORD[b]; a,im=ink(n); H=a.shape[0]-40; nar=a.shape[0]<350
        cx=(.67 if rap else .5); hw=.03*len(word)+.03; x0,x1=int(20+(cx-hw)*1430),int(20+min(cx+hw,.97)*1430); y0,y1=20+int((.69 if nar else .70)*H),20+int((.95 if nar else .925)*H); a=np.clip(a[y0:y1,x0:x1],0,1); d=np.percentile(a,97); a=np.clip(a/max(d,.3),0,1)
    a=a.astype(np.float32); hy,wx=a.shape; bl=1.0 if front else 1.6
    f=lambda pen,s,sx,y: float(((cv2.GaussianBlur(mask(word,pen,s,sx,y,a.shape),(0,0),bl)-a)**2).sum())
    def pens(xc,s,sx,g=85):
        p=[0.]
        for i in range(1,len(word)): p.append(p[-1]+(W[word[i-1]]+g+G0.get(word[i-1],0)+(-60 if 'y' in word[i-1:i+1] or 'w' in word[i-1:i+1] else 0))/1000*s*sx)
        p=np.array(p); e=p[-1]+W[word[-1]]/1000*s*sx; return p+xc-e/2
    xs=np.where(a.max(0)>.5)[0]; best=None
    s0=(133*.4 if front else (.135*358 if a.shape[0]>70 else .16*238 ))
    for xc in np.arange(wx*.3,wx*.7,4):
        for s in s0*np.array([.85,.95,1.05]):
            for sx in (.9,1.0):
                for y in np.arange(1,hy-s*1.02,3):
                    v=f(pens(xc,s,sx),s,sx,y)
                    if best is None or v<best[0]: best=(v,xc,s,sx,y)
    v,xc,s,sx,y=best; pen=pens(xc,s,sx); st=2.
    while st>.12:
        ok=False
        def tr(p2,s2,x2,y2):
            global_v=f(p2,s2,x2,y2); return global_v
        cand=[]
        for d in (st,-st):
            cand+=[(pen+d,s,sx,y),(pen,s,sx,y+d),(pen,s+d*.5,sx,y),(pen,s+d*.5,sx,y-d*.5)]
            k=1+d/ (pen[-1]-pen[0]+1); c0=pen.mean(); cand.append((c0+(pen-c0)*k,s,sx*k,y)); cand.append((pen,s,sx*(1+d*.01),y))
            for i in range(len(pen)): q=pen.copy(); q[i]+=d; cand.append((q,s,sx,y))
            for i in range(1,len(pen)): q=pen.copy(); q[i:]+=d; cand.append((q,s,sx,y))
        for c in cand:
            u=f(*c)
            if u<v-1e-6: v=u; pen,s,sx,y=c; ok=True
        if not ok: st/=2
    gaps=[(pen[i+1]-pen[i])/(s*sx)*1000-W[word[i]] for i in range(len(word)-1)]
    if front: r=dict(cap=s/uy,base=(y+s)/uy+(y0-0)/1600,x0=(pen[0]/.4+x0-50)/1600,x1=((pen[-1]+W[word[-1]]/1000*s*sx)/.4+x0-50)/1600)
    else: r=dict(cap=s/H,base=(y+s+y0-20)/H,x0=(pen[0]+x0-20)/1430,x1=(pen[-1]+W[word[-1]]/1000*s*sx+x0-20)/1430)
    r.update(word=word,sx=sx,gaps=gaps,err=v/max(a.sum(),1)); c=np.ascontiguousarray((255-a*255).astype(np.uint8)); z=cv2.cvtColor(cv2.resize(c,None,fx=5,fy=5,interpolation=cv2.INTER_CUBIC),cv2.COLOR_GRAY2BGR)
    for ch,x in zip(word,pen):
        for sh in T[ch]:
            for o in sh: cv2.polylines(z,[((np.array([p[:2] for p in flat(o,8)])/1000*[s*sx,s]+[x,y])*5*16).astype(np.int32).reshape(-1,1,2)],True,(0,0,255),1,cv2.LINE_AA,4)
    cv2.imwrite(f'w_{n}.png',z); json.dump(r,open(f'w_{n}.json','w'),ensure_ascii=False,default=float); return r
FR={'f5':('5','Nagoya',(520,560,1200,775)),'f6':('6','Tajimi',(585,535,1140,755)),'f7':('7','Kameyama',(365,515,1350,735)),'f4':('4','Yakusa',(572,545,1140,700))}
if __name__=='__main__':
    for n in sys.argv[1:]:
        r=run(n,FR.get(n)); print(n,r['word'],'cap %.3f base %.3f x %.3f-%.3f c%.3f sx %.3f err %.2f'%(r['cap'],r['base'],r['x0'],r['x1'],(r['x0']+r['x1'])/2,r['sx'],r['err']),'gaps',[round(g) for g in r['gaps']],flush=True)
