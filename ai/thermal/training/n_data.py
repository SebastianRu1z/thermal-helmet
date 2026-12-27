"""Builds the new pictures from the originals: n_a = labels as they were, n_b = missing people added, n_c = n_b with three different views as the 3 input channels.
Whole clips go to the validation sets v_* (chosen from TRAINING pictures). tc_*/test_* names are never touched."""
import json,os,sys,glob,random,cv2,numpy as np,re; sys.path.insert(0,'/home/claude/thermal_ai/code')
from tc001_look import tc001,D; from make_thermal_data import crop,stretch; from n_fuse import check,src,labels; from score import iou
T='/home/claude/thermal_ai'; W,H=256,192; ADD=dict(camel=.33,flir=.4,kaist=.4,yard=.3,m3fd=.38); NO={'m3fd_00280','m3fd_02758'}
clahe=cv2.createCLAHE(3.0,(8,6))
def views(g):
    """plain | local contrast | what differs from the surroundings. In BGR order, as cv2 stores it."""
    f=g.astype(np.float32); d=f-cv2.blur(cv2.blur(f,(25,25)),(25,25))
    return np.dstack([g,clahe.apply(g),np.clip(128+3*d,0,255).astype(np.uint8)])
def group(u):
    s,r=u.split('_',1) if '_' in u else (u,''); n=int(r) if r.isdigit() else -1
    if s=='camel': return 'v_sun' if 10<=n<=1480 or 9410<=n<=10150 else 'v_far' if 8690<=n<=9390 else ''
    if s=='handheld' and n>0: return 'v_hand' if 2700<=n<=3100 else 'gap' if 2665<=n<=3135 else ''
    if s=='dogs': return 'v_far' if n<=20340 else 'gap' if n<=20400 else ''
    if s=='m3fd': return 'v_far' if n<=500 else 'gap' if n<=520 else ''
    if s=='yard': return 'v_yard' if '20230204' in u or 'video-' in u else ''
    if s=='garden': return 'v_yard' if 'Front-South' in u or 'TSide' in u else ''
    if s=='woods': return 'v_yard' if '_IR-' in u else ''
    if s=='snow': return 'v_yard' if '2025-03-24' in u or '2025-04-14' in u else ''
    if s=='campus': return 'v_yard' if '_n' in u else ''
    return ''
def write(dst,u,g,b,ig=None):
    for k in('images','labels','ignore'): os.makedirs(f'{D}/{k}/{dst}',exist_ok=True)
    n=[((a+c)/2,(b_+d)/2,c-a,d-b_) for a,b_,c,d in b]; big=[q for q in n if q[3]*H>=7 and q[2]*W>=3]; cv2.imwrite(f'{D}/images/{dst}/{u}.png',g)
    open(f'{D}/labels/{dst}/{u}.txt','w').write('\n'.join('0 %.5f %.5f %.5f %.5f'%q for q in big))
    if ig is not None: open(f'{D}/ignore/{dst}/{u}.txt','w').write('\n'.join('%f %f %f %f'%tuple(q) for q in list(ig)+[b[i] for i,q in enumerate(n) if q not in big]))
