"""Averages the weights of several rounds into one model (same size and speed), then compares them fairly:
people found when each one's cutoff is set to allow about 6 boxes on nothing per 100 pictures."""
import sys,copy,torch; sys.path.insert(0,'/home/claude/thermal_ai/code'); import score as s
R='/home/claude/thermal_ai/rounds/'; ck={n:torch.load(R+f'round{n}.pt',map_location='cpu',weights_only=False) for n in(6,7,8,9)}
def sd(n): c=ck[n]; return (c.get('ema') or c['model']).float().state_dict()
def mix(w,name):
    out=copy.deepcopy(ck[7]); m=(out.get('ema') or out['model']).float(); S={n:sd(n) for n in w}; t=sum(w.values())
    m.load_state_dict({k:(sum(S[n][k]*w[n]/t for n in w) if v.is_floating_point() else v) for k,v in m.state_dict().items()}); out['model']=m; out['ema']=None; torch.save(out,R+name+'.pt')
C={'round7':None,'round9':None,'b_78':{7:1,8:1},'b_79':{7:1,9:1},'b_789':{7:1,8:1,9:1},'b_779':{7:2,9:1},'b_6789':{6:1,7:1,8:1,9:1}}
T=('tc_street','tc_park','tc_indoor','tc_hot','tc_out','tc_sun','tc_hand')
for k,w in C.items():
    if w: mix(w,k)
    run=s.ai(R+k+'.pt',(320,416)); o=[];tot=0;at=[]
    for t in T:
        it=s.load(t); it=it[::3] if t=='tc_indoor' else it; pr=run([i[0] for i in it])
        g=max((s.grade(it,pr,c/50)['found'] for c in range(6,46) if s.grade(it,pr,c/50)['on_nothing_per_100']<=6),default=0); a=s.grade(it,pr,.35); o.append(f"{t[3:]} {g:.0f} [{a['found']:.0f}/{a['on_nothing_per_100']:.0f}w]"); tot+=g/len(T)
    print(f'{k:8s} {tot:.1f} ','  '.join(o),flush=True)
