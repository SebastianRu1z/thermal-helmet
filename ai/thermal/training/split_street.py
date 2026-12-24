import glob,os,cv2,sys
sys.path.insert(0,'/home/claude/thermal_ai/code'); from make_thermal_data import crop,save,RAW,OUT
n=0
for a in sorted(glob.glob(RAW+'/kaist/data/annotations/set08/V001/visible/*.txt')):
    f=os.path.basename(a)[:-4]; k=int(f[1:])
    if k<1700: continue
    for x in glob.glob(f'{OUT}/*/train/kaist_set08V001_{f}*'): os.remove(x)     # out of training, zooms too
    if k<1800: continue                                                          # gap, so neighbours aren't near copies
    sure,un=[],[]
    for l in open(a):
        if l[0]=='%': continue
        p=l.split(); x,y,w,h=map(float,p[1:5]); (sure if p[0]=='person' else un).append((x/640,y/512,(x+w)/640,(y+h)/512))
    g,b=crop(cv2.imread(f'{RAW}/kaist/data/images/set08/V001/lwir/{f}.jpg',0),sure,0,.0625,1,1); _,u=crop(g,un,0,.0625,1,1)
    save('test_street','kaist_V001_'+f,g,b); n+=1
    small=[q for q in b if (q[3]-q[1])*192<7]
    open(f'{OUT}/ignore/test_street/kaist_V001_{f}.txt','w').write('\n'.join('%f %f %f %f'%q for q in u+small))
print('street test',n)
