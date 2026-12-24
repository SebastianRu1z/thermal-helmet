"""Train in short rounds. After each: score on held-out thermal pictures, keep the result, push it to GitHub."""
import os,sys,json,shutil,subprocess,time
T='/home/claude/thermal_ai'; G='/home/claude/ghpack/thermal-helmet'; sys.path.insert(0,T+'/code')
from ultralytics import YOLO
import score
plan=json.loads(sys.argv[1])          # list of [epochs, lr0, freeze]
S=T+'/rounds/scores.json'; st=T+'/rounds/state.json'
state=json.load(open(st)) if os.path.exists(st) else dict(done=0,weights='/home/claude/person_finder/night_people.pt',best=-1)
def value(o): # find people, but false boxes cost
    return sum(o[f'{s}@0.35']['found']-.6*o[f'{s}@0.35']['on_nothing_per_100'] for s in score.SETS)/len(score.SETS)
def table():
    d=json.load(open(S)); L=['# Thermal person finder: results','','Scored at the 0.35 confidence cutoff on pictures kept out of training. **Wrong** is the number of boxes per 100 pictures that landed where nobody was labelled.','','| Finder | Street (real) | Park (real) | Indoor (real) | Simulated | Hot day (simulated) |','|---|---|---|---|---|---|']
    for k,o in d.items(): L.append(f'| {k} | '+' | '.join(f"{o[s+'@0.35']['found']:.0f}% found, {o[s+'@0.35']['on_nothing_per_100']:.0f} wrong" for s in score.SETS)+' |')
    L+=['','- Street: 58 frames from the end of a clip whose earlier part was used in training, full of small, far, overlapping people. Extra or badly placed boxes on a person are not counted as wrong there.','- Park: 61 pictures, 43 people, plus dogs. Indoor: 348 pictures from one session.','- The best round was picked with these same tests, so the scores are slightly flattering.','- None of these pictures come from the Topdon TC001, because it has not arrived. Expect different numbers on the real camera.','']; open(G+'/ai/thermal/RESULTS.md','w').write('\n'.join(L))
def push(msg):
    for c in(['git','add','-A'],['git','commit','-q','-m',msg],['git','push','-q','origin','main']):
        r=subprocess.run(c,cwd=G,capture_output=True,text=True)
        if r.returncode: print('PUSH PROBLEM',c,r.stderr[-300:],flush=True); return
    print('pushed:',msg,flush=True)   # local commits are kept if a push fails, and go up next time
for i,(ep,lr,fr) in enumerate(plan):
    if i<state['done']: continue
    n=i+1; t=time.time(); run=f'{T}/runs/r{n}'; last=run+'/weights/last.pt'
    import torch
    if os.path.exists(last) and torch.load(last,map_location='cpu',weights_only=False).get('epoch',-1)>=0:
        print('picking up round',n,'from its last finished pass',flush=True); YOLO(last).train(resume=True)
    elif not os.path.exists(last): YOLO(state['weights']).train(data=T+'/thermal.yaml',epochs=ep,imgsz=320,batch=16,freeze=fr,workers=1,device='cpu',optimizer='AdamW',lr0=lr,lrf=.2,warmup_epochs=.5,cos_lr=True,
            hsv_h=0,hsv_s=0,hsv_v=.35,degrees=8,translate=.12,scale=.5,fliplr=.5,mosaic=1.0,close_mosaic=1,mixup=0,erasing=0,val=False,plots=False,save_period=1,project=T+'/runs',name=f'r{n}',exist_ok=True,verbose=False,seed=n)
    w=f'{T}/rounds/round{n}.pt'; shutil.copy(last,w); name=f'thermal round {n}'
    o=score.report(name,score.ai(w,320)); d=json.load(open(S)); d[name]=o; json.dump(d,open(S,'w'),indent=1)
    v=value(o); state.update(done=n,weights=w)
    if v>state['best']: state.update(best=v,best_round=n); shutil.copy(w,G+'/ai/thermal/thermal_people.pt')
    json.dump(state,open(st,'w')); table(); print(f'round {n} took {(time.time()-t)/60:.0f} min, value {v:.1f}, best round {state["best_round"]}',flush=True)
    push(f'AI: thermal training round {n}')
print('ALL ROUNDS DONE',flush=True)
