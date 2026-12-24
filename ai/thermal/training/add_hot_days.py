"""Extra simulated pictures where the surroundings are as warm as people, or warmer, so people look dark."""
import os,random,glob,sys,cv2,numpy as np
import make_thermal_data as m
random.seed(99); np.random.seed(99); cv2.setNumThreads(1)
have={os.path.basename(f)[4:-4] for f in glob.glob(m.OUT+'/images/*/sim_*.png')}
real=m.fake; uni=random.uniform
def hot(im,masks,hotthings=()):
    # shift only the surroundings' temperature draw: 30-52 C instead of -5..34
    first=[True]
    def u(a,b):
        if (a,b)==(-5,34): return uni(30,52)
        return uni(a,b)
    random.uniform=u
    try: return real(im,masks,hotthings)
    finally: random.uniform=uni
m.fake=hot
glb=m.glob.glob
m.glob.glob=lambda p,**k:[f for f in glb(p,**k) if os.path.basename(f)[:-4] not in have] if p.endswith('JPEGImages/*.jpg') else glb(p,**k)
s0=m.save; k=[0]
def save(split,name,g,b,minh=7):
    k[0]+=1; tmp='test_hot' if k[0]%8==0 else 'staged'; return s0(tmp,'hot'+name,g,b,minh)
m.save=save
m.simulated(int(sys.argv[1]))
