"""Person finder: keeps drawing boxes and a confidence % around people in live video.

Laptop webcam:      python person_finder.py
A photo or video:   python person_finder.py --source game.mp4
Raspberry Pi:       ./run_on_pi.sh   (starts it and restarts it if it ever stops)
  First time on the Pi, in this folder:
    python3 -m venv --system-site-packages ai
    source ai/bin/activate && pip install ultralytics ncnn

Keys:  D = day (color)   N = night (IR, black and white)   A = automatic   Q = quit
On the helmet, a push button from GPIO 17 to ground steps through the same modes.

It finds PEOPLE. It cannot tell a teammate from an opponent, and it will miss some.
"""
import argparse
import threading
import time
from pathlib import Path

import cv2
from ultralytics import YOLO

PERSON = 0         # "person" is class 0 in the model
BOX_LIFE = 0.6     # seconds an old box stays before it is dropped
STUCK_AFTER = 3.0  # seconds without an answer before "AI STOPPED" shows
MODES = ["auto", "day", "night"]


class Camera:
    """A live camera that is reopened if it drops out, or a video file that ends."""

    def __init__(self, args):
        self.args = args
        self.live = args.picam or args.source.isdigit()
        self.cam = None
        self.open()

    def open(self):
        if self.args.picam:
            from picamera2 import Picamera2  # comes with Raspberry Pi OS
            self.cam = Picamera2()
            # picamera2's "RGB888" is stored in the blue-green-red order OpenCV wants
            self.cam.configure(self.cam.create_video_configuration(
                main={"size": (640, 480), "format": "RGB888"}))
            self.cam.start()
            return
        source = int(self.args.source) if self.args.source.isdigit() else self.args.source
        self.cam = cv2.VideoCapture(source)
        self.cam.set(cv2.CAP_PROP_BUFFERSIZE, 1)  # skip old pictures to cut delay
        if not self.cam.isOpened() and not self.live:
            raise SystemExit(f"Could not open {self.args.source!r}.")

    def read(self):
        if self.args.picam:
            return self.cam.capture_array()
        ok, frame = self.cam.read()
        while not ok and self.live:
            print("Camera dropped out, trying again...")
            self.cam.release()
            time.sleep(1)
            self.open()
            ok, frame = self.cam.read()
        return frame if ok else None


class DayNight:
    """Day keeps the color. Night uses black and white and lifts dark areas."""

    def __init__(self, mode):
        self.mode, self.night = mode, mode == "night"
        self.votes = 0
        self.lift = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))

    def step(self):
        self.mode = MODES[(MODES.index(self.mode) + 1) % len(MODES)]

    def __call__(self, frame):
        """Return the picture to show and the picture for the AI."""
        if self.mode != "auto":
            self.night = self.mode == "night"
        else:  # little color, or very dark, means the scene is lit by IR
            small = cv2.cvtColor(cv2.resize(frame, (64, 48)), cv2.COLOR_BGR2HSV)
            _, color, light, _ = cv2.mean(small)
            looks_night = color < 25 or light < 45
            self.votes = self.votes + 1 if looks_night != self.night else 0
            if self.votes > 30:  # about 1 second, so it doesn't flicker
                self.night, self.votes = looks_night, 0
        if not self.night:
            return frame.copy(), frame.copy()
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        show, plain = (cv2.cvtColor(g, cv2.COLOR_GRAY2BGR) for g in (self.lift.apply(gray), gray))
        return show, plain  # in tests, brightening helped the eye but not the AI


def find_people(model, frame, args):
    """Return a list of (x1, y1, x2, y2, confidence)."""
    result = model.predict(frame, classes=[PERSON], conf=args.conf,
                           imgsz=args.size, verbose=False)[0]
    return [(*map(int, box.xyxy[0].tolist()), float(box.conf[0]))
            for box in result.boxes]


def write(frame, text, at, scale=0.7):
    for color, thick in ((0, 0, 0), 5), ((255, 255, 255), 2):
        cv2.putText(frame, text, at, cv2.FONT_HERSHEY_SIMPLEX, scale, color, thick)


