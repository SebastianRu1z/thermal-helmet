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
- `tests/`: checks that run on any computer. `test_backups.py` breaks each part on purpose
- `make_pi_zip.py`: packs everything the Pi needs into one zip

## Set up the Pi (once, no internet needed)

The helmet never uses a network. Even the setup works without one if you use `thermal-helmet-pi.zip` (made by `python make_pi_zip.py` on a laptop with internet), because every library is inside.

1. Put the **64-bit Raspberry Pi OS** on the SD card. Use the normal one, not "Lite": Lite lacks some parts.
2. Copy the zip to the Pi with a USB stick, and wire everything as in [wiring.md](../../docs/wiring.md).
3. On the Pi, open a terminal in the folder with the zip:

```
unzip thermal-helmet-pi.zip -d ~
cd ~/thermal-helmet
bash setup_pi.sh
sudo reboot
```

After that the view starts by itself at every power-on, with or without WiFi. First test each part:

```
sudo systemctl stop thermal-helmet      # the test needs the camera and screen for itself
./run_on_pi.sh --check                  # camera, screen, button, AI, with advice if one fails
sudo systemctl start thermal-helmet
```

## Use it

- **Short press:** boxes on or off. **Hold 1 second:** next look (grey, red, glow). Both are remembered.
- **Hold 5 seconds, then let go when it says so:** turns the Pi off safely. Wait until no green light is on (a Pi 5 then shows red), then unplug. No phone or WiFi needed.
- A sure box (60% or more) shows at once. A weaker one must be seen in 2 of the last 3 checks. A box goes after 2 missed checks.

## When something goes wrong in the woods

![The warning screens](warnings.png)

| You see | What happened | What it does by itself | What you can do |
|---|---|---|---|
| NO CAMERA | Cable loose, or the camera stopped | Looks again every second | Push the USB plug in |
| BACKUP AI | The main AI failed | Uses the small, faster AI (sees less far) | Nothing; restart after the game |
| NO AI, warm spots | Both AIs failed | Blue "warm" boxes on anything warm | Expect many wrong boxes |
| FLAT PICTURE | Water or fog on the lens, or thick fog | Keeps going | Wipe the lens gently |
| WARM GROUND | Ground is about as warm as people | Keeps going | Don't count on the boxes |
| NO TEMPERATURES | The camera's readings make no sense | Uses the camera's own grey picture | Unplug the camera, plug it back in |
| PI HOT | Over 80 C | The AI rests between looks | Open the box's vents, get out of the sun |
| LOW POWER | The bank or cable gives too little | Keeps going | Change the cable or bank |
| Black screen | Crash, freeze or a loose wire | Restarts: 2 s after a crash, about 30 s after a freeze | Wait a minute, then unplug and replug the power |

A wet or jammed button can't turn the Pi off: a press longer than 15 seconds is ignored.

**Not covered:** there is one camera, one screen and one battery, so if one of them breaks, the view is gone. You must be able to play without it: lift the eyepiece and use your own eyes. Nothing here is waterproof, and thermal can't see through glass.

**SD card:** pulling the power early can damage its files. Once everything works, turn on the "Overlay File System" in `sudo raspi-config` (Performance Options). It protects the card, but button choices are then forgotten at power-off. A second, copied SD card in your bag is the best spare part.

## Settings

**Without WiFi:** turn the Pi off, put its SD card in any PC, and make a text file called `helmet.txt` on the small drive that shows up (`bootfs`), for example with the line `mhz = 12`. It wins over the other file.

**On the Pi itself:** edit `my_settings.txt` (made by the setup), then run `sudo systemctl restart thermal-helmet`. Options typed after `./run_on_pi.sh` win over the file.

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

It finds people, not opponents. It hasn't been run on a real Pi or a real TC001 yet. It has run on emulated Pi 4 and Pi 5 processors, and in a full rehearsal with a pretend camera and screen (`tests/rehearsal.py`).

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
