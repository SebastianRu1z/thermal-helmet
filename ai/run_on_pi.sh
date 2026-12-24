#!/bin/bash
# Keeps the person finder running for the whole game. Stop it with Ctrl+C.
cd "$(dirname "$0")" || exit 1
source ai/bin/activate
trap 'exit 0' INT TERM
# Make the faster Pi version of the model the first time.
[ -d night_people_ncnn_model ] || yolo export model=night_people.pt format=ncnn imgsz=320
while true; do
  python person_finder.py --picam --button 17 --fullscreen --size 320 --model night_people_ncnn_model "$@"
  echo "It stopped. Starting again in 2 seconds..."
  sleep 2
done
