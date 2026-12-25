import numpy as np,cv2,sys
sys.path.insert(0,'/home/claude/ghpack/thermal-helmet/ai/thermal'); import thermal_view as v
f=np.fromfile('/home/claude/thermal_ai/raw/tc_Thermal-Camera-Redux/media/TC00120240122-131607.raw',np.uint8); print('header',f[:8].view('<u4'))
f=f[8:].reshape(384,256,2); t=v.split_raw(f); y=f[:192,:,0].astype(np.float32); print('temps',t.min(),t.max(),'uv',np.unique(f[:192,:,1]),'corr',np.corrcoef(t.ravel(),y.ravel())[0,1])
bg=t[5:60,5:45]; d=bg-cv2.GaussianBlur(bg,(0,0),4); print('flat noise C',d.std(),'col part',d.mean(0).std(),'neighbour corr',np.corrcoef(d[:,:-1].ravel(),d[:,1:].ravel())[0,1],np.corrcoef(d[:-1].ravel(),d[1:].ravel())[0,1])
for r in(90,100,110,120): print('edge temp',np.round(t[r,62:84],1)); print('edge luma',y[r,62:84].astype(int))
# sharpness: gaussian width that best explains each edge
from scipy.optimize import curve_fit; from scipy.special import erf
def E(x,a,b,c,s,k): return a+b*(1+erf((x-c)/(s*1.4142)))/2+k*(x-c)
for n,a in(('temp',t),('luma',y)):
    S=[]
    for r in range(80,130,3):
        w=a[r,58:92]; g=np.abs(np.diff(w)).argmax(); w=w[max(0,g-7):g+8]; x=np.arange(len(w))
        try: S.append(abs(curve_fit(E,x,w,[w[0],w[-1]-w[0],7,1,0])[0][3]))
        except Exception: pass
    print(n,'blur sigma px',np.round(np.percentile(S,[25,50,75]),2))
# unsharp settings that turn temp into the camera's own picture
o=np.argsort(t.ravel()); print('tone', [(round(float(np.percentile(t,q)),1),int(np.percentile(y,q))) for q in(1,10,25,50,75,90,99)])
