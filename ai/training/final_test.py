"""usage: test2.py SIZE model [models]   Every picture here was kept out of training."""
import sys
from ultralytics import YOLO
from common import *; from simulate import *
from evaluate_iou import iou
V = voc("test", True, 600)[250:]; P_ = ppe("val")[1::2]; N = [i for i, _ in voc("test", False, 500)[200:]]
sets = {}
for name, level in (("day", None), ("night, lit", .2), ("night, dark", .7)):
    for where, scale in (("near", 1), ("far", .4)):
        r = np.random.default_rng(9); L = []
        for im, b in V + P_:
            c, q = place(im, b, N[r.integers(len(N))], scale, r); L.append((night(c, r, level) if level is not None else c, q))
        sets[f"{name}, {where}"] = L
r = np.random.default_rng(5)
sets["nobody there, day"] = [(cv2.resize(i, (640, 640)), []) for i in N]
sets["nobody there, night"] = [(night(cv2.resize(i, (640, 640)), r, .4), []) for i in N]
for m in sys.argv[2:]:
    model = YOLO(m, task="detect"); print("\n==", m, sys.argv[1])
    for name, L in sets.items():
        res = {c: [0, 0] for c in (.25, .35, .45)}; tot = 0
        for im, gt in L:
            p = model.predict(im, classes=[0], conf=.25, imgsz=int(sys.argv[1]), verbose=False)[0].boxes
            gt = np.asarray(gt, float).reshape(-1, 4); tot += len(gt)
            for c, v in res.items():
                used = np.zeros(len(gt), bool)
                for b in p.xyxy.numpy()[p.conf.numpy() >= c]:
                    o = iou(b, gt) * ~used if len(gt) else np.array([0.]); j = int(o.argmax()); v[1] += 1
                    if o[j] >= .5: used[j] = True; v[0] += 1
        if tot: print(f"{name:20s} " + " | ".join(f"cutoff {c}: found {v[0]/tot:4.0%} right {v[0]/max(v[1],1):4.0%}" for c, v in res.items()), flush=True)
        else: print(f"{name:20s} " + " | ".join(f"cutoff {c}: {v[1]} false boxes in {len(L)}" for c, v in res.items()), flush=True)
