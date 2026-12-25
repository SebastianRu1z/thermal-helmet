"""Remakes the pictures the way the Topdon TC001 would output them. Numbers measured from a real raw TC001 frame:
noise 0.08 C, almost no stripes, edges about 1 pixel soft in the temperature half; the camera's own picture half is sharpened, with dark halos."""
import cv2,glob,os,random,sys,numpy as np
sys.path.insert(0,'/home/claude/ghpack/thermal-helmet/ai/thermal'); from thermal_view import to_grey
D='/home/claude/thermal_ai/data'; cv2.setNumThreads(1)
def boxes(f): return [[float(v) for v in l.split()[1:]] for l in open(f.replace('/images/','/labels/')[:-4]+'.txt') if l.strip()]
def tc001(g,bs,rnd,hot=.2):
    H,W=g.shape; f=g.astype(np.float32); span=rnd.uniform(6,28)                       # degrees between the coldest and hottest thing
    if bs:
        x,y,w,h=max(bs,key=lambda b:b[2]*b[3]); q=f[max(0,int((y-h/4)*H)):int((y+h/4)*H)+1,max(0,int((x-w/5)*W)):int((x+w/5)*W)+1]; ref=float(np.median(q)); at=rnd.uniform(26,33)
    else: ref=float(np.median(f)); at=rnd.uniform(-5,32)
    t=(f-ref)/255*span+at
    if rnd.random()<hot:                                                             # engine, lamp or fire: far hotter than people
        r=int(rnd.uniform(3,12)); c=(rnd.randrange(W),rnd.randrange(H)); m=np.zeros((H,W),np.uint8); cv2.ellipse(m,c,(r,max(2,int(r*rnd.uniform(.4,1)))),rnd.randrange(180),0,360,1,-1)
        if not any(abs(c[0]/W-b[0])<b[2]/2+r/W and abs(c[1]/H-b[1])<b[3]/2+r/H for b in bs): t[m>0]=rnd.uniform(60,180)
    t=cv2.GaussianBlur(t,(0,0),rnd.uniform(.45,.95)); R=np.random
    t+=R.randn(H,W).astype(np.float32)*rnd.uniform(.06,.12)+R.randn(1,W).astype(np.float32)*.015
    t=np.round(t*16)/16
    if rnd.random()<.88: return to_grey(t,4.,real=True)
    y=(t-t.min())/max(float(np.percentile(t,99.8)-t.min()),4)                         # the camera's own sharpened picture
    y=y+(y-cv2.GaussianBlur(y,(0,0),1.3))*rnd.uniform(.8,1.8); y=np.clip(y,0,1)**rnd.uniform(.9,1.25)*225+12
    return to_grey(y.astype(np.float32))
def run(src,dst,seed,keep=1.):
    rnd=random.Random(seed); np.random.seed(seed); os.makedirs(f'{D}/images/{dst}',exist_ok=True); os.makedirs(f'{D}/labels/{dst}',exist_ok=True); n=0
    for f in sorted(glob.glob(f'{D}/images/{src}/*.png')):
        if rnd.random()>keep: continue
        b=boxes(f); u=os.path.basename(f)[:-4]; cv2.imwrite(f'{D}/images/{dst}/{u}.png',tc001(cv2.imread(f,0),b,rnd)); open(f'{D}/labels/{dst}/{u}.txt','w').write(open(f'{D}/labels/{src}/{u}.txt').read()); n+=1
        ig=f'{D}/ignore/{src}/{u}.txt'
        if os.path.exists(ig): os.makedirs(f'{D}/ignore/{dst}',exist_ok=True); open(f'{D}/ignore/{dst}/{u}.txt','w').write(open(ig).read())
    print(dst,n,flush=True)
if __name__=='__main__':
    for i,s in enumerate(('street','park','indoor','sim','hot')): run('test_'+s,'tc_'+s,100+i)
    run('train','train_tc_a',1); run('train','train_tc_b',2)                          # two different versions, one per round
    rnd=random.Random(5); old=sorted(glob.glob(D+'/images/train/*.png')); keep=rnd.sample(old,1200)
    for k in 'ab':
        open(f'{D}/list_{k}.txt','w').write('\n'.join(sorted(glob.glob(f'{D}/images/train_tc_{k}/*.png'))+keep))
        open(f'/home/claude/thermal_ai/tc_{k}.yaml','w').write(f'path: {D}\ntrain: list_{k}.txt\nval: images/tc_park\nnames: {{0: person}}\n')
