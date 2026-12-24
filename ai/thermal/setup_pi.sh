#!/bin/bash
# Run once on the Pi, with internet. Then restart the Pi.
set -e
cd "$(dirname "$0")"
sudo raspi-config nonint do_spi 0                      # turn on the screen's connection
sudo apt-get update
sudo apt-get install -y python3-venv python3-spidev python3-gpiozero python3-lgpio v4l-utils
python3 -m venv --system-site-packages env
source env/bin/activate
pip install ultralytics ncnn
yolo export model=thermal_people.pt format=ncnn imgsz=320   # the faster version for the Pi
echo "Done. Restart the Pi, plug in the camera, then run ./run_on_pi.sh"
