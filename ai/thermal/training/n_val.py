"""n_val.py sets(v|tc) model[:c] ... ; ':c' = model that wants the three views. Found at cutoff .35, and at equal boxes on nothing: 6 per 100 (like blend_rounds) and the mean over 2,4,6,10,15."""
import sys,cv2,json,numpy as np,torch; sys.path.insert(0,'/home/claude/thermal_ai/code'); import score as s; from n_data import views
from ultralytics import YOLO
R='/home/claude/thermal_ai/rounds/'; V={'v':('v_sun','v_far','v_hand','v_yard'),'tc':('tc_street','tc_park','tc_indoor','tc_sim','tc_hot','tc_out','tc_sun','tc_hand')}[sys.argv[1]]
def preds(m,fs,c):
    o=[]
    for i in range(0,len(fs),16):
        g=[cv2.imread(f,0) for f in fs[i:i+16]]; g=[views(x) if c else cv2.cvtColor(x,cv2.COLOR_GRAY2BGR) for x in g]
        o+=[list(zip(r.boxes.xyxyn.tolist(),r.boxes.conf.tolist())) for r in m.predict(g,imgsz=(320,416),conf=.02,iou=.6,classes=[0],verbose=False)]
    return o
def at(it,pr,limits=(2,4,6,10,15)):
    G=[s.grade(it,pr,c/50) for c in range(1,46)]; return [max([g['found'] for g in G if g['on_nothing_per_100']<=l]+[0]) for l in limits]
if __name__=='__main__':
    for a in sys.argv[2:]:
        n,_,c=a.partition(':'); m=YOLO(R+n+'.pt',task='detect'); o=[];A=[];B=[];S={}
        for t in V:
            it=s.load(t); pr=preds(m,[i[0] for i in it],c); L=at(it,pr); g=s.grade(it,pr,.35); A.append(L[2]); B.append(np.mean(L)); S[t]=pr
            o.append(f"{t.split('_')[1]} {L[2]:.0f} ~{np.mean(L):.0f} [{g['found']:.0f}/{g['on_nothing_per_100']:.0f}w]")
        json.dump(S,open(f'{R}n_preds_{sys.argv[1]}_{n}.json','w')); print(f'{n:9s} at6 {np.mean(A):.1f} mean {np.mean(B):.1f} |',' '.join(o),flush=True)
