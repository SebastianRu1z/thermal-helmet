#!/bin/bash
# Run once on the Pi, with internet. Then restart the Pi. Safe to run again.
set -e
cd "$(dirname "$0")"
if [ "$EUID" = 0 ]; then echo "Run this without sudo. It asks for your password when needed."; exit 1; fi
if [ "$(dpkg --print-architecture)" != arm64 ]; then
  echo "The AI needs the 64-bit Raspberry Pi OS. Put that on the SD card first."; exit 1
fi

sudo raspi-config nonint do_spi 0                      # turn on the screen's connection
sudo usermod -aG video,spi,gpio "$USER"                # let this user use the camera and the pins
sudo apt-get update
sudo apt-get install -y python3-venv python3-spidev python3-gpiozero python3-lgpio v4l-utils libgl1 libglib2.0-0

export TMPDIR=/var/tmp                                 # /tmp can be too small for these downloads
python3 -m venv --system-site-packages env
source env/bin/activate
# The normal torch download brings gigabytes of graphics card files that a Pi can't use.
pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
if ! python -c "import torch; torch.nn.Conv2d(3, 8, 3)(torch.rand(1, 3, 64, 64))"; then
  echo "This version of torch doesn't run on this Pi. If it said 'Illegal instruction', an older"
  echo "torch may work. Install one by hand in env/, then run this again."; exit 1
fi
pip install ultralytics ncnn
python thermal_view.py --export                        # the faster AI, at the size in my_settings.txt

# Start at power-on, and again if it ever crashes
sed -e "s|USER_HERE|$USER|g" -e "s|FOLDER_HERE|$PWD|g" thermal-helmet.service |
  sudo tee /etc/systemd/system/thermal-helmet.service > /dev/null
sudo systemctl daemon-reload
sudo systemctl enable thermal-helmet
echo "Done. Plug in the camera and restart the Pi (sudo reboot). The view starts by itself."
