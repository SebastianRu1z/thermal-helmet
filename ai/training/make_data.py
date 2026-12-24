import os, shutil, cv2, numpy as np
from common import *; from simulate import *
rng = np.random.default_rng(1); shutil.rmtree("mix", ignore_errors=True)
os.makedirs("mix/images"); os.makedirs("mix/labels")
back = [i for i, b in coco() if not len(b)][::2]          # the other half is kept for testing
n = 0
def save(im, b):
    global n
    cv2.imwrite(f"mix/images/{n:05d}.jpg", im, [1, 92]); s = im.shape[0]
    b = np.clip(b, 0, s) if len(b) else b
    with open(f"mix/labels/{n:05d}.txt", "w") as f:
        for x1, y1, x2, y2 in b:
            if x2-x1 > 3 and y2-y1 > 6: f.write(f"0 {(x1+x2)/2/s:.5f} {(y1+y2)/2/s:.5f} {(x2-x1)/s:.5f} {(y2-y1)/s:.5f}\n")
    n += 1
for im, b in ppe("train"):
    for dark in (False, True):
        sc = 1 if rng.random() < .25 else float(np.exp(rng.uniform(np.log(.1), 0)))
        c, q = place(im, b, back[rng.integers(len(back))], sc, rng)
        save(night(c, rng) if dark else c, q)
for im in back:
    for dark in (0, 1, 1):
        c = cv2.resize(im, (640, 640)); save(night(c, rng) if dark else c, [])
names = "\n".join(f"  {i}: {'person' if i == 0 else 'c%d' % i}" for i in range(80))
open("mix/data.yaml", "w").write(f"path: {os.path.abspath('mix')}\ntrain: images\nval: images\nnames:\n{names}\n"); print("training pictures", n)
