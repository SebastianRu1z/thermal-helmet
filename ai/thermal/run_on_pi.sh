#!/bin/bash
# Runs the thermal view for the whole game and restarts it if it ever stops. Stop with Ctrl+C.
# Extra options pass through, for example:  ./run_on_pi.sh --rotate 90 --mhz 16
cd "$(dirname "$0")" || exit 1
source env/bin/activate || { echo "Run ./setup_pi.sh first."; exit 1; }
trap 'exit 0' INT TERM
while true; do
  python thermal_view.py --eyepiece --button 17 --model thermal_people_ncnn_model "$@"
  echo "It stopped. Starting again in 2 seconds..."
  sleep 2
done
