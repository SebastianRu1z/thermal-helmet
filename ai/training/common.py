import glob, os, cv2, numpy as np
def load(images, labels, person):
    out = []
    for p in sorted(glob.glob(images + "/*")):
        t = os.path.join(labels, os.path.splitext(os.path.basename(p))[0] + ".txt")
        im = cv2.imread(p)
        if im is None: continue
        h, w = im.shape[:2]; k = min(1, 960 / max(h, w))
        im = cv2.resize(im, None, fx=k, fy=k, interpolation=cv2.INTER_AREA); h, w = im.shape[:2]
        rows = [list(map(float, l.split()[:5])) for l in open(t) if l.strip()] if os.path.exists(t) else []
        b = np.array([[(x-a/2)*w, (y-c/2)*h, (x+a/2)*w, (y+c/2)*h] for q, x, y, a, c in rows if int(q) == person]).reshape(-1, 4)
        out.append((im, b))
    return out
P = "data/construction-ppe/construction-ppe/"; C = "data/coco128/coco128/"
def ppe(s): return load(P+"images/"+s, P+"labels/"+s, 5)
def coco(): return load(C+"images/train2017", C+"labels/train2017", 0)
import xml.etree.ElementTree as ET
def voc(which, person=True, limit=None, seed=3):
    r = f"data/VOC{which}_06-Nov-2007/VOCdevkit/VOC2007/"; out = []
    files = sorted(glob.glob(r + "Annotations/*.xml")); np.random.default_rng(seed).shuffle(files)
    for f in files:
        b = [[float(o.find("bndbox").find(k).text) for k in ("xmin", "ymin", "xmax", "ymax")] for o in ET.parse(f).getroot().iter("object") if o.find("name").text == "person"]
        if bool(b) != person: continue
        out.append((cv2.imread(r + "JPEGImages/" + os.path.basename(f)[:-4] + ".jpg"), np.array(b, float).reshape(-1, 4)))
        if limit and len(out) >= limit: break
    return out
