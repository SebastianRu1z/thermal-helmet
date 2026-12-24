import sys,numpy as np
sys.path.insert(0,'/home/claude/ghpack/thermal-helmet/ai/thermal'); import thermal_view as v
t=np.full((192,256),21.,np.float32); t[60:130,100:130]=33.5
low=((t+273.15)*64).round().astype('<u2'); raw=np.zeros((384,256,2),np.uint8); raw[192:]=low.view(np.uint8).reshape(192,256,2)
for shape in((384,256,2),(1,384*256*2)):                # OpenCV hands raw frames over in either shape
    h=v.split_raw(raw.reshape(shape)); assert abs(h-t).max()<.02
assert v.split_raw(raw[:192]) is None
g=v.to_grey(h,4.); assert g[90,110]==255 and g[0,0]==0
assert v.to_grey(np.full((192,256),20.)+np.random.randn(192,256)*.05,4.).std()<8
p=np.zeros((240,320,3),np.uint8); p[0,0]=(0,0,255); b=v.Eyepiece.pack(p); assert len(b)==153600 and b[:2]==b'\xf8\x00'
a=v.settings(['--rotate','90','--source','x']); 
class S(v.Source):
    def __init__(s,a): s.args=a
m=np.zeros((192,256),np.uint8); m[0,0]=9; r=S(a).turn(m); assert r.shape==(256,192) and r[0,-1]==9
o=v.draw(r,[(.1,.1,.5,.5,.8)],'x'); assert o.shape==(240,320,3)
print('all checks passed')