def three(u,g,b,new): write('n_a',u,g,b); write('n_b',u,g,b+new); write('n_c',u,views(g),b+new)
def main():
    count={}; hard={}
    for r in map(json.loads,open(T+'/rounds/n_teach.jsonl')):
        f=r['f']; u=os.path.basename(f)[:-4]; s=src(f); rnd=random.Random(u); np.random.seed(abs(hash(u))%2**31 if 0 else sum(map(ord,u))*7919%2**31)
        gt,new,bad=check(r); th=ADD.get(s,9); add=[tuple(map(float,b)) for b,m,n,w in new if m>=th and u not in NO]; maybe=[b for b,m,n,w in new if s in ADD and m>=.2]
        wrong=sum(m for b,m,n,w in new if m<th and m>=.2 and not(s in ADD)) ; missed=sum(1 for g,q in bad if q<.35)
        if '/data/images/train/' in f:                       # already 256x192: use the TC001-look copy made for round 6
            g=cv2.imread(f'{D}/images/train_tc_b/{u}.png',0); three(u,g,labels(f),add); hard[u]=(wrong,missed,len(gt)); count['old']=count.get('old',0)+1; continue
        k=group(u); g=cv2.imread(f,0); h,w=g.shape; x0,y0=(0,(1-w*.75/h)/2) if h>w*.75 else ((1-h/.75/w)/2,0); box=(x0,y0,1-x0,1-y0)
        c,b=crop(g,gt,*box); _,a=crop(g,add,*box); _,mb=crop(g,maybe,*box); count[k or 'train']=count.get(k or 'train',0)+1
        def look(c,b): q=stretch(cv2.resize(c,(W,H),interpolation=cv2.INTER_AREA)); return tc001(q,[((p[0]+p[2])/2,(p[1]+p[3])/2,p[2]-p[0],p[3]-p[1]) for p in b],rnd,.1)
        if k=='gap': continue
        if k: write(k,u,look(c,b),b,mb); continue
        if s=='snow' and rnd.random()<.3: continue
        three(u,look(c,b),b,a); hard[u]=(wrong,missed,len(gt))
        if s in('camel','dogs','m3fd','garden','campus','handheld') and b and rnd.random()<(.6 if s!='handheld' else .25):
            z=rnd.uniform(.4,.7); t=rnd.choice(b); cx,cy=(t[0]+t[2])/2,(t[1]+t[3])/2; p=min(max(cx-z*rnd.uniform(.2,.8),0),1-z); q=min(max(cy-z*rnd.uniform(.3,.7),0),1-z)
            c2,b2=crop(c,b,p,q,p+z,q+z); _,a2=crop(c,a,p,q,p+z,q+z); three(u+'_z',look(c2,b2),b2,a2); hard[u+'_z']=(wrong,missed,len(gt))
    rnd=random.Random(3)
    for f in rnd.sample([f for f in sorted(glob.glob(D+'/images/train_tc_b/*.png')) if 'sim_' in f],1500):
        u=os.path.basename(f)[:-4]; three(u,cv2.imread(f,0),labels(f),[]); hard[u]=(0,0,1)
    json.dump(hard,open(T+'/rounds/n_hard.json','w')); print(count,len(hard))
    for x in('n_a','n_b','v_sun','v_far','v_hand','v_yard'): 
        fs=glob.glob(f'{D}/labels/{x}/*.txt'); print(x,len(fs),'people',sum(len([l for l in open(p) if l.strip()]) for p in fs))
    old=[u for u in hard if re.match('kaist|flir|seek|sim|hotsim',u)]; new=[u for u in hard if u not in set(old)]
    pick=sorted(rnd.sample(new,2700)+rnd.sample(old,900))
    # the harder mix: same number of pictures, but the ones with mistakes come 3 times and easy ones less often
    H_=[u for u in hard if hard[u][0]>.2 or hard[u][1]]; easy=[u for u in hard if u not in set(H_)]; print('hard',len(H_),'easy',len(easy))
    wt=[3 if u in set(H_) else 1 for u in pick]; mix=rnd.choices(pick,wt,k=len(pick))
    def lst(name,d,us): open(f'{D}/list_{name}.txt','w').write('\n'.join(f'{D}/images/{d}/{u}.png' for u in us)); open(f'{T}/{name}.yaml','w').write(f'path: {D}\ntrain: list_{name}.txt\nval: images/v_hand\nnames: {{0: person}}\n')
    lst('n_ta','n_a',pick); lst('n_tb','n_b',pick); lst('n_tc','n_c',pick); lst('n_td','n_b',mix)
    allu=sorted(hard); lst('n_fb','n_b',allu); lst('n_fc','n_c',allu)
def final():
    """Everything that is allowed in training (validation clips too), clean labels; pictures with mistakes twice, plus a sample of the easy ones."""
    global group,three; old=group; group=lambda u:''; three=lambda u,g,b,new: write('n_e',u,g,b+new)
    import builtins; o=open; keep={}                      # don't overwrite the lists of the trials
    for f in ['n_ta','n_tb','n_tc','n_td','n_fb','n_fc']: keep[f]=(o(f'{D}/list_{f}.txt').read(),o(f'{T}/{f}.yaml').read())
    kh=o(T+'/rounds/n_hard.json').read(); main(); h=json.load(o(T+'/rounds/n_hard.json'))
    for f,(a,b) in keep.items(): o(f'{D}/list_{f}.txt','w').write(a); o(f'{T}/{f}.yaml','w').write(b)
    o(T+'/rounds/n_hard.json','w').write(kh); rnd=random.Random(9)
    H_=sorted(u for u in h if h[u][0]>.2 or h[u][1]); E=sorted(set(h)-set(H_)); L=H_*2+rnd.sample(E,min(4200,len(E))); print('final',len(H_),len(E),len(L))
    o(f'{D}/list_n_fin.txt','w').write('\n'.join(f'{D}/images/n_e/{u}.png' for u in L)); o(f'{T}/n_fin.yaml','w').write(f'path: {D}\ntrain: list_n_fin.txt\nval: images/v_hand\nnames: {{0: person}}\n')
if __name__=='__main__': final() if sys.argv[1:]==['final'] else main()
