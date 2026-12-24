"""Mix the original and trained weights: often keeps old skills while adding new ones."""
import sys, torch
from ultralytics import YOLO
new, a, out = sys.argv[1], float(sys.argv[2]), sys.argv[3]
o, n = YOLO("yolo26n.pt"), YOLO(new)
so, sn = o.model.float().state_dict(), n.model.float().state_dict()
n.model.load_state_dict({k: (so[k] * (1 - a) + v * a) if v.is_floating_point() and k in so and so[k].shape == v.shape else v for k, v in sn.items()})
n.save(out)