def draw(frame, people, note=""):
    for x1, y1, x2, y2, conf in people:
        cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 0, 0), 4)
        cv2.rectangle(frame, (x1, y1), (x2, y2), (255, 255, 255), 2)
        write(frame, f"person {conf:.0%}", (x1, max(y1 - 8, 20)))
    if note:
        write(frame, note, (8, frame.shape[0] - 10), 0.5)
    return frame


class Finder(threading.Thread):
    """Runs the detector nonstop on the newest picture, so the video stays smooth."""

    def __init__(self, model, args):
        super().__init__(daemon=True)
        self.model, self.args = model, args
        self.lock, self.wake = threading.Lock(), threading.Event()
        self.frame, self.people, self.ms = None, [], 0.0
        self.when = 0.0
        self.alive_at = time.time() + 30  # loading the model takes a while

    def give(self, frame):
        with self.lock:
            self.frame = frame
        self.wake.set()

    def latest(self):
        """Return (people, milliseconds per picture, is it working)."""
        now = time.time()
        with self.lock:
            fresh = now - self.when < BOX_LIFE + self.ms / 1000
            return (self.people if fresh else []), self.ms, now - self.alive_at < STUCK_AFTER

    def run(self):
        while True:
            self.wake.wait()
            self.wake.clear()
            with self.lock:
                frame = self.frame
            start = time.time()
            try:
                people = find_people(self.model, frame, self.args)
            except Exception as problem:  # one bad picture must not end the search
                print("Skipped a picture:", problem)
                continue
            with self.lock:
                self.people, self.when = people, time.time()
                self.ms, self.alive_at = (self.when - start) * 1000, self.when


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--source", default="0", help="camera number, photo or video file")
    p.add_argument("--picam", action="store_true", help="use the Raspberry Pi camera")
    p.add_argument("--mode", choices=MODES, default="auto", help="day, night or auto")
    p.add_argument("--conf", type=float, default=0.35, help="lowest confidence to show, 0 to 1")
    p.add_argument("--size", type=int, default=640, help="320 is faster, 640 sees farther")
    p.add_argument("--model", default=str(Path(__file__).with_name("night_people.pt")))
    p.add_argument("--button", type=int, help="GPIO number of the mode button")
    p.add_argument("--fullscreen", action="store_true", help="fill the eyepiece screen")
    p.add_argument("--save", help="save a photo's result to this file instead of showing it")
    args = p.parse_args()

    model = YOLO(args.model, task="detect")
    look = DayNight(args.mode)

    if Path(args.source).suffix.lower() in {".jpg", ".jpeg", ".png"}:
        frame = cv2.imread(args.source)
        if frame is None:
            raise SystemExit(f"Could not read {args.source!r}.")
        frame, plain = look(frame)
        people = find_people(model, plain, args)
        for person in people:
            print(f"person {person[4]:.0%} at {person[:4]}")
        draw(frame, people)
        if args.save:
            cv2.imwrite(args.save, frame)
        else:
            cv2.imshow("person finder", frame)
            cv2.waitKey(0)
        return

    if args.button is not None:
        from gpiozero import Button  # comes with Raspberry Pi OS
        button = Button(args.button, bounce_time=0.05)
        button.when_pressed = look.step

    camera = Camera(args)
    finder = Finder(model, args)
    finder.start()
    if args.fullscreen:
        cv2.namedWindow("person finder", cv2.WINDOW_NORMAL)
        cv2.setWindowProperty("person finder", cv2.WND_PROP_FULLSCREEN,
                              cv2.WINDOW_FULLSCREEN)
    while True:
        frame = camera.read()
        if frame is None:
            break
        frame, plain = look(frame)
        finder.give(plain)
        people, ms, working = finder.latest()
        view = "NIGHT" if look.night else "DAY"
        state = f"AI on {ms:.0f} ms" if working else "AI STOPPED"
        cv2.imshow("person finder", draw(frame, people, f"{view} ({look.mode})  {state}"))
        key = cv2.waitKey(1) & 0xFF
        if key == ord("q"):
            break
        if key in map(ord, "dna"):
            look.mode = {"d": "day", "n": "night", "a": "auto"}[chr(key)]
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
