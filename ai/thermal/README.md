# Thermal person finder

Finds people in the Topdon TC001's heat picture and boxes them in the eyepiece. Training is still running: see [RESULTS.md](RESULTS.md) for the latest scores.

![Boxes on pictures the AI never saw](examples.png)

- `thermal_view.py`: the program for the Pi (or a laptop)
- `setup_pi.sh`: run once on the Pi; `run_on_pi.sh`: run every game
- `thermal_people.pt`: the best trained model so far
- `training/`: how the pictures were made, trained on and scored

**On the Pi**

```
cd ai/thermal
./setup_pi.sh          # once, with internet, then restart the Pi
./run_on_pi.sh         # add --rotate 90 if the picture is sideways
```

**On a laptop, no Pi needed:** `python thermal_view.py --camera 0`

**Is AI worth it?** Boxing any warm patch, with no AI, found 2% of people on a real street, 16% in a park and 45% indoors, with more than one false box per picture. Cars, walls and dogs are warm too.

It finds people, not opponents. It hasn't been run on a real Pi or a real TC001 yet.

## Where the training pictures came from

- KAIST Multispectral Pedestrian dataset (Hwang et al., CVPR 2015), a small part of it
- "Victim detector" by fyp-udvt0 on Roboflow, CC BY 4.0
- "Thermal Dogs and People" by Joseph Nelson on Roboflow, public domain
- PASCAL VOC 2012 photos, turned into simulated heat pictures

The pictures themselves are not in this repo.
