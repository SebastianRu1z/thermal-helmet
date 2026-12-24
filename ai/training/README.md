# How it was trained

1. `simulate.py` turns normal photos into fake infrared night photos.
2. `make_data*.py` builds each round's training set.
3. `train*.py` trains, starting from YOLO26n.
4. `blend.py` mixes the new weights with the original ones, so it keeps its daytime skill.
5. `final_test.py` scores it.

The photo sets (COCO, Pascal VOC 2012 and a construction-site safety set) are not in this repo. The scripts expect them in `data/`.
