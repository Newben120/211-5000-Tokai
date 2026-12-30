import json,glob,numpy as np
from scipy.optimize import least_squares
from lay import start
rows=[]; bad={('nis-n',),('nis',)}
for f in sorted(glob.glob('l_*.json')):
    n=f[2:-5]; nar=n.endswith('-n') or n=='sr-kameyama'
    if n.startswith('nis') or n.startswith('k-'): continue
    L=json.load(open(f)); rap=n.startswith(('r-','sr-')); mode=('n' if nar else 'l')+('r' if rap else 'a')+str(len(L))
    for i,(c,b,e) in enumerate(L):
        if e>.2: continue
        if n=='nakatsugawa': b=[(b[0]-.013)/.954,b[1],(b[2]-.013)/.954,b[3]]
        rows.append((n,mode,i,c,b,1/(1+e/.04)))
C=sorted({r[3] for r in rows}); M=sorted({r[1] for r in rows}); N=sorted({r[0] for r in rows}); X=sorted({(r[1],r[2]) for r in rows})
ic={c:k for k,c in enumerate(C)}; im={m:k for k,m in enumerate(M)}; iN={n:k for k,n in enumerate(N)}; ix={x:k for k,x in enumerate(X)}; nc,nm,nn,nx=len(C),len(M),len(N),len(X)
def un(p): i=0; ew=p[:nc]; eh=p[nc:2*nc]; ox=p[2*nc:3*nc]; oy=p[3*nc:4*nc]; i=4*nc; W=p[i:i+nm]; H=p[i+nm:i+2*nm]; i+=2*nm; dy=p[i:i+nn]; dx=p[i+nn:i+2*nn]; i+=2*nn; cx=p[i:i+nx]; return ew,eh,ox,oy,W,H,dy,dx,cx
def res(p):
    ew,eh,ox,oy,W,H,dy,dx,cx=un(p); r=[]
    for n,m,i,c,b,w in rows:
        k=ic[c]; q=im[m]; w_=ew[k]*W[q]; h=eh[k]*H[q]; x=cx[ix[(m,i)]]+dx[iN[n]]+ox[k]*W[q]; y=dy[iN[n]]+oy[k]*H[q]
        r+= [w*(x-w_/2-b[0]),w*(x+w_/2-b[2]),w*(y-h/2-b[1])*.5,w*(y+h/2-b[3])*.5]
    r+=list(.02*ox)+list(.01*oy)+list(.25*dx)+[(ew[ic['蔵']]-1),(eh[ic['蔵']]-1)]
    return np.array(r)
p0=np.r_[np.ones(2*nc),np.zeros(2*nc),np.full(nm,.17),np.full(nm,.52),np.full(nn,.42),np.zeros(nn),[{'0':.2,'1':.5,'2':.8}[str(i)] for m,i in X]]
s=least_squares(res,p0); ew,eh,ox,oy,W,H,dy,dx,cx=un(s.x); print('rms',np.sqrt(np.mean(s.fun**2)))
for c in C: k=ic[c]; print(c,'w %.3f h %.3f ox %+.3f oy %+.3f'%(ew[k],eh[k],ox[k],oy[k]))
for m in M: print(m,'W %.4f H %.4f'%(W[im[m]],H[im[m]]),' '.join('%.4f'%cx[ix[(m,i)]] for i in range(3) if (m,i) in ix))
for n in N: print(n,'dy %.3f dx %+.3f'%(dy[iN[n]],dx[iN[n]]), 'base-dy', end=' '); 
print()
for n in N:
    try: w=json.load(open(f'w_{n}.json')); print(n,'dy %.3f base %.3f diff %.3f cap %.3f err %.2f'%(dy[iN[n]],w['base'],w['base']-dy[iN[n]],w['cap'],w['err']))
    except FileNotFoundError: pass
json.dump(dict(em={c:[round(float(v[ic[c]]),4) for v in (ew,eh,ox,oy)] for c in C},W={m:[float(W[im[m]]),float(H[im[m]])] for m in M},cx={m:[float(cx[ix[(m,i)]]) for i in range(3) if (m,i) in ix] for m in M}),open('solve.json','w'),ensure_ascii=False)
