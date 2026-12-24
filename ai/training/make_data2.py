import os, shutil
from common import *; from simulate import *
rng = np.random.default_rng(2); shutil.rmtree("mix2", ignore_errors=True); os.makedirs("mix2/images"); os.makedirs("mix2/labels")
back = [i for i, _ in voc("trainval", False, 500)]; n = 0
def save(im, b):
    global n
    s = im.shape[0]; cv2.imwrite(f"mix2/images/{n:05d}.jpg", im, [1, 92])
    with open(f"mix2/labels/{n:05d}.txt", "w") as f:
        for x1, y1, x2, y2 in (np.clip(b, 0, s) if len(b) else []):
            if x2-x1 > 3 and y2-y1 > 6: f.write(f"0 {(x1+x2)/2/s:.5f} {(y1+y2)/2/s:.5f} {(x2-x1)/s:.5f} {(y2-y1)/s:.5f}\n")
    n += 1
for src, small in ((voc("trainval"), .25), (ppe("train")[::2], .12)):
    for im, b in src:
        sc = 1 if rng.random() < .4 else float(np.exp(rng.uniform(np.log(small), 0)))
        c, q = place(im, b, back[rng.integers(len(back))], sc, rng)
        save(night(c, rng) if rng.random() < .6 else c, q)
for im in back[:300]:
    c = cv2.resize(im, (640, 640)); save(night(c, rng) if rng.random() < .7 else c, [])
open("mix2/data.yaml", "w").write(open("mix/data.yaml").read().replace("/mix\n", "/mix2\n")); print("training pictures", n)
