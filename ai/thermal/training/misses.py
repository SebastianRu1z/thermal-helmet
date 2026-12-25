import sys,os,cv2,random,numpy as np; sys.path.insert(0,'/home/claude/thermal_ai/code'); import score as s
it=s.load('tc_out'); pr=s.ai(sys.argv[1],(320,416))([i[0] for i in it]); src=lambda f:os.path.basename(f).split('_')[0]; miss=[]
for k in sorted({src(i[0]) for i in it}):
    J=[j for j,i in enumerate(it) if src(i[0])==k]; print(k,[s.grade([it[j] for j in J],[pr[j] for j in J],c) for c in(.35,)],flush=True)
b={}
for (f,gt,ig),p in zip(it,pr):
    for g in gt:
        h=(g[3]-g[1])*192; ok=any(c>=.35 and s.iou(x,g)>=.4 for x,c in p); near=max([c for x,c in p if s.iou(x,g)>=.4]+[0]); r='<14px' if h<14 else '14-24' if h<24 else '24-48' if h<48 else '48+'
        a=b.setdefault(r,[0,0]); a[0]+=ok; a[1]+=1
        if not ok: miss.append((f,g,near,p))
print({k:(f'{100*v[0]/v[1]:.0f}%',v[1]) for k,v in b.items()})
random.seed(3); r=[]
for f,g,n,p in random.sample(miss,min(16,len(miss))):
    c=cv2.cvtColor(cv2.resize(cv2.imread(f,0),(512,384),interpolation=cv2.INTER_CUBIC),cv2.COLOR_GRAY2BGR)
    for q,col in [(g,(0,255,0))]+[(x,(0,0,255)) for x,cc in p if cc>=.35]: cv2.rectangle(c,(int(q[0]*512),int(q[1]*384)),(int(q[2]*512),int(q[3]*384)),col,1)
    cv2.putText(c,f'{src(f)} {n:.2f}',(4,376),0,.6,(0,255,255),1); r.append(c)
cv2.imwrite('/home/claude/thermal_ai/peek7.jpg',np.vstack([np.hstack(r[i:i+4]) for i in range(0,len(r)//4*4,4)]))
