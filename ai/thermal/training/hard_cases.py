"""Round 8+: harder versions of the REAL training pictures. Never touches the held-out clips.
 blend  - people faded toward the temperature of what's around them (hot sunny day), sometimes slightly cooler than it
 flip   - whole picture reversed: ground hotter than people
 far    - the picture shrunk so people are 10-30 m away, with a surrounding from an empty scene"""
import glob,os,random,sys,cv2,numpy as np
sys.path.insert(0,'/home/claude/thermal_ai/code'); from tc001_look import tc001,boxes,D
seed=int(sys.argv[1]); tag=sys.argv[2]; rnd=random.Random(seed); np.random.seed(seed); W,H=256,192; dst='hard_'+tag
for k in('images','labels'): os.makedirs(f'{D}/{k}/{dst}',exist_ok=True)
base=[f for f in glob.glob(D+'/images/train_out/*.png')+glob.glob(D+'/images/train/kaist*.png')+glob.glob(D+'/images/train/seek*.png')]; base.sort()
withp=[f for f in base if boxes(f)]; empty=[f for f in base if not boxes(f)]; n={}
def put(kind,f,g,b):
    u=f'{kind}_{n.get(kind,0)}_'+os.path.basename(f)[:-4]; n[kind]=n.get(kind,0)+1; g=np.clip(g,0,255).astype(np.uint8)
    b=[q for q in b if q[3]*H>=7 and q[2]*W>=3]; cv2.imwrite(f'{D}/images/{dst}/{u}.png',tc001(g,b,rnd,.08)); open(f'{D}/labels/{dst}/{u}.txt','w').write('\n'.join('0 %.5f %.5f %.5f %.5f'%tuple(q) for q in b))
def blend(g,b):
    f=g.astype(np.float32)
    for x,y,w,h in b:
        x1,x2,y1,y2=int((x-w/2)*W),int((x+w/2)*W)+1,int((y-h/2)*H),int((y+h/2)*H)+1; x1,y1=max(x1,0),max(y1,0); p=f[y1:y2,x1:x2]
        if p.size<30: continue
        m=max(4,int(w*W*.5)); ring=f[max(0,y1-m//2):y2+m//2,max(0,x1-m):x2+m]; bg=float(np.median(ring)); hot=np.clip((p-bg)/max(float(np.percentile(p,90))-bg,8),0,1)   # only what stands out from the ground
        keep=rnd.uniform(-.35,.45); p[:]=p-hot*(p-bg)*(1-keep)
    return f
def far(g,b):
    z=rnd.uniform(1.4,2.6); w,h=int(W/z),int(H/z); e=cv2.imread(rnd.choice(empty),0).astype(np.float32); s=cv2.resize(g,(w,h),interpolation=cv2.INTER_AREA).astype(np.float32)
    x,y=rnd.randint(0,W-w),rnd.randint(int((H-h)*.25),H-h); e=(e-e.mean())*rnd.uniform(.5,1)+float(np.median(s)); a=np.zeros((H,W),np.float32); a[y+3:y+h-3,x+3:x+w-3]=1; a=cv2.GaussianBlur(a,(0,0),2.5)[...]
    full=e.copy(); full[y:y+h,x:x+w]=s
    return full*a+e*(1-a),[((q[0]*w+x)/W,(q[1]*h+y)/H,q[2]*w/W,q[3]*h/H) for q in b]
sunny=[f for f in withp if 'camel' in f or 'kaist' in f]
for f in rnd.sample(withp,1700)+rnd.sample(sunny,min(500,len(sunny))): put('blend',f,blend(cv2.imread(f,0),boxes(f)),boxes(f))
for f in rnd.sample(base,600): put('flip',f,255-cv2.imread(f,0),boxes(f))
for f in rnd.sample([f for f in withp if max(q[3] for q in boxes(f))>.2],1300): put('far',f,*far(cv2.imread(f,0),boxes(f)))
for f in [f for f in base if '/camel' in f]: put('sun',f,cv2.imread(f,0),boxes(f))
print(n)
rest=rnd.sample(sorted(glob.glob(D+'/images/train_out/*.png')),3200)+[f'{D}/images/train_tc_{rnd.choice("ab")}/{os.path.basename(f)}' for f in rnd.sample(sorted(glob.glob(D+'/images/train/*.png')),1500)]
open(f'{D}/list_{tag}.txt','w').write('\n'.join(sorted(glob.glob(f'{D}/images/{dst}/*.png'))+rest))
open(f'/home/claude/thermal_ai/tc_{tag}.yaml','w').write(f'path: {D}\ntrain: list_{tag}.txt\nval: images/tc_park\nnames: {{0: person}}\n')
