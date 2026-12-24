"""Builds the thermal training set: real thermal photos + simulated ones, all in the TC001's 256x192 shape.
Whole videos/sessions are kept out of training so the test is on scenes the AI never saw."""
import cv2, glob, json, os, random, re, sys, numpy as np
import xml.etree.ElementTree as ET
R='/home/claude/thermal_ai'; RAW=R+'/raw'; OUT=R+'/data'; VOC='/home/claude/person_finder/data/v12/VOCdevkit/VOC2012'
W,H=256,192
random.seed(7); np.random.seed(7); cv2.setNumThreads(2)
def stretch(g):
    g=g.astype(np.float32); lo,hi=np.percentile(g,[.5,99.7]); return np.clip((g-lo)*255/max(hi-lo,1),0,255).astype(np.uint8)
def save(split,name,g,boxes,minh=7):
    """boxes in 0..1 x1,y1,x2,y2"""
    os.makedirs(f'{OUT}/images/{split}',exist_ok=True); os.makedirs(f'{OUT}/labels/{split}',exist_ok=True)
    g=cv2.resize(g,(W,H),interpolation=cv2.INTER_AREA)
    cv2.imwrite(f'{OUT}/images/{split}/{name}.png',stretch(g)); L=[]
    for x1,y1,x2,y2 in boxes:
        x1,y1,x2,y2=[min(max(v,0),1) for v in(x1,y1,x2,y2)]
        if (y2-y1)*H<minh or (x2-x1)*W<3: continue
        L.append(f'0 {(x1+x2)/2:.5f} {(y1+y2)/2:.5f} {x2-x1:.5f} {y2-y1:.5f}')
    open(f'{OUT}/labels/{split}/{name}.txt','w').write('\n'.join(L)); return len(L)
def crop(g,boxes,x0,y0,x1,y1):
    h,w=g.shape; o=[]
    for a,b,c,d in boxes:
        A,B,C,D=max(a,x0),max(b,y0),min(c,x1),min(d,y1)
        if C>A and D>B and (C-A)*(D-B)>.35*(c-a)*(d-b): o.append(((A-x0)/(x1-x0),(B-y0)/(y1-y0),(C-x0)/(x1-x0),(D-y0)/(y1-y0)))
    return g[int(y0*h):int(y1*h),int(x0*w):int(x1*w)],o
def kaist():
    n={}
    for a in sorted(glob.glob(RAW+'/kaist/data/annotations/*/*/visible/*.txt')):
        s,v,_,f=a.split('/')[-4:]; im=f'{RAW}/kaist/data/images/{s}/{v}/lwir/{f[:-4]}.jpg'
        if not os.path.exists(im): continue
        g=cv2.imread(im,0); bs=[]; unsure=False
        for l in open(a):
            if l[0]=='%': continue
            p=l.split(); k=p[0]; x,y,w,h=map(float,p[1:5])
            if k!='person': unsure=True
            bs.append((x/640,y/512,(x+w)/640,(y+h)/512))
        test=v=='V002'; sp='test_street' if test else 'train'
        if test and unsure: continue            # only grade on frames whose labels are certain
        c,b=crop(g,bs,0,.0625,1,1); save(sp,f'kaist_{s}{v}_{f[:-4]}',c,b); n[sp]=n.get(sp,0)+1
        if not test:
            for k in range(2):
                z=random.uniform(.4,.75); w,h=z,z*.9375
                if bs and random.random()<.8:
                    t=random.choice(bs); cx,cy=(t[0]+t[2])/2,(t[1]+t[3])/2
                else: cx,cy=random.random(),random.uniform(.3,.7)
                x0=min(max(cx-w*random.uniform(.25,.75),0),1-w); y0=min(max(cy-h*random.uniform(.3,.7),0),1-h)
                c,b=crop(g,bs,x0,y0,x0+w,y0+h); save(sp,f'kaist_{s}{v}_{f[:-4]}_z{k}',c,b); n[sp]+=1
    print('street',n)
def victim():
    n={}; seen=set(); base=RAW+'/YOLOv8-victim-dataset'
    for im in sorted(glob.glob(base+'/*/images/*.jpg')):
        u=os.path.basename(im).split('_jpg')[0]
        if u in seen: continue
        seen.add(u); g=cv2.imread(im,0); g[0:45,0:150]=np.median(g[45:80,0:150])
        bs=[]
        for l in open(im.replace('/images/','/labels/')[:-4]+'.txt'):
            p=[float(v) for v in l.split()][1:]
            if len(p)==4: x,y,w,h=p; bs.append((x-w/2,y-h/2,x+w/2,y+h/2))
            elif len(p)>=6: bs.append((min(p[::2]),min(p[1::2]),max(p[::2]),max(p[1::2])))
        sp='test_indoor' if u.startswith('FLIR_20230703_12') else 'train'
        save(sp,'flir_'+u,g,bs); n[sp]=n.get(sp,0)+1
    print('indoor',n)
