# Fit the clean outlines to every side sign photo; boxes as fractions of the window outline.
import sys,json,numpy as np,cv2
from ov import mask,fit
from meas import ink
NAME={'nagoya':'名古屋','kozoji':'高蔵寺','tajimi':'多治見','nakatsugawa':'中津川','tokishi':'土岐市','yokkaichi':'四日市','mizunami':'瑞浪','kuwana':'桑名','kameyama':'亀山','jinryo':'神領','nis':'回送','k-setoguchi':'高蔵寺瀬戸口'}
def start(n):
    b=n[:-2] if n.endswith('-n') else n; nar=n.endswith('-n') or n=='sr-kameyama'; b=b.split('-',1)[1] if b.startswith(('r-','sr-')) else b; t=NAME[b]; rap=n.startswith(('r-','sr-'))
    y=(.165,.67) if nar else (.165,.665)
    if n=='nis': return list(zip(t,((.12,.17,.33,.76),(.60,.17,.85,.76)))),nar
    if n=='nis-n': return list(zip(t,((.178,.37,.314,.84),(.685,.37,.843,.84)))),nar
    if b=='k-setoguchi':
        cx=(.138,.294,.448,.673,.777,.894) if not nar else (.139,.287,.433,.606,.718,.828); w=[.14,.149,.137,.106,.10,.088] if not nar else [.116,.120,.112,.089,.082,.071]; ys=(.13,.615,.21,.59) if not nar else (.095,.60,.17,.555)
        return [(c,(x-k/2,ys[2*(i>2)],x+k/2,ys[2*(i>2)+1])) for i,(c,x,k) in enumerate(zip(t,cx,w))],nar
    cx={(3,0):(.202,.5,.795),(2,0):(.265,.735) if not nar else (.243,.765),(3,1):(.486,.675,.86) if not nar else (.48,.668,.845),(2,1):(.52,.845) if not nar else (.517,.826)}[(len(t),int(rap))]
    w=.155 if not nar else .135; return [(c,(x-w/2,y[0],x+w/2,y[1])) for c,x in zip(t,cx)],nar
def run(n):
    a,im=ink(n); H,W=a.shape; hh=H-40; L,nar=start(n); out=[]
    for c,b in L:
        B=np.array([20+b[0]*1430,20+b[1]*hh,20+b[2]*1430,20+b[3]*hh]); wh=G[c][0]; 
        asp=1 if n.startswith(('k-','nis')) else {'川':.85,'日':.75,'戸':.9,'口':.75,'瀬':.9,'山':.92,'中':.88}.get(c,1); cx=(B[0]+B[2])/2; w=(B[2]-B[0])*asp; B[0],B[2]=cx-w/2,cx+w/2
        x0,x1=int(max(B[0]-28,22)),int(min(B[2]+28,W-22)); y0,y1=int(max(B[1]-22,26)),int(min(B[3]+22,H-26)); s=.5
        q=cv2.resize(np.clip(a[y0:y1,x0:x1],0,1).astype(np.float32),None,fx=s,fy=s,interpolation=cv2.INTER_AREA); b0=(B-[x0,y0,x0,y0])*s; best=None
        for dx in (-9,0,9):
            r,e=fit(c,q,b0+[dx,0,dx,0],1.2)
            if best is None or e<best[1]: best=(r,e)
        r,e=best; r=r/s+[x0,y0,x0,y0]; out.append((c,[float((r[0]-20)/1430),float((r[1]-20)/hh),float((r[2]-20)/1430),float((r[3]-20)/hh)],float(e)))
    return out
from src_glyphs import table
G=table()
if __name__=='__main__':
    for n in sys.argv[1:]:
        o=run(n); json.dump(o,open(f'l_{n}.json','w'),ensure_ascii=False); print(n,'  '.join('%s c%.3f w%.3f y%.3f-%.3f e%.2f'%(c,(b[0]+b[2])/2,b[2]-b[0],b[1],b[3],e) for c,b,e in o),flush=True)
