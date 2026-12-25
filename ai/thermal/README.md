# Thermal person finder

Finds people in the Topdon TC001's heat picture and boxes them in the eyepiece. On real thermal clips kept out of training, it found 84% of people in yards, woods and on roads. Across all the real scenes except a hot sunny street, it found 96% within about 10 m, 75% at 10 to 20 m and 63% at 20 to 30 m. Full table: [RESULTS.md](RESULTS.md).

**Weak spot:** a hot sunny day. When the ground is as warm as people, it found only 10% on one real street clip. It should do best in the evening, at night or in cool weather.

![Boxes on pictures the AI never saw](examples.png)

- `thermal_view.py`: the program for the Pi (or a laptop)
- `setup_pi.sh`: run once on the Pi; `run_on_pi.sh`: start it by hand; `check_pi.py`: tests each part
- `thermal-helmet.service`: what makes it start at power-on
- `pi_model/`: the small copies of the AI that the Pi runs, with no torch needed
- `thermal_people.pt`: the same AI in full, for laptops and more training. After training, run `python thermal_view.py --export` on the laptop to remake `pi_model/`
- `training/`: how the pictures were made, trained on and scored
- `tests/`: checks that run on any computer: `python tests/test_thermal_view.py`

## Set up the Pi (once, with internet)

Use the 64-bit Raspberry Pi OS and wire everything as in [wiring.md](../../docs/wiring.md).

```
cd ai/thermal
./setup_pi.sh
sudo reboot
```

After that the view starts by itself at every power-on. First test each part:

```
sudo systemctl stop thermal-helmet      # the test needs the camera and screen for itself
./run_on_pi.sh --check                  # camera, screen, button, AI, with advice if one fails
sudo systemctl start thermal-helmet
```

## Use it

- **Short press:** boxes on or off. **Hold 1 second:** next look (grey, red, glow). Both are remembered.
- **NO CAMERA:** check the USB cable. The picture comes back by itself.
- **AI STOPPED:** the video still works, but there are no boxes. Restart the Pi.
- A sure box (60% or more) shows at once. A weaker one must be seen in 2 of the last 3 checks. A box goes after 2 missed checks.

**Turning it off:** run `sudo poweroff` (over SSH from a phone or laptop works), wait until the Pi's green light stops blinking, then unplug. Pulling the power early can damage the files on the SD card. Once everything works, turn on the "Overlay File System" in `sudo raspi-config` (Performance Options). It protects the card if power is lost, but button choices are then forgotten at power-off.

## Settings

Edit `my_settings.txt` (made by the setup), then run `sudo systemctl restart thermal-helmet`. Options typed after `./run_on_pi.sh` win over the file.

| Problem | Change |
|---|---|
| Picture is sideways | `rotate = 90` or `270` |
| Picture is upside down | `rotate = 180` |
| Sparkles or shifted lines on the screen | lower `mhz`: 16, 12, 8. Lower also means fewer pictures per second |
| Too bright for the eye | lower `light` |
| Too many false boxes | raise `conf` a little, like 0.45 |
| AI is too slow | `size = 256,320` |
| Far people are missed | `size = 320,416` (slower) |

At 24 MHz the wires can carry at most about 19 pictures a second, and about 10 at 12 MHz. The view skips to the newest picture, so it doesn't fall behind. To read what the program said: `journalctl -u thermal-helmet -n 50`.

**On a laptop, no Pi needed:** `python thermal_view.py --camera 0` (keys: B boxes, C look, Q quit)

**Is AI worth it?** Boxing any warm patch, with no AI, found half the people in yards and woods, but drew almost 3 wrong boxes per picture. The AI finds 84% with about 1 wrong box per 20 pictures.

**What the camera sends:** grey, plus a temperature for every pixel. The colors in the phone app are paint. The AI always sees grey; `colors` changes only what you see:

![grey, red and glow](looks.png)

It finds people, not opponents. It hasn't been run on a real Pi or a real TC001 yet.

## Where the training pictures came from

- KAIST Multispectral Pedestrian dataset (Hwang et al., CVPR 2015), a small part of it
- "Victim detector" by fyp-udvt0 on Roboflow, CC BY 4.0
- "Thermal Dogs and People" by Joseph Nelson on Roboflow, public domain
- PASCAL VOC 2012 photos, turned into simulated heat pictures
- pranayjoshi/ThermalOD and jayadipti/Human-Detection-on-thermal-CCTV-camera-feed (their Roboflow files say CC BY 4.0)
- Lapland-Robotics AI.R multimodal thermal dataset, CC BY 4.0
- Smaller parts of M3FD, MSRS, CAMEL, FLIR dog-walking clips (sensationTI/FLIR_IR_Expansion), F-Korpik/yolo_thermal_detection and arribada/human-wildlife-conflict. Several state no clear license.
- The TC001's look (noise, softness, sharpening) was measured from a raw frame in 92es/Thermal-Camera-Redux

All of it was remade to look like the TC001 before training.

The pictures themselves are not in this repo. Check the license of each set before making this repo public or selling anything built with the model.

## Next improvement

Record a few minutes with the real TC001: people near and far, outdoors, plus scenes with nobody in them. Training on those will help more than extra rounds on the pictures above.
