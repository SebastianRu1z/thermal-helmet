"""Scores a model on pictures kept out of training. usage: evaluate.py model [more models]"""
import sys, json, numpy as np
from ultralytics import YOLO
from common import *; from simulate import *
def iou(a, b):
    i = np.clip(np.minimum(a[2:], b[:, 2:]) - np.maximum(a[:2], b[:, :2]), 0, None).prod(1)
    return i / ((a[2:]-a[:2]).prod() + (b[:, 2:]-b[:, :2]).prod(1) - i + 1e-9)
cc = coco(); test = ppe("val"); back = [i for i, b in cc if not len(b)][1::2]
sets = {}
def add(name, src, scale, level):
    r = np.random.default_rng(7); L = []
    for im, b in src:
        c, q = place(im, b, back[r.integers(len(back))] if scale < 1 else None, scale, r)
        L.append((night(c, r, level) if level is not None else c, q))
    sets[name] = L
add("day, near", test, 1, None); add("day, far", test, .2, None)
add("night lit, near", test, 1, .2); add("night lit, far", test, .2, .2)
add("night dark, near", test, 1, .75); add("night dark, far", test, .2, .75)
add("other photos, day", [x for x in cc if len(x[1])], 1, None)
add("other photos, night", [x for x in cc if len(x[1])], 1, .5)
for m in sys.argv[1:]:
    model = YOLO(m, task="detect"); print("\n==", m)
    for size in (640, 320):
        for name, L in sets.items():
            hits, tot = [], 0
            for k in range(0, len(L), 16):
                part = L[k:k+16]
                for (im, gt), r in zip(part, model.predict([x[0] for x in part], classes=[0], conf=.05, imgsz=size, verbose=False)):
                    gt = np.asarray(gt, float).reshape(-1, 4); used = np.zeros(len(gt), bool); tot += len(gt)
                    for b, c in zip(r.boxes.xyxy.numpy(), r.boxes.conf.numpy()):
                        o = iou(b, gt) * ~used if len(gt) else np.array([0.]); j = int(o.argmax()); ok = o[j] >= .5
                        if ok: used[j] = True
                        hits.append((float(c), bool(ok)))
            hits.sort(reverse=True); tp = np.cumsum([h[1] for h in hits] or [0]); pr = tp / np.arange(1, len(tp)+1)
            c = np.array([h[0] for h in hits] or [0]); at = c >= .45
            good = np.where(pr >= .8)[0]
            print(f"{size} {name:20s} people {tot:4d} | at 45%: found {tp[at][-1]/tot if at.any() else 0:4.0%} right {pr[at][-1] if at.any() else 0:4.0%} | found when 80% of boxes are right {tp[good[-1]]/tot if len(good) else 0:4.0%} (cutoff {c[good[-1]] if len(good) else 0:.2f})", flush=True)
