"""Thermal helmet view: shows the Topdon TC001's heat picture and boxes the people in it.

On the Pi:            ./run_on_pi.sh            (starts it, and restarts it if it stops)
On a laptop:          python thermal_view.py --camera 0
A video or a photo:   python thermal_view.py --source game.mp4

Keys: B = boxes on/off   Q = quit.  On the helmet, the button on GPIO 17 does the same as B.
It finds PEOPLE. It can't tell a teammate from an opponent, and it will miss some.
"""
import argparse
import threading
import time
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
WIDE, HIGH = 256, 192     # what the TC001's sensor sees
BOX_LIFE = 0.5            # seconds a box stays without being seen again
STUCK_AFTER = 4.0         # seconds without an answer before "AI STOPPED" shows


def split_raw(raw):
    """TC001 raw frame -> temperatures in Celsius. The lower half holds the real readings."""
    raw = np.frombuffer(raw.tobytes(), np.uint8)
    if raw.size != WIDE * HIGH * 2 * 2:
        return None
    lower = raw.reshape(HIGH * 2, WIDE, 2)[HIGH:]
    return lower.copy().view("<u2")[..., 0].astype(np.float32) / 64 - 273.15


def to_grey(heat, least=1.0):
    """Coldest = black, hottest = white, the same way the AI's training pictures were made.
    `least` stops a flat scene (a plain wall) from turning into boosted noise."""
    low, high = np.percentile(heat, (0.5, 99.7))
    if high - low < least:
        middle = (high + low) / 2
        low, high = middle - least / 2, middle + least / 2
    return np.clip((heat - low) * 255 / (high - low), 0, 255).astype(np.uint8)


