import os, shutil
from common import *; from simulate import *
rng = np.random.default_rng(33); shutil.rmtree("mix3", ignore_errors=True); os.makedirs("mix3/images"); os.makedirs("mix3/labels")
R = "data/v12/VOCdevkit/VOC2012/"; F = sorted(glob.glob(R+"Annotations/*.xml")); rng.shuffle(F); yes, no = [], []
for f in F:
    t = ET.parse(f).getroot()
    if t.find(".//actions") is not None: continue      # those photos do not label everybody
    b = [[float(o.find("bndbox").find(k).text) for k in ("xmin","ymin","xmax","ymax")] for o in t.iter("object") if o.find("name").text == "person"]
    (yes if b else no).append((R+"JPEGImages/"+os.path.basename(f)[:-4]+".jpg", np.array(b).reshape(-1, 4)))
print("photos with people", len(yes), "without", len(no)); yes = yes[:3000]
back = [cv2.imread(p) for p, _ in no[:900]]; n = 0
def save(im, b):
    global n
    s = im.shape[0]; cv2.imwrite(f"mix3/images/{n:05d}.jpg", im, [1, 92])
    with open(f"mix3/labels/{n:05d}.txt", "w") as f:
        for x1, y1, x2, y2 in (np.clip(b, 0, s) if len(b) else []):
            if x2-x1 > 3 and y2-y1 > 6: f.write(f"0 {(x1+x2)/2/s:.5f} {(y1+y2)/2/s:.5f} {(x2-x1)/s:.5f} {(y2-y1)/s:.5f}\n")
    n += 1
for im, b in [(cv2.imread(p), b) for p, b in yes] + ppe("train")[1::4]:
    sc = 1 if rng.random() < .4 else float(np.exp(rng.uniform(np.log(.2), 0)))
    c, q = place(im, b, back[rng.integers(len(back))], sc, rng); save(night(c, rng) if rng.random() < .6 else c, q)
for im in back[:700]:
    c = cv2.resize(im, (640, 640)); save(night(c, rng) if rng.random() < .65 else c, [])
open("mix3/data.yaml", "w").write(open("mix/data.yaml").read().replace("/mix\n", "/mix3\n")); print("training pictures", n)
