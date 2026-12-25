"""Adds the real outdoor pictures (woods, gardens, yards, dog walkers, snow...), remade in the TC001's look. Held-out clips go to the tests only."""
import glob,os,random,sys,cv2,numpy as np
sys.path.insert(0,'/home/claude/thermal_ai/code'); from tc001_look import tc001,D
from make_thermal_data import crop,stretch
M='/home/claude/thermal_ai/more'; rnd=random.Random(21); np.random.seed(21); W,H=256,192; count={}
def put(dst,u,g,b):
    os.makedirs(f'{D}/images/{dst}',exist_ok=True); os.makedirs(f'{D}/labels/{dst}',exist_ok=True)
    g=stretch(cv2.resize(g,(W,H),interpolation=cv2.INTER_AREA)); n=[((x1+x2)/2,(y1+y2)/2,x2-x1,y2-y1) for x1,y1,x2,y2 in b]
    cv2.imwrite(f'{D}/images/{dst}/{u}.png',tc001(g,n,rnd,.1))
    big=[q for q in n if q[3]*H>=7 and q[2]*W>=3]; open(f'{D}/labels/{dst}/{u}.txt','w').write('\n'.join('0 %.5f %.5f %.5f %.5f'%q for q in big))
    if dst!='train_out':
        os.makedirs(f'{D}/ignore/{dst}',exist_ok=True); open(f'{D}/ignore/{dst}/{u}.txt','w').write('\n'.join('%f %f %f %f'%(x-w/2,y-h/2,x+w/2,y+h/2) for x,y,w,h in n if (x,y,w,h) not in big))
    count[dst]=count.get(dst,0)+1
for s in sorted(os.listdir(M)):
    held={l.strip().rsplit('.',1)[0] for l in open(f'{M}/{s}/test_names.txt') if l.strip()}; k=0
    for f in sorted(glob.glob(f'{M}/{s}/images/*.png')):
        u=os.path.basename(f)[:-4]; g=cv2.imread(f,0); h,w=g.shape; b=[]
        for l in open(f'{M}/{s}/labels/{u}.txt'):
            p=[float(v) for v in l.split()[1:]]
            if p: b.append((p[0]-p[2]/2,p[1]-p[3]/2,p[0]+p[2]/2,p[1]+p[3]/2))
        x0,y0=(0,(1-w*.75/h)/2) if h>w*.75 else ((1-h/.75/w)/2,0); c,bb=crop(g,b,x0,y0,1-x0,1-y0)       # cut to the camera's 4:3
        if u in held: put('tc_hand' if s=='handheld' else 'tc_out',s+'_'+u,c,bb); k+=1; continue
        if s=='snow' and rnd.random()<.45: continue                                                     # plenty of empty scenes already
        put('train_out',s+'_'+u,c,bb)
        if s in('camel','dogs','m3fd','garden','campus') and bb and rnd.random()<.6:                      # a closer view too
            z=rnd.uniform(.4,.7); t=rnd.choice(bb); cx,cy=(t[0]+t[2])/2,(t[1]+t[3])/2
            a=min(max(cx-z*rnd.uniform(.2,.8),0),1-z); d=min(max(cy-z*rnd.uniform(.3,.7),0),1-z); g2,b2=crop(c,bb,a,d,a+z,d+z); put('train_out',s+'_'+u+'_z',g2,b2)
    print(s,'held out',k,flush=True)
print(count)
old=[f'{D}/images/train_tc_{rnd.choice("ab")}/{os.path.basename(f)}' for f in rnd.sample(sorted(glob.glob(D+'/images/train/*.png')),2600)]
open(D+'/list_c.txt','w').write('\n'.join(sorted(glob.glob(D+'/images/train_out/*.png'))+old))
open('/home/claude/thermal_ai/tc_c.yaml','w').write(f'path: {D}\ntrain: list_c.txt\nval: images/tc_park\nnames: {{0: person}}\n')