class Source:
    """The thermal camera (reopened if it drops out), or a video/photo for testing."""

    def __init__(self, args):
        self.args, self.live, self.cap = args, args.source is None, None
        self.still = None
        self.has_temperatures = False
        if args.source and Path(args.source).suffix.lower() in {".jpg", ".jpeg", ".png"}:
            self.still = cv2.imread(args.source)
            if self.still is None:
                raise SystemExit(f"Could not read {args.source!r}.")
        else:
            self.open()

    def open(self):
        if not self.live:
            self.cap = cv2.VideoCapture(self.args.source)
            if not self.cap.isOpened():
                raise SystemExit(f"Could not open {self.args.source!r}.")
            return
        where = self.args.camera
        self.cap = cv2.VideoCapture(int(where) if where.isdigit() else where, cv2.CAP_V4L2)
        self.cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"YUYV"))
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, WIDE)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, HIGH * 2)
        self.cap.set(cv2.CAP_PROP_CONVERT_RGB, 0)   # leave the bytes alone or the temperatures are lost
        self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

    def read(self):
        """Return (grey picture, hottest spot in C or None), or (None, None) at the end of a video."""
        if self.still is not None:
            return self.plain(self.still), None
        while True:
            ok, raw = self.cap.read()
            if ok:
                heat = split_raw(raw) if self.live else None
                self.has_temperatures = heat is not None
                if heat is not None:
                    return self.turn(to_grey(heat, self.args.least)), float(heat.max())
                if self.live and raw.ndim == 3 and raw.shape[2] == 2:   # picture-only mode
                    return self.turn(to_grey(raw[..., 0].astype(np.float32))), None
                if not self.live:
                    return self.plain(raw), None
                print(f"Not a TC001 picture (shape {raw.shape}). Is --camera right?")
            elif not self.live:
                return None, None
            print("Camera dropped out, trying again...")
            self.cap.release()
            time.sleep(1)
            self.open()

    def plain(self, picture):
        grey = cv2.cvtColor(picture, cv2.COLOR_BGR2GRAY) if picture.ndim == 3 else picture
        return self.turn(to_grey(cv2.resize(grey, (WIDE, HIGH), interpolation=cv2.INTER_AREA).astype(np.float32)))

    def turn(self, grey):
        return np.ascontiguousarray(np.rot90(grey, -self.args.rotate // 90)) if self.args.rotate else grey


class Finder(threading.Thread):
    """Looks for people nonstop in the newest picture, so the video never waits for it."""

    def __init__(self, args):
        super().__init__(daemon=True)
        from ultralytics import YOLO
        self.model, self.args = YOLO(args.model, task="detect"), args
        self.lock, self.wake = threading.Lock(), threading.Event()
        self.grey, self.people, self.when, self.ms = None, [], 0.0, 0.0
        self.alive_at = time.time() + 60            # loading takes a while on the Pi

    def look(self, grey):
        r = self.model.predict(cv2.cvtColor(grey, cv2.COLOR_GRAY2BGR), imgsz=self.args.size,
                               conf=self.args.conf, classes=[0], verbose=False)[0]
        return [(*b, c) for b, c in zip(r.boxes.xyxyn.tolist(), r.boxes.conf.tolist())]

    def give(self, grey):
        with self.lock:
            self.grey = grey
        self.wake.set()

    def latest(self):
        now = time.time()
        with self.lock:
            fresh = now - self.when < BOX_LIFE + self.ms / 1000
            return (self.people if fresh else []), self.ms, now - self.alive_at < STUCK_AFTER

    def run(self):
        while True:
            self.wake.wait()
            self.wake.clear()
            with self.lock:
                grey = self.grey
            start = time.time()
            try:
                people = self.look(grey)
            except Exception as problem:            # one bad picture must not end the search
                print("Skipped a picture:", problem)
                continue
            with self.lock:
                self.people, self.when = people, time.time()
                self.ms, self.alive_at = (self.when - start) * 1000, self.when


class Eyepiece:
    """Waveshare 2 inch screen (ST7789, 240x320) wired straight to the Pi's pins."""

    def __init__(self, mhz):
        import spidev
        from gpiozero import OutputDevice, PWMLED
        self.dc, self.reset, self.light = OutputDevice(25), OutputDevice(27), PWMLED(18)
        self.spi = spidev.SpiDev()
        self.spi.open(0, 0)
        self.spi.max_speed_hz, self.spi.mode = int(mhz * 1e6), 0
        for level, wait in ((1, .05), (0, .05), (1, .15)):
            self.reset.value = level
            time.sleep(wait)
        for command, data, wait in ((0x01, [], .15), (0x11, [], .15), (0x3A, [0x55], 0), (0x36, [0x70], 0),
                                    (0x21, [], 0), (0x13, [], 0), (0x29, [], .05)):
            self.send(command, data)
            time.sleep(wait)
        self.light.value = 0.6

    def send(self, command, data=()):
        self.dc.off()
        self.spi.writebytes2([command])
        if len(data):
            self.dc.on()
            self.spi.writebytes2(data)

    @staticmethod
    def pack(picture):
        """320x240 blue-green-red picture -> the 16-bit colour the screen wants."""
        b, g, r = (picture[..., i].astype(np.uint16) for i in range(3))
        return (((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3)).astype(">u2").tobytes()

    def show(self, picture):
        self.send(0x2A, [0, 0, 1, 63])              # 320 across
        self.send(0x2B, [0, 0, 0, 239])             # 240 down
        self.send(0x2C, self.pack(picture))


def draw(grey, people, note, wide=320, high=240):
    """The picture for the eye: heat in grey, boxes in green."""
    h, w = grey.shape
    fit = min(wide / w, high / h)
    size = round(w * fit), round(h * fit)
    left, top = (wide - size[0]) // 2, (high - size[1]) // 2
    out = np.zeros((high, wide, 3), np.uint8)
    out[top:top + size[1], left:left + size[0]] = cv2.cvtColor(
        cv2.resize(grey, size, interpolation=cv2.INTER_CUBIC), cv2.COLOR_GRAY2BGR)
    for x1, y1, x2, y2, sure in people:
        a = round(left + x1 * size[0]), round(top + y1 * size[1])
        b = round(left + x2 * size[0]), round(top + y2 * size[1])
        cv2.rectangle(out, a, b, (0, 0, 0), 3)
        cv2.rectangle(out, a, b, (60, 255, 60), 1)
        write(out, f"{sure:.0%}", (a[0], max(a[1] - 4, 12)), (60, 255, 60))
    if note:
        write(out, note, (4, high - 6), (255, 255, 255))
    return out


def write(picture, text, at, color):
    for c, thick in ((0, 0, 0), 3), (color, 1):
        cv2.putText(picture, text, at, cv2.FONT_HERSHEY_SIMPLEX, 0.42, c, thick, cv2.LINE_AA)


def settings(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--camera", default="0", help="camera number or a path like /dev/video0")
    p.add_argument("--source", help="test with a video or photo instead of the camera")
    p.add_argument("--rotate", type=int, choices=(0, 90, 180, 270), default=0, help="turn the picture clockwise")
    p.add_argument("--conf", type=float, default=0.35, help="lowest confidence to show, 0 to 1")
    p.add_argument("--size", type=int, default=320, help="AI picture size; must match the exported model")
    p.add_argument("--model", default=str(HERE / "thermal_people.pt"))
    p.add_argument("--least", type=float, default=4.0, help="smallest temperature range to stretch, in C")
    p.add_argument("--button", type=int, help="GPIO number of the boxes on/off button")
    p.add_argument("--eyepiece", action="store_true", help="show on the wired screen instead of a window")
    p.add_argument("--mhz", type=float, default=24, help="screen wire speed; lower it if the picture glitches")
    p.add_argument("--save", help="save the result of a photo, or a whole test video, to this file")
    return p.parse_args(argv)


def main():
    args = settings()
    source, finder, boxes = Source(args), Finder(args), {"on": True}

    def flip():
        boxes["on"] = not boxes["on"]

    if source.still is not None:
        grey, _ = source.read()
        people = finder.look(grey)
        for x1, y1, x2, y2, sure in people:
            print(f"person {sure:.0%}")
        cv2.imwrite(args.save or "result.png", draw(grey, people, "", 640, 480))
        return
    if args.save:                                   # test video: check every picture, no hurry
        out = cv2.VideoWriter(args.save, cv2.VideoWriter_fourcc(*"mp4v"), 25, (640, 480))
        while (grey := source.read()[0]) is not None:
            out.write(draw(grey, finder.look(grey), "", 640, 480))
        out.release()
        return

    if args.button is not None:
        from gpiozero import Button
        button = Button(args.button, bounce_time=0.05)
        button.when_pressed = flip
    screen = Eyepiece(args.mhz) if args.eyepiece else None
    finder.start()
    while True:
        grey, hottest = source.read()
        if grey is None:
            break
        finder.give(grey)
        people, ms, working = finder.latest()
        note = (f"AI {1000 / max(ms, 1):.0f}/s" if ms else "AI starting") if working else "AI STOPPED"
        note = note if boxes["on"] or not working else "boxes off"
        if hottest is not None:
            note += f"  max {hottest:.0f}C"
        picture = draw(grey, people if boxes["on"] else [], note)
        if screen:
            screen.show(picture)
            continue
        cv2.imshow("thermal", cv2.resize(picture, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC))
        key = cv2.waitKey(1) & 0xFF
        if key == ord("q"):
            break
        if key == ord("b"):
            flip()


if __name__ == "__main__":
    main()
