# Person finder

Draws a box and a confidence % around people in normal or infrared video.

**It does not work on thermal pictures.** It was trained on normal photos and simulated infrared ones. The thermal version still has to be written.

    pip install -r requirements.txt
    python person_finder.py                    # laptop webcam
    python person_finder.py --source game.mp4  # a video file

On a Pi, follow the notes at the top of `person_finder.py`, then run `./run_on_pi.sh`.

It has not been run on a real Pi, a live camera or real infrared footage yet. It can't tell teammates from opponents.
