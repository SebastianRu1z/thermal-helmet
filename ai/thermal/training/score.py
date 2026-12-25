"""Same score for every finder: % of people found, and false boxes per 100 pictures. A hit = box overlap of at least 0.4."""
import cv2,glob,os,sys,json,numpy as np,time
D='/home/claude/thermal_ai/data'; SETS=os.environ.get('SETS','tc_street,tc_park,tc_indoor,tc_sim,tc_hot,tc_out,tc_sun,tc_hand').split(',')     # tc_ = redone to look like the TC001
def iou(a,b):
    i=max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1])); return i/((a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-i+1e-9)
def inside(a,b): return max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]))/((a[2]-a[0])*(a[3]-a[1])+1e-9)
def load(s):
    o=[]
    for f in sorted(glob.glob(f'{D}/images/{s}/*.png')):
        b=[[float(v) for v in l.split()[1:]] for l in open(f.replace('/images/','/labels/')[:-4]+'.txt') if l.strip()]
        ig=f.replace('/images/','/ignore/')[:-4]+'.txt'
        o.append((f,[(x-w/2,y-h/2,x+w/2,y+h/2) for x,y,w,h in b],[[float(v) for v in l.split()] for l in open(ig) if l.strip()] if os.path.exists(ig) else []))
    return o
def grade(items,preds,cut):
    hit=tot=fa=air=0
    for (f,gt,ig),pr in zip(items,preds):
        used=set(); tot+=len(gt)
        for b,c in sorted([p for p in pr if p[1]>=cut],key=lambda p:-p[1]):
            k=max([(iou(b,g),i) for i,g in enumerate(gt) if i not in used]+[(0,-1)])
            if k[0]>=.4: used.add(k[1]); hit+=1
            elif any(inside(b,g)>.5 for g in ig): pass
            else:
                fa+=1
                if not any(inside(b,g)>.25 for g in gt+ig): air+=1      # nobody there at all
    return dict(people=tot,found=round(100*hit/max(tot,1),1),false_per_100=round(100*fa/len(items),1),on_nothing_per_100=round(100*air/len(items),1),pictures=len(items))
def ai(path,size):
    from ultralytics import YOLO
    m=YOLO(path,task='detect')
    def run(fs):
        o=[]
        for i in range(0,len(fs),16):
            for r in m.predict(fs[i:i+16],imgsz=size,conf=.05,iou=.6,classes=[0],verbose=False): o.append([(b,c) for b,c in zip(r.boxes.xyxyn.tolist(),r.boxes.conf.tolist())])
        return o
    return run
def warm(fs):
    """No AI: box every warm patch of a person-like size and shape."""
    o=[]
    for f in fs:
        g=cv2.GaussianBlur(cv2.imread(f,0),(0,0),1); t,_=cv2.threshold(g,0,255,cv2.THRESH_BINARY+cv2.THRESH_OTSU); t=max(t,float(np.median(g))+25)
        n,_,s,_=cv2.connectedComponentsWithStats(cv2.morphologyEx((g>t).astype(np.uint8),cv2.MORPH_CLOSE,np.ones((5,3),np.uint8)))
        o.append([((x/256,y/192,(x+w)/256,(y+h)/192),1.) for x,y,w,h,a in s[1:] if h>=9 and a>25 and .2<w/h<4 and w*h<.6*256*192])
    return o
def report(name,run,cuts=(.25,.35,.5)):
    out={}
    for s in SETS:
        it=load(s); pr=run([i[0] for i in it])
        for c in cuts: out[f'{s}@{c}']=grade(it,pr,c)
    for c in cuts: print(f'{name:28s} cutoff {c:<5}', '  '.join(f"{s.split('_')[1]} {out[f'{s}@{c}']['found']:.0f}% ({out[f'{s}@{c}']['false_per_100']:.0f} false, {out[f'{s}@{c}']['on_nothing_per_100']:.0f} on nothing)" for s in SETS),flush=True)
    return out
if __name__=='__main__':
    p='/home/claude/thermal_ai/rounds/scores_tc.json'; S=json.load(open(p)) if os.path.exists(p) else {}
    if sys.argv[1]=='start':
        S['warm patches, no AI']=report('warm patches, no AI',warm); S['old infrared AI, 320']=report('old infrared AI, 320',ai('/home/claude/person_finder/night_people.pt',320))
    else: S[sys.argv[1]]=report(sys.argv[1],ai(sys.argv[2],int(sys.argv[3])))
    json.dump(S,open(p,'w'),indent=1)
