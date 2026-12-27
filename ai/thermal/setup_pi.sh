#!/bin/bash
# Run once on the Pi. Then restart it. Safe to run again.
# Works without internet if the "offline" folder from the helmet zip is next to this file.
set -e
cd "$(dirname "$0")"
if [ "$EUID" = 0 ]; then echo "Run this without sudo. It asks for your password when needed."; exit 1; fi
if [ "$(dpkg --print-architecture)" != arm64 ]; then
  echo "The AI needs the 64-bit Raspberry Pi OS. Put that on the SD card first."; exit 1
fi

sudo raspi-config nonint do_spi 0                      # turn on the screen's connection
sudo usermod -aG video,spi,gpio "$USER"                # let this user use the camera and the pins

# The pin libraries and Python tools. The normal Raspberry Pi OS (not "Lite") already has them.
if ! python3 -c "import spidev, gpiozero, lgpio, ensurepip" 2>/dev/null; then
  if ! (sudo apt-get update && sudo apt-get install -y python3-venv python3-spidev python3-gpiozero python3-lgpio); then
    echo "Some parts are missing and there is no internet. Use the normal 64-bit Raspberry Pi OS, not Lite,"
    echo "or connect to WiFi just this once."; exit 1
  fi
fi

export TMPDIR=/var/tmp                                 # /tmp can be too small for these files
rm -rf env
python3 -m venv --system-site-packages env
source env/bin/activate
packs="offline/py$(python -c 'import sys; print("%d%d" % sys.version_info[:2])')"
if [ -d "$packs" ]; then
  echo "Installing from the offline folder (no internet needed)..."
  pip install --no-index --no-deps --ignore-installed "$packs"/*.whl offline/any/*.whl
else
  pip install --no-deps --ignore-installed ncnn opencv-python-headless numpy
fi
python -c "import ncnn, cv2, numpy, spidev, gpiozero"  # stops here if one can't run
python tests/test_backups.py 2>&1 | tail -3            # tries every backup with a pretend camera and screen

# The helmet button may turn the Pi off, and nothing else
echo "$USER ALL=(root) NOPASSWD: /usr/sbin/poweroff" > /var/tmp/helmet-off
sudo visudo -cf /var/tmp/helmet-off > /dev/null
sudo install -m 440 -o root -g root /var/tmp/helmet-off /etc/sudoers.d/helmet-off
rm /var/tmp/helmet-off

# Start at power-on, and again if it crashes or freezes
sed -e "s|USER_HERE|$USER|g" -e "s|FOLDER_HERE|$PWD|g" thermal-helmet.service |
  sudo tee /etc/systemd/system/thermal-helmet.service > /dev/null
# If the whole Pi freezes, its hardware watchdog restarts it after about 14 seconds
sudo mkdir -p /etc/systemd/system.conf.d
printf '[Manager]\nRuntimeWatchdogSec=14\n' | sudo tee /etc/systemd/system.conf.d/helmet-watchdog.conf > /dev/null
sudo systemctl daemon-reload
sudo systemctl enable thermal-helmet
echo "Done. Plug in the camera and restart the Pi (sudo reboot). The view starts by itself, with or without WiFi."
