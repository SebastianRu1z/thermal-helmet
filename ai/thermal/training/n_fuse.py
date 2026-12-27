"""Label check, step 2: where the looks agree against the label."""
import json,os,sys,collections,random,cv2,numpy as np; sys.path.insert(0,'/home/claude/thermal_ai/code'); from score import iou,inside
T='/home/claude/thermal_ai'
def labels(f):
    b=[[float(v) for v in l.split()[1:]] for l in open(f.replace('/images/','/labels/')[:-4]+'.txt') if l.strip()]
    return [(x-w/2,y-h/2,x+w/2,y+h/2) for x,y,w,h in b]
def fuse(v):
    """groups boxes of the five looks; returns [box, mean sureness (0 where a look missed it), looks that saw it, best]"""
    D=sorted([(c,k,b) for k,q in enumerate(v) for *b,c in q],reverse=True); G=[]
    for c,k,b in D:
        g=max(G,key=lambda g:iou(g[0][2],b),default=None)
        if g and iou(g[0][2],b)>.5:
            if k not in[x[1] for x in g]: g.append((c,k,b))
        else: G.append([(c,k,b)])
    return [(tuple(np.average([x[2] for x in g],0,[x[0] for x in g])),sum(x[0] for x in g)/len(v),len(g),{x[1]:x[0] for x in g}) for g in G]
def src(f): return os.path.basename(f).split('_')[0]
def check(r):
    gt=labels(r['f']); G=fuse(r['v']); new=[]; bad=[]
    for b,m,n,w in G:
        if (b[3]-b[1])*192<7: continue
        if max([iou(b,g) for g in gt]+[0])<.3 and max([max(inside(b,g),inside(g,b)) for g in gt]+[0])<.6: new.append((b,m,n,w))
    for i,g in enumerate(gt):
        s=max([m for b,m,n,w in G if iou(b,g)>.3]+[0]); 
        if (g[3]-g[1])*192>=7: bad.append((g,s))
    return gt,new,bad
def sheet(items,out,cols=6,rows=5,z=2.2):
    """items: (file, box, text, others). A close-up around the box in question."""
    t=[]
    for f,b,txt,gt in items[:cols*rows]:
        g=cv2.imread(f,0); h,w=g.shape; a,c=np.percentile(g,[.5,99.7]); g=np.clip((g.astype(np.float32)-a)*255/max(c-a,1),0,255).astype(np.uint8); g=cv2.cvtColor(g,cv2.COLOR_GRAY2BGR)
        s=max((b[3]-b[1])*h*z*1.33,(b[2]-b[0])*w*z,w*.3); s=min(s,w,h*1.33); cx,cy=(b[0]+b[2])/2*w,(b[1]+b[3])/2*h; x0=int(min(max(cx-s/2,0),w-s)); y0=int(min(max(cy-s*.375,0),max(h-s*.75,0))); k=320/s
        c=cv2.resize(g[y0:y0+int(s*.75),x0:x0+int(s)],(320,240),interpolation=cv2.INTER_CUBIC)
        for q,col in[(q,(0,200,0)) for q in gt]+[(b,(0,0,255))]: cv2.rectangle(c,(int((q[0]*w-x0)*k),int((q[1]*h-y0)*k)),(int((q[2]*w-x0)*k),int((q[3]*h-y0)*k)),col,1)
        cv2.putText(c,txt,(4,234),0,.45,(0,255,255),1); t.append(c)
    while len(t)%cols: t.append(np.zeros((240,320,3),np.uint8))
    cv2.imwrite(out,np.vstack([np.hstack(t[i:i+cols]) for i in range(0,len(t),cols)]),[1,85])
if __name__=='__main__':
    R=[json.loads(l) for l in open(T+'/rounds/n_teach.jsonl')]; C=collections.defaultdict(lambda:[0]*7); N=[];B=[]
    for r in R:
        gt,new,bad=check(r); s=src(r['f']); c=C[s]; c[0]+=1; c[1]+=len(bad)
        for b,m,n,w in new:
            for k,t in enumerate((.25,.4,.55)): c[2+k]+=m>=t
            if m>=.2: N.append((r['f'],b,f"{s} {os.path.basename(r['f'])[-14:-4]} {m:.2f} n{n}",gt,m))
        for g,q in bad:
            c[5]+=q<.05; c[6]+=q<.15
            if q<.08: B.append((r['f'],g,f"{s} {os.path.basename(r['f'])[-14:-4]} {q:.2f}",gt,q))
    print('source: pictures labels new>=.25 .4 .55 | labels hardly seen <.05 <.15')
    for k,v in C.items(): print(k,v)
    random.seed(1); random.shuffle(N); random.shuffle(B)
    for k,(lo,hi) in enumerate(((.2,.35),(.35,.5),(.5,1))): sheet([x[:4] for x in N if lo<=x[4]<hi],f'/tmp/new{k}.jpg')
    sheet([x[:4] for x in B],'/tmp/bad.jpg'); json.dump([x for x in N],open('/tmp/N.json','w')); json.dump(B,open('/tmp/B.json','w'))
