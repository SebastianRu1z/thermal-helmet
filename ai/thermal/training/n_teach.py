"""Label check, step 1: four different looks (rounds 6,7,9; mirrored; enlarged) at every TRAINING picture. Held-out names are skipped.
Round 6 never trained on the outdoor pictures, so it can't have learned their label mistakes."""
import glob,os,json,sys,cv2,numpy as np,torch
torch.set_num_threads(2); from ultralytics import YOLO
T='/home/claude/thermal_ai'; O=T+'/rounds/n_teach.jsonl'; done={json.loads(l)['f'] for l in open(O)} if os.path.exists(O) else set()
fs=[]
for s in sorted(os.listdir(T+'/more')):
    held={l.strip().rsplit('.',1)[0] for l in open(f'{T}/more/{s}/test_names.txt') if l.strip()}
    fs+=[f for f in sorted(glob.glob(f'{T}/more/{s}/images/*.png')) if os.path.basename(f)[:-4] not in held]
fs+=[f for k in('kaist','flir','seek') for f in sorted(glob.glob(f'{T}/data/images/train/{k}_*.png'))]
fs=[f for f in fs if f not in done]; print(len(fs),flush=True)
M={n:YOLO(f'{T}/rounds/round{n}.pt') for n in(6,7,9)}
V=[(7,416,0),(6,416,1),(9,416,0),(7,672,1),(6,672,0)]
def st(g): g=g.astype(np.float32); a,b=np.percentile(g,[.5,99.7]); return cv2.cvtColor(np.clip((g-a)*255/max(b-a,1),0,255).astype(np.uint8),cv2.COLOR_GRAY2BGR)
out=open(O,'a')
for i in range(0,len(fs),8):
    b=[st(cv2.imread(f,0)) for f in fs[i:i+8]]; R=[[] for _ in b]
    for n,z,m in V:
        r=M[n].predict([x[:,::-1].copy() if m else x for x in b],imgsz=z,conf=.05,iou=.6,classes=[0],verbose=False)
        for j,q in enumerate(r): R[j].append([[round(v,4) for v in ((1-x[2],x[1],1-x[0],x[3]) if m else x)]+[round(c,3)] for x,c in zip(q.boxes.xyxyn.tolist(),q.boxes.conf.tolist())])
    for f,q in zip(fs[i:i+8],R): out.write(json.dumps(dict(f=f,v=q))+'\n')
    out.flush()
    if i%400==0: print(i,flush=True)
print('DONE',flush=True)
