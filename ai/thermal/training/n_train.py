"""n_train.py name start.pt data.yaml epochs lr seed [name ...]: several runs in a row; each can resume after a restart. No git."""
import sys,os,shutil,torch; from ultralytics import YOLO
T='/home/claude/thermal_ai'; a=sys.argv[1:]
both=lambda tr: torch.set_num_threads(2)
def model(w): m=YOLO(w); m.add_callback('on_train_start',both); m.add_callback('on_train_epoch_start',both); return m
for i in range(0,len(a),6):
    n,w,y,ep,lr,seed=a[i:i+6]; out=f'{T}/rounds/n_{n}.pt'; last=f'{T}/runs/n_{n}/weights/last.pt'
    if os.path.exists(out): continue
    if os.path.exists(last):
        if torch.load(last,map_location='cpu',weights_only=False).get('epoch',-1)>=0: print('resuming',n,flush=True); model(last).train(resume=True)
    else: model(f'{T}/rounds/{w}').train(data=f'{T}/{y}',epochs=int(ep),imgsz=416,batch=16,workers=1,device='cpu',optimizer='AdamW',lr0=float(lr),lrf=.1,warmup_epochs=.3,cos_lr=True,
        hsv_h=0,hsv_s=0,hsv_v=.35,degrees=8,translate=.12,scale=.6,fliplr=.5,mosaic=1.0,close_mosaic=1,mixup=0,erasing=0,val=False,plots=False,save_period=1,project=T+'/runs',name='n_'+n,exist_ok=True,verbose=False,seed=int(seed))
    shutil.copy(last,out); print('FINISHED',n,flush=True)
print('ALL DONE',flush=True)
