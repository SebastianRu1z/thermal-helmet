#!/bin/bash
# Runs the thermal view on the eyepiece. Stop with Ctrl+C.
# Extra options pass through, for example:  ./run_on_pi.sh --rotate 180 --mhz 16
cd "$(dirname "$0")" || exit 1
source env/bin/activate || { echo "Run ./setup_pi.sh first."; exit 1; }
export YOLO_OFFLINE=true YOLO_AUTOINSTALL=false     # no internet on the field: never try to download
# Only one copy at a time can use the camera and the screen.
if [ -z "$HELMET_SERVICE" ] && systemctl is-active --quiet thermal-helmet; then
  echo "The helmet view is already running. Stop it first:  sudo systemctl stop thermal-helmet"
  exit 1
fi
exec python thermal_view.py --eyepiece --model thermal_people_ncnn_model "$@"