P=np.array([(0,0,0),(90,0,0),(200,60,0),(170,160,0),(20,190,40),(0,255,200),(0,230,255),(0,110,255),(20,20,235),(120,120,255),(255,255,255)],np.float32)  # colour-to-heat ladder, BGR
PAL=np.stack([np.interp(np.linspace(0,10,256),np.arange(11),P[:,i]) for i in range(3)],1).astype(np.float32)
def unpalette(im):
    q=(im>>3).astype(np.int32); key=q[...,0]*1024+q[...,1]*32+q[...,2]; u,inv=np.unique(key,return_inverse=True)
    c=np.stack([u//1024,u//32%32,u%32],1).astype(np.float32)*8+4
    return ((c[:,None]-PAL[None])**2).sum(2).argmin(1).astype(np.uint8)[inv.reshape(-1)].reshape(key.shape)
def seek():
    n={}; seen=set(); dogs=0
    for s in('test','valid','train'):
        d=RAW+f'/IMAGE-PROCESSING-/{s}'
        for r in json.load(open(d+'/_annotations.createml.json')):
            u=r['image'].split('.rf')[0]; f=d+'/'+r['image']
            if u in seen or not os.path.exists(f): continue
            seen.add(u); im=cv2.imread(f); h,w=im.shape[:2]; bs=[]
            for a in r['annotations']:
                c=a['coordinates']
                if a['label']!='person': dogs+=1; continue
                bs.append(((c['x']-c['width']/2)/w,(c['y']-c['height']/2)/h,(c['x']+c['width']/2)/w,(c['y']+c['height']/2)/h))
            g=cv2.medianBlur(unpalette(im),3); g,bs=crop(g,bs,.06,.07,.94,.95)
            sp='train' if s=='train' else 'test_park'; save(sp,'seek_'+u.replace(' ','_'),g,bs); n[sp]=n.get(sp,0)+1
            if sp=='train':
                save(sp,'seek2_'+u.replace(' ','_'),g[:,::-1],[(1-c,b,1-a,d) for a,b,c,d in bs])
    print('park',n,'dogs left unlabelled',dogs)
def fake(im,masks,hot=()):
    """Normal photo -> thermal-looking picture. masks: one 0/1 array per person."""
    g=cv2.cvtColor(im,cv2.COLOR_BGR2GRAY); h,w=g.shape
    L=cv2.GaussianBlur(g,(0,0),random.uniform(1.5,5)).astype(np.float32)/255
    amb=random.uniform(-5,34); sp=random.uniform(1.5,9); T=amb+(L-.5)*sp*random.choice([1,1,-1])
    T+=np.linspace(random.uniform(-6,2),random.uniform(-1,3),h,dtype=np.float32)[:,None]      # cold sky, warm ground
    T+=cv2.resize(np.random.randn(5,6).astype(np.float32),(w,h),interpolation=cv2.INTER_CUBIC)*random.uniform(.2,1.4)
    for m in hot:                                              # warm engines, animals, windows: NOT people
        T=np.where(m>0,amb+random.uniform(1,16)+(L-.5)*5,T)
    for _ in range(random.choice([0,0,1,2,3])):                # random warm junk
        o=np.zeros((h,w),np.uint8); c=(random.randrange(w),random.randrange(h)); r=int(random.uniform(.01,.09)*w)
        (cv2.rectangle(o,c,(c[0]+r*random.randint(1,3),c[1]+r*random.randint(1,3)),1,-1) if random.random()<.5 else cv2.ellipse(o,c,(r+2,int(r*random.uniform(.3,1.2))+2),random.randrange(180),0,360,1,-1))
        T=np.where(o>0,amb+random.uniform(2,25),T)
    for m in masks:
        ys=np.where(m.any(1))[0]
        if len(ys)==0: continue
        y0,y1=ys[0],ys[-1]; skin=random.uniform(30,35); cl=amb+(skin-amb)*random.uniform(.25,.8)   # clothes hide some heat
        t=np.clip((np.arange(h,dtype=np.float32)-y0)/max(y1-y0,1),0,1)[:,None]
        P=cl+(skin-cl)*np.exp(-(t/.16)**2)*random.uniform(.5,1)-t*random.uniform(0,3)+(L-.5)*random.uniform(1,5)
        T=np.where(m>0,P,T)
    T=cv2.resize(T.astype(np.float32),(W,H),interpolation=cv2.INTER_AREA)
    T=cv2.GaussianBlur(T,(0,0),random.uniform(.4,1.1))
    T+=np.random.randn(H,W).astype(np.float32)*random.uniform(.03,.35)+np.random.randn(1,W).astype(np.float32)*random.uniform(0,.12)
    return T
def simulated(count):
    from ultralytics import YOLO
    m=YOLO(R+'/yolo26n-seg.pt'); fs=sorted(glob.glob(VOC+'/JPEGImages/*.jpg')); random.shuffle(fs); npe=nno=0
    for f in fs:
        if npe>=count*.75 and nno>=count*.25: break
        u=os.path.basename(f)[:-4]; x=VOC+'/Annotations/'+u+'.xml'
        if not os.path.exists(x): continue
        ob=[(o.find('name').text,[float(o.find('bndbox/'+k).text) for k in('xmin','ymin','xmax','ymax')]) for o in ET.parse(x).findall('object')]
        pe=[b for k,b in ob if k=='person']
        if (pe and npe>=count*.75) or (not pe and nno>=count*.25): continue
        im=cv2.imread(f); h,w=im.shape[:2]
        r=m.predict(im,imgsz=416,conf=.3,verbose=False)[0]; ms=[];bs=[];hot=[]; bad=False
        if r.masks is not None:
            for k,c,b in zip(r.masks.data.numpy(),r.boxes.cls.tolist(),r.boxes.xyxy.tolist()):
                k=cv2.resize(r.orig_img[:,:,0]*0,(w,h)) if False else k
                # masks come back at the padded network size: undo the padding
                mh,mw=k.shape; s=min(mw/w,mh/h); nw,nh=round(w*s),round(h*s); px,py=(mw-nw)//2,(mh-nh)//2
                k=(cv2.resize(k[py:py+nh,px:px+nw],(w,h))>.5).astype(np.uint8)
                if c==0: ms.append(k); bs.append(b)
                elif c in(2,3,5,7,15,16,17,18,19,62,63,69) and random.random()<.7: hot.append(k)
        iou=lambda a,b:(lambda i:i/((a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-i))(max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1])))
        if any(max([iou(p,b) for b in bs]+[0])<.45 for p in pe) or (not pe and ms): continue   # hand label and outline must agree
        T=fake(im,ms,hot); pad=random.uniform(1,2.6) if pe and random.random()<.55 else 1
        bn=[(b[0]/w,b[1]/h,b[2]/w,b[3]/h) for b in bs]
        if pad>1:                                                                # push people further away
            bw,bh=int(W/pad),int(H/pad); small=cv2.resize(T,(bw,bh),interpolation=cv2.INTER_AREA)
            tp,lp=random.randint(0,H-bh),random.randint(0,W-bw)
            T=cv2.copyMakeBorder(small,tp,H-bh-tp,lp,W-bw-lp,cv2.BORDER_REFLECT_101) if min(bw,bh)>max(tp,lp,H-bh-tp,W-bw-lp) else None
            if T is None: continue
            # mirrored edges would show mirrored people: flatten everything outside the photo
            bg=cv2.GaussianBlur(cv2.resize(cv2.resize(T,(8,6),interpolation=cv2.INTER_AREA),(W,H),interpolation=cv2.INTER_CUBIC),(0,0),6)*.3+np.median(small)*.7
            a=np.zeros((H,W),np.float32); a[tp+2:tp+bh-2,lp+2:lp+bw-2]=1; a=cv2.GaussianBlur(a,(0,0),2)
            T=T*a+(bg+np.random.randn(H,W)*.15)*(1-a); T=T.astype(np.float32)
            bn=[((b[0]*bw+lp)/W,(b[1]*bh+tp)/H,(b[2]*bw+lp)/W,(b[3]*bh+tp)/H) for b in bn]
        sp='test_sim' if (npe+nno)%12==0 else 'train'; save(sp,'sim_'+u,T,bn)
        if pe: npe+=1
        else: nno+=1
    print('simulated people',npe,'no people',nno,flush=True)
if __name__=='__main__':
    kaist(); victim(); seek(); simulated(int(sys.argv[1]))
    for s in sorted(os.listdir(OUT+'/images')):
        t=[len([l for l in open(x) if l.strip()]) for x in glob.glob(f'{OUT}/labels/{s}/*.txt')]; print(s,'pictures',len(t),'people',sum(t),'empty',t.count(0))
    open(R+'/thermal.yaml','w').write(f'path: {OUT}\ntrain: images/train\nval: images/test_park\nnames: {{0: person}}\n')
