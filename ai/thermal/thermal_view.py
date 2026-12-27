"""Thermal helmet view: shows the Topdon TC001's heat picture and boxes the people in it.

On the Pi:            ./run_on_pi.sh            (setup_pi.sh also makes it start at power-on)
Test each part:       ./run_on_pi.sh --check
On a laptop:          python thermal_view.py --camera 0
A video or a photo:   python thermal_view.py --source game.mp4

Helmet button: short press = boxes on/off, hold 1 second = next color look,
               hold 5 seconds and let go = turn the Pi off safely.
Laptop keys:   B = boxes on/off   C = next color look   Q = quit
It finds PEOPLE. It can't tell a teammate from an opponent, and it will miss some.

Three things run side by side, so a slow one never holds up the others:
    Camera (thread)  keeps only the newest picture
    Finder (thread)  the AI, looks at the newest picture when it is done with the last one
    main loop        draws the newest picture and the newest boxes on the screen

It never uses a network. What it does when something fails (tests/test_backups.py tries each one):
    camera unplugged or frozen   says NO CAMERA, keeps looking for it, carries on when it is back
    temperatures are garbage     uses the camera's own picture instead
    AI fails or hangs            a smaller AI takes over, and after that plain warm spots (no AI)
    screen connection fails      sets the screen up again
    Pi too hot                   the AI rests between looks; the video goes on
    program crashes or freezes   systemd starts it again, and after 2 quick crashes in a row with the backup AI;
                                 if the whole Pi freezes, it restarts itself
"""
import argparse
import os
import signal
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

os.environ.setdefault("OPENCV_VIDEOIO_V4L_SELECT_TIMEOUT", "3")   # give up on a silent camera after 3 s, not 10
import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
SETTINGS = HERE / "my_settings.txt"
SAVED = ("camera", "rotate", "conf", "size", "colors", "boxes", "button", "mhz", "light")   # in the file
LOOKS = ("grey", "red", "glow")
TC001 = "0bda:5830"       # the camera's USB id
WIDE, HIGH = 256, 192     # what the TC001's sensor sees
LOST_AFTER = 2.0          # seconds without a picture before "NO CAMERA" (its shutter pause should be shorter)
BOX_LIFE = 0.5            # seconds the boxes stay if the AI gives no new answer at all
SURE = 0.6                # a new box this sure shows at once; a weaker one must be seen twice
FROZEN_AFTER = 4.0        # seconds of exactly the same raw picture before the camera is reopened (real ones have noise)
TOO_HOT = 80              # C: the Pi starts to slow itself down here
CRASHES = Path("/dev/shm/helmet_crashes")         # counts quick crashes in a row; in memory, so a restart clears it
CARD_FILES = (Path("/boot/firmware/helmet.txt"), Path("/boot/helmet.txt"))   # settings any PC can edit on the SD card
STUCK_AFTER = 4.0         # seconds the AI may take on one picture before "AI STOPPED" shows


def split_raw(raw):
    """TC001 raw frame -> temperatures in Celsius. The lower half holds the real readings."""
    raw = np.frombuffer(raw.tobytes(), np.uint8)
    if raw.size != WIDE * HIGH * 2 * 2:
        return None
    lower = raw.reshape(HIGH * 2, WIDE, 2)[HIGH:]
    return lower.copy().view("<u2")[..., 0].astype(np.float32) / 64 - 273.15


def to_grey(heat, least=1.0, real=False):
    """Coldest = black, hottest = white, the same way the AI's training pictures were made.
    `least` stops a flat scene (a plain wall) from turning into boosted noise."""
    low, middle, high = np.percentile(heat, (0.5, 50, 99.7))
    if real:                          # real temperatures: spend the greys where people are
        low = max(low, middle - 20)   # a very cold sky must not squash everything else
        if middle < 38:
            high = min(high, 45)      # nor an engine or a fire: people are never this hot
    if high - low < least:
        middle = (high + low) / 2
        low, high = middle - least / 2, middle + least / 2
    return np.clip((heat - low) * 255 / (high - low), 0, 255).astype(np.uint8)


def scene_warning(heat):
    """What the weather or the lens does to the picture, in a few words. Empty when all is well."""
    low, middle, high = np.percentile(heat, (1, 50, 99))
    if high - low < 1.5:
        return "FLAT PICTURE: wipe lens? fog?"      # water on the lens, fog, or a wall right in front
    if 28 <= middle <= 40:
        return "WARM GROUND: AI misses more"        # people hardly stand out from what is behind them
    return ""


def find_camera(folder="/sys/class/video4linux"):
    """Look through Linux's list of video devices for the TC001's USB id. Returns /dev/videoN or None."""
    for node in sorted(Path(folder).glob("video*")):
        usb = (node / "device").resolve().parent
        try:
            name = (usb / "idVendor").read_text().strip() + ":" + (usb / "idProduct").read_text().strip()
            # One camera makes several nodes. Number 0 gives pictures, the others only extra data.
            if name == TC001 and (node / "index").read_text().strip() == "0":
                return "/dev/" + node.name
        except OSError:               # not a USB device, or unplugged this very moment
            continue
    return None


class Source:
    """The thermal camera (found again if it drops out), or a video/photo for testing."""

    def __init__(self, args):
        self.args, self.live, self.cap = args, args.source is None, None
        self.still, self.said = None, None
        self.has_temperatures = False
        self.warning = ""
        self.last, self.changed = None, time.monotonic()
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
        where = find_camera() if self.args.camera == "auto" else self.args.camera
        if where is None:
            self.cap = None
            return
        self.cap = cv2.VideoCapture(int(where) if where.isdigit() else where,
                                    cv2.CAP_V4L2 if sys.platform == "linux" else cv2.CAP_ANY)
        self.cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"YUYV"))
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, WIDE)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, HIGH * 2)
        self.cap.set(cv2.CAP_PROP_CONVERT_RGB, 0)   # leave the bytes alone or the temperatures are lost
        self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 2)    # a short queue, so pictures can't pile up

    def say(self, text):
        """Print a camera message once, not every second (it all ends up on the SD card)."""
        if text != self.said:
            print(text, flush=True)
        self.said = text

    def frozen(self, raw):
        """True when the camera keeps sending exactly the same picture. Its short shutter pause doesn't count."""
        now = time.monotonic()
        if self.last is None or raw.shape != self.last.shape or not np.array_equal(raw, self.last):
            self.last, self.changed = raw.copy(), now
        return now - self.changed > FROZEN_AFTER

    def own_picture(self, raw):
        """The camera's own grey picture (the upper half of the raw data), for when the temperatures are garbage."""
        data = np.frombuffer(raw.tobytes(), np.uint8)
        upper = data.reshape(HIGH * 2, WIDE, 2)[:HIGH, :, 0].astype(np.float32)
        return upper if upper.std() > 2 else None

    def read(self):
        """Return (grey picture, hottest spot in C or None), or (None, None) at the end of a video."""
        if self.still is not None:
            return self.plain(self.still), None
        while True:
            ok, raw = self.cap.read() if self.cap else (False, None)
            if ok and self.live and self.frozen(raw):
                self.say("The camera is frozen. Opening it again...")
                self.last = None
            elif ok:
                heat = split_raw(raw) if self.live else None
                self.has_temperatures = heat is not None
                if heat is not None and not (-40 < np.median(heat) < 120 and heat.std() > 0):
                    self.has_temperatures, own = False, self.own_picture(raw)
                    if own is None:                 # one broken picture: wait for the next
                        time.sleep(0.01)
                        continue
                    self.say("The temperatures make no sense, so this is the camera's own picture.")
                    self.warning = "NO TEMPERATURES"
                    return self.turn(to_grey(own)), None
                if heat is not None:
                    self.say("Camera is running.")
                    self.warning = scene_warning(heat)
                    return self.turn(to_grey(heat, self.args.least, real=True)), float(heat.max())
                if self.live and raw.ndim == 3 and raw.shape[2] == 2:   # picture-only mode
                    self.say("Camera is running, but without temperatures.")
                    return self.turn(to_grey(raw[..., 0].astype(np.float32))), None
                if not self.live:
                    return self.plain(raw), None
                self.say(f"Not a TC001 picture (shape {raw.shape}). Is --camera right?")
            elif not self.live:
                return None, None
            else:
                self.say("No picture from the camera. Looking for it every second...")
            if self.cap:
                self.cap.release()
            time.sleep(1)
            self.open()

    def plain(self, picture):
        grey = cv2.cvtColor(picture, cv2.COLOR_BGR2GRAY) if picture.ndim == 3 else picture
        return self.turn(to_grey(cv2.resize(grey, (WIDE, HIGH), interpolation=cv2.INTER_AREA).astype(np.float32)))

    def turn(self, grey):
        return np.ascontiguousarray(np.rot90(grey, -self.args.rotate // 90)) if self.args.rotate else grey


class Camera(threading.Thread):
    """Reads the source nonstop and keeps only the newest picture, so the view never lags behind."""

    def __init__(self, source):
        super().__init__(daemon=True)
        self.source, self.news = source, threading.Condition()
        self.grey, self.hottest, self.when = None, None, float("-inf")
        self.count, self.over = 0, False            # pictures so far; True at the end of a test video

    def run(self):
        while not self.over:
            try:
                grey, hottest = self.source.read()
            except Exception as problem:            # a camera fault must not end this thread
                self.source.say(f"Camera problem: {problem}")
                time.sleep(1)
                continue
            with self.news:
                if grey is None:
                    self.over = True
                else:
                    self.grey, self.hottest, self.when = grey, hottest, time.monotonic()
                    self.count += 1
                self.news.notify_all()
            if not self.source.live:
                time.sleep(1 / 25)                  # play a test video at about normal speed

    def newest(self, seen, patience=0.2):
        """Wait a moment for a picture newer than number `seen`. Returns (grey, hottest, number);
        grey is None when the camera has been silent for too long."""
        with self.news:
            self.news.wait_for(lambda: self.count != seen or self.over, patience)
            lost = time.monotonic() - self.when > LOST_AFTER
            return None if lost else self.grey, self.hottest, self.count


class Steady:
    """Stops boxes from blinking on and off. A sure box shows at once, a weaker one when it was seen in
    2 of the last 3 checks, and any box goes after 2 missed checks in a row.
    The "k of the last n" idea is from the MIT-licensed `hae` project (temporal.py); this is our own version."""

    def __init__(self):
        self.held = []                              # each one: [box, last 3 checks (True = seen), showing?]

    @staticmethod
    def apart(a, b):
        """Distance between two box middles, counted in box sizes (the helmet moves, so not in pixels)."""
        size_a, size_b = max(a[2] - a[0], a[3] - a[1]), max(b[2] - b[0], b[3] - b[1])
        if max(size_a, size_b) > 2 * min(size_a, size_b):
            return 9                                # one near, one far: not the same person
        return max(abs(a[0] + a[2] - b[0] - b[2]), abs(a[1] + a[3] - b[1] - b[3])) / 2 / max(size_a, size_b, 1e-6)

    def update(self, people):
        pairs = sorted((self.apart(new, old[0]), i, j) for i, new in enumerate(people)
                       for j, old in enumerate(self.held))
        new_left, old_left = set(range(len(people))), set(range(len(self.held)))
        for distance, i, j in pairs:                # closest pairs first
            if distance < 0.5 and i in new_left and j in old_left:
                self.held[j][0] = people[i]
                self.held[j][1].append(True)
                new_left.remove(i)
                old_left.remove(j)
        for j in old_left:
            self.held[j][1].append(False)
        self.held += [[people[i], [True], False] for i in sorted(new_left)]
        for h in self.held:
            h[1] = h[1][-3:]
            h[2] = h[2] or h[0][4] >= SURE or sum(h[1]) >= 2
        self.held = [h for h in self.held if any(h[1][-2:])]
        return [box for box, _, showing in self.held if showing]


def ai_size(args):
    """The AI's input as [height, width]. A camera mounted sideways needs the two swapped."""
    size = [int(n) for n in str(args.size).split(",")]
    size = size * 2 if len(size) == 1 else size
    return size[::-1] if args.rotate in (90, 270) else size


PI_SHAPES = ((320, 416), (256, 320), (416, 320), (320, 256))   # height, width; the last two are for a turned picture


def export(args):
    """On a laptop, after training: make the small copies of the AI that the Pi runs. The Pi never needs this."""
    import shutil
    import tempfile
    from ultralytics import YOLO
    for h, w in PI_SHAPES:
        with tempfile.TemporaryDirectory() as folder:
            shutil.copy(args.model, folder + "/m.pt")
            YOLO(folder + "/m.pt", task="detect").export(format="ncnn", imgsz=[h, w], half=True)
            target = HERE / "pi_model" / f"{h}x{w}"
            target.mkdir(parents=True, exist_ok=True)
            for name in ("model.ncnn.param", "model.ncnn.bin"):
                shutil.copy(f"{folder}/m_ncnn_model/{name}", target / name)


class PiModel:
    """The AI on the Pi. It uses only the small ncnn library, because torch is huge and crashes on some Pi 4s."""

    def __init__(self, shape, conf):
        import ncnn
        folder = HERE / "pi_model" / f"{shape[0]}x{shape[1]}"
        if not folder.exists():
            made = ", ".join(sorted(f.name.replace("x", ",") for f in (HERE / "pi_model").glob("*x*")))
            raise FileNotFoundError(f"There is no Pi copy of the AI for size {shape[0]},{shape[1]}. Choose from: {made}")
        self.ncnn, self.shape, self.conf, self.net = ncnn, shape, conf, ncnn.Net()
        self.net.opt.num_threads = min(3, os.cpu_count() or 1)    # leave one core for the video
        self.net.load_param(str(folder / "model.ncnn.param"))
        self.net.load_model(str(folder / "model.ncnn.bin"))

    def __call__(self, grey):
        (high, wide), (h, w) = self.shape, grey.shape
        fit = min(wide / w, high / h)               # fit the picture in, and fill what's left with plain grey
        nw, nh = round(w * fit), round(h * fit)
        left, top = round((wide - nw) / 2 - 0.1), round((high - nh) / 2 - 0.1)
        page = np.full((high, wide), 114, np.uint8)
        page[top:top + nh, left:left + nw] = cv2.resize(grey, (nw, nh), interpolation=cv2.INTER_LINEAR)
        given = np.repeat(page[None].astype(np.float32) / 255, 3, axis=0)      # the AI expects 3 colors
        with self.net.create_extractor() as run:
            run.input("in0", self.ncnn.Mat(given).clone())
            answer = np.array(run.extract("out0")[1])                          # 5 rows: x, y, width, height, how sure
        answer = answer[:, answer[4] >= self.conf]
        boxes = [[float(x - bw / 2), float(y - bh / 2), float(bw), float(bh)] for x, y, bw, bh in answer[:4].T]
        keep = cv2.dnn.NMSBoxes(boxes, answer[4].astype(float).tolist(), self.conf, 0.55) if boxes else []
        people = []
        for i in np.array(keep, int).flatten():     # back from the page to the picture, 0 to 1
            x, y, bw, bh = boxes[i]
            corners = (x - left) / nw, (y - top) / nh, (x + bw - left) / nw, (y + bh - top) / nh
            people.append((*(min(max(c, 0.0), 1.0) for c in corners), float(answer[4, i])))
        return people


def warm_spots(grey):
    """The last backup, with no AI: up to 6 warm patches that could be a person. Many will be something else."""
    soft = cv2.GaussianBlur(grey, (0, 0), 1)
    cut = max(cv2.threshold(soft, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[0], float(np.median(soft)) + 25)
    spots = cv2.connectedComponentsWithStats((soft > cut).astype(np.uint8))[2][1:]
    high, wide = grey.shape
    good = [(area, x, y, w, h) for x, y, w, h, area in spots
            if h >= 9 and area > 25 and 0.2 < w / h < 2 and w * h < 0.4 * high * wide]
    return [(x / wide, y / high, (x + w) / wide, (y + h) / high, 0.0) for _, x, y, w, h in sorted(good)[-6:]]


class Finder(threading.Thread):
    """Looks for people nonstop in the newest picture, so the video never waits for it.
    level 0 = the chosen AI, 1 = the small, fast AI, 2 = warm spots without AI."""

    NAMES = ("AI", "BACKUP AI", "NO AI, warm spots")

    def __init__(self, args, level=0):
        super().__init__(daemon=True)
        self.args, self.model, self.level, self.rest = args, None, level, 0.0
        self.lock, self.wake = threading.Lock(), threading.Event()
        self.grey, self.people, self.when, self.ms = None, [], float("-inf"), 0.0
        self.began, self.fails = None, 0            # when it began on a picture; failures in a row

    def load(self):
        """Loading takes a while on the Pi, so it happens here, after the video is already on."""
        if self.level == 2:
            self.model = warm_spots
            return
        if self.args.model == "pi" or self.level == 1:
            shape = (320, 256) if self.args.rotate in (90, 270) else (256, 320)
            self.model = PiModel(shape if self.level else tuple(ai_size(self.args)), self.args.conf)
            return
        from ultralytics import YOLO                # laptop only
        self.model = YOLO(self.args.model, task="detect")

    def look(self, grey):
        """The AI's raw answer for one picture: (left, top, right, bottom, how sure), all 0 to 1."""
        if self.model is None:
            self.load()
        if self.level == 2 or isinstance(self.model, PiModel):
            return self.model(grey)
        r = self.model.predict(cv2.cvtColor(grey, cv2.COLOR_GRAY2BGR), imgsz=ai_size(self.args),
                               conf=self.args.conf, classes=[0], verbose=False)[0]
        return [(*b, c) for b, c in zip(r.boxes.xyxyn.tolist(), r.boxes.conf.tolist())]

    def give(self, grey):
        with self.lock:
            self.grey = grey
        self.wake.set()

    def backup(self):
        """The next one down takes over. A hung thread can't be stopped, so this one is simply left behind."""
        level = min(self.level + 1, 2)
        print(f"{self.NAMES[self.level]} failed. Switching to: {self.NAMES[level]}", flush=True)
        after = Finder(self.args, level)
        after.start()
        return after

    def latest(self):
        """Returns (boxes, milliseconds per picture, is the AI working?)."""
        now = time.monotonic()
        with self.lock:
            fresh = now - self.when < BOX_LIFE + self.ms / 1000
            patience = STUCK_AFTER if self.ms else 120       # the first picture includes loading
            stuck = self.began is not None and now - self.began > patience
            return (self.people if fresh else []), self.ms, not stuck and self.fails < 3

    def run(self):
        steady, said = Steady(), None
        while True:
            self.wake.wait()
            self.wake.clear()
            with self.lock:
                grey, self.began = self.grey, time.monotonic()
            try:
                if self.model is None:
                    self.look(grey)                 # the first picture is slow, so it isn't timed
                start = time.monotonic()
                people = self.look(grey)
            except Exception as problem:            # one bad picture must not end the search
                with self.lock:
                    self.began, self.fails = None, self.fails + 1
                if str(problem) != said:
                    said = str(problem)
                    print("AI problem:", said, flush=True)
                time.sleep(0.5)
                continue
            now = time.monotonic()
            if now - self.when > BOX_LIFE + (now - start):
                steady = Steady()                   # after a pause, old boxes mean nothing
            with self.lock:
                self.people, self.when = steady.update(people), now
                self.ms, self.began, self.fails = max((now - start) * 1000, 0.1), None, 0
            if self.rest:
                time.sleep(self.rest)               # the Pi is too hot: let it cool a little


class Health(threading.Thread):
    """Watches the Pi's own temperature and power, since nobody can log in to it in the woods."""

    def __init__(self):
        super().__init__(daemon=True)
        self.warning, self.hot = "", False

    def read(self):
        """(temperature in C, is the power too low right now?)"""
        heat = int(Path("/sys/class/thermal/thermal_zone0/temp").read_text()) / 1000
        answer = subprocess.run(["vcgencmd", "get_throttled"], capture_output=True, text=True, timeout=5).stdout
        return heat, bool(int(answer.strip().split("=")[1], 16) & 1)

    def run(self):
        while True:
            try:
                heat, weak = self.read()
                self.hot = heat > TOO_HOT - (5 if self.hot else 0)          # cool down 5 C before calling it fine
                self.warning = "LOW POWER: check bank" if weak else f"PI HOT {heat:.0f}C" if self.hot else ""
            except (OSError, ValueError, IndexError, subprocess.SubprocessError):
                self.warning, self.hot = "", False                          # not a Pi, or it can't tell
            time.sleep(3)


def crashes(new=None):
    """How many times in a row the program ended within a minute. Give `new` to change the count."""
    try:
        if new is not None:
            CRASHES.write_text(str(new))
        return int(CRASHES.read_text())
    except (OSError, ValueError):
        return 0


def still_alive():
    """Tells systemd the picture is still moving. Without this for 30 seconds, it restarts the program."""
    where = os.environ.get("NOTIFY_SOCKET")
    if where:
        try:
            with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as s:
                s.sendto(b"WATCHDOG=1", "\0" + where[1:] if where[0] == "@" else where)
        except OSError:
            pass


class Eyepiece:
    """Waveshare 2 inch screen (ST7789, 240x320) wired straight to the Pi's pins."""

    SETUP = ((0x3A, [0x55]), (0x36, [0x70]), (0x21, []), (0x13, []), (0x29, []))   # 16-bit color, sideways, on

    def __init__(self, mhz, light=0.6):
        import spidev
        from gpiozero import OutputDevice, PWMLED
        self.dc, self.reset, self.light = OutputDevice(25), OutputDevice(27), PWMLED(18)
        self.spi, self.speed = spidev.SpiDev(), int(mhz * 1e6)
        self.connect()
        self.restart()
        self.show(message("STARTING"))              # before the light, so no random dots flash up
        self.light.value = light

    def connect(self):
        try:
            self.spi.close()
            self.spi.open(0, 0)
        except OSError as problem:
            raise SystemExit(f"Can't use the screen's connection (SPI): {problem}. Run ./setup_pi.sh, then restart the Pi.")
        self.spi.max_speed_hz, self.spi.mode = self.speed, 0

    def restart(self):
        for level, wait in ((1, .05), (0, .05), (1, .15)):
            self.reset.value = level
            time.sleep(wait)
        for command in (0x01, 0x11):                # restart, wake up
            self.send(command)
            time.sleep(0.15)
        self.set_up()

    def set_up(self):
        for command, data in self.SETUP:
            self.send(command, data)
        self.set_up_at = time.monotonic()

    def off(self):
        """Dark screen, so an old picture can't be mistaken for a live one."""
        self.light.off()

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
        try:
            if time.monotonic() - self.set_up_at > 5:   # a glitch on the long wires can upset the screen,
                self.set_up()                           # so repeat its settings every 5 seconds
            self.send(0x2A, [0, 0, 1, 63])              # 320 across
            self.send(0x2B, [0, 0, 0, 239])             # 240 down
            self.send(0x2C, self.pack(picture))
        except OSError as problem:                      # the connection itself failed: open it again
            print("Screen problem:", problem, flush=True)
            time.sleep(0.5)
            self.connect()
            self.restart()


def paint(grey, colors):
    """The camera itself sends grey. Colors are only paint for the eye; the AI never sees them."""
    if colors == "red":               # cold blue -> green -> yellow -> hot red, like the phone app
        return cv2.applyColorMap(grey, cv2.COLORMAP_JET)
    if colors == "glow":              # cold black -> purple -> orange -> hot white
        return cv2.applyColorMap(grey, cv2.COLORMAP_INFERNO)
    return cv2.cvtColor(grey, cv2.COLOR_GRAY2BGR)


def draw(grey, people, note, wide=320, high=240, colors="grey", warning=""):
    """The picture for the eye, with a box around each person."""
    h, w = grey.shape
    fit = min(wide / w, high / h)
    size = round(w * fit), round(h * fit)
    left, top = (wide - size[0]) // 2, (high - size[1]) // 2
    out = np.zeros((high, wide, 3), np.uint8)
    out[top:top + size[1], left:left + size[0]] = paint(
        cv2.resize(grey, size, interpolation=cv2.INTER_CUBIC), colors)
    mark = (255, 255, 255) if colors != "grey" else (60, 255, 60)     # green would vanish in the colors
    for x1, y1, x2, y2, sure in people:
        a = round(left + x1 * size[0]), round(top + y1 * size[1])
        b = round(left + x2 * size[0]), round(top + y2 * size[1])
        cv2.rectangle(out, a, b, (0, 0, 0), 3)
        color = mark if sure else (255, 200, 120)   # sure 0 = only a warm spot, not the AI's answer
        cv2.rectangle(out, a, b, color, 1)
        write(out, f"{sure:.0%}" if sure else "warm", (a[0], max(a[1] - 4, 12)), color)
    if warning:
        write(out, warning, (4, 14), (0, 200, 255))
    if note:
        write(out, note, (4, high - 6), (255, 255, 255))
    return out


def message(big, small="", wide=320, high=240):
    """A black picture with words in the middle, for when there is nothing else to show."""
    out = np.zeros((high, wide, 3), np.uint8)
    for text, size, thick, y in (big, 1.1, 2, high // 2), (small, 0.5, 1, high // 2 + 32):
        across = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, size, thick)[0][0]
        cv2.putText(out, text, ((wide - across) // 2, y), cv2.FONT_HERSHEY_SIMPLEX, size,
                    (255, 255, 255), thick, cv2.LINE_AA)
    return out


def write(picture, text, at, color):
    """Small text with a black edge. The edge is the same thin text, shifted: thicker letters would be wider."""
    for dx, dy in (-1, 0), (1, 0), (0, -1), (0, 1), (0, 0):
        cv2.putText(picture, text, (at[0] + dx, at[1] + dy), cv2.FONT_HERSHEY_SIMPLEX, 0.42,
                    (0, 0, 0) if dx or dy else color, 1, cv2.LINE_AA)


def between(low, high):
    """An argparse type: a number from low to high."""
    def number(text):
        value = float(text)
        if not low <= value <= high:
            raise ValueError
        return value
    number.__name__ = f"number from {low} to {high}"       # argparse puts this in its error message
    return number


def size(text):
    """An argparse type: "320" for a square, or "height,width". The AI needs multiples of 32."""
    numbers = [int(n) for n in text.split(",")]
    if len(numbers) > 2 or any(n < 32 or n % 32 for n in numbers):
        raise ValueError
    return numbers[0] if len(numbers) == 1 else f"{numbers[0]},{numbers[1]}"


def settings(argv=None, file=None):
    """Defaults, then the settings file (if one is given), then the command line. The last one wins."""
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--camera", default="auto", help="auto finds the TC001; or a number, or a path like /dev/video0")
    p.add_argument("--source", help="test with a video or photo instead of the camera")
    p.add_argument("--rotate", type=int, choices=(0, 90, 180, 270), default=0,
                   help="turn the picture clockwise: 0, 90, 180 or 270")
    p.add_argument("--conf", type=between(0.01, 1), default=0.35, help="lowest confidence to show, 0.01 to 1")
    p.add_argument("--size", type=size, default="320,416",
                   help="AI picture size as height,width: 320,416 sees farther, 256,320 is faster")
    p.add_argument("--model", default=str(HERE / "thermal_people.pt"), help="pi = the small copies for the Pi")
    p.add_argument("--colors", choices=LOOKS, default="grey", help="grey, red (like the phone app) or glow")
    p.add_argument("--boxes", choices=("on", "off"), default="on", help="boxes around people: on or off")
    p.add_argument("--least", type=float, default=4.0, help="smallest temperature range to stretch, in C")
    p.add_argument("--button", type=int, default=17, help="GPIO number of the helmet button")
    p.add_argument("--eyepiece", action="store_true", help="show on the wired screen instead of a window")
    p.add_argument("--mhz", type=between(1, 62), default=24, help="screen wire speed; lower it if the picture glitches")
    p.add_argument("--light", type=between(0.05, 1), default=0.6, help="screen brightness, 0.05 to 1")
    p.add_argument("--check", action="store_true", help="test the camera, screen, button and AI one by one")
    p.add_argument("--export", action="store_true", help="laptop only, after training: make the Pi copies of the AI")
    p.add_argument("--save", help="save the result of a photo, or a whole test video, to this file")
    if file:
        options = {a.dest: a for a in p._actions if a.dest in SAVED}
        if not Path(file).exists():
            save_settings(file, {name: a.default for name, a in options.items()},
                          {name: a.help for name, a in options.items()})
        p.set_defaults(**read_settings(file, options))
        for card in CARD_FILES:                     # helmet.txt on the SD card wins, if there is one
            if card.exists():
                p.set_defaults(**read_settings(card, options))
                break
    return p.parse_args(argv)


def read_settings(file, options):
    """Read "name = value" lines. A bad line is reported and skipped: a typo must not stop the helmet."""
    found = {}
    try:
        lines = Path(file).read_text(errors="replace").splitlines()
    except OSError:
        return found
    for line in lines:
        name, equals, value = (part.strip() for part in line.partition("#")[0].partition("="))
        if not name and not equals:
            continue
        try:
            option = options[name]
            value = (option.type or str)(value)
            if value == "" or option.choices and value not in option.choices:
                raise ValueError
            found[name] = value
        except (KeyError, ValueError):
            print(f"Skipped this line in {Path(file).name}: {line[:60]!r}", flush=True)
    return found


def save_settings(file, changes, notes=None):
    """Change these names in the file and leave the rest, comments too, as it was."""
    file, changes, notes = Path(file), dict(changes), notes or {}
    try:
        lines = file.read_text(errors="replace").splitlines() if file.exists() else [
            "# Helmet settings. Change a value, save, then restart the program.",
            "# Options typed on the command line win over this file."]
        for i, line in enumerate(lines):
            name = line.partition("=")[0].strip()
            if name in changes:
                _, mark, note = line.partition("#")
                lines[i] = f"{name} = {changes.pop(name)}" + (f"  # {note.strip()}" if mark else "")
        for name, value in changes.items():
            lines += ["", f"# {notes[name]}"] if name in notes else []
            lines.append(f"{name} = {value}")
        # Write a new file first, then swap it in: losing power halfway leaves the old one whole.
        new = file.with_suffix(".new")
        with open(new, "w") as f:
            f.write("\n".join(lines) + "\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(new, file)
    except OSError as problem:
        print("Could not save the settings:", problem, flush=True)


class Choices:
    """What the wearer picked with the button. Boxes and color look are remembered in the settings file."""

    OFF, STUCK = 5, 15                              # seconds: let go after 5 = turn off; 15 = a wet or jammed button

    def __init__(self, args, file):
        self.boxes, self.colors, self.file, self.was_held = args.boxes == "on", args.colors, file, False
        self.down, self.turn_off = None, False

    def flip_boxes(self):
        self.boxes = not self.boxes
        save_settings(self.file, {"boxes": "on" if self.boxes else "off"})

    def next_colors(self):
        self.colors = LOOKS[(LOOKS.index(self.colors) + 1) % len(LOOKS)]
        save_settings(self.file, {"colors": self.colors})

    def pressed(self):
        self.down = time.monotonic()

    def seconds(self):
        return time.monotonic() - self.down if self.down else 0

    def ask(self):
        """Words for the screen while the button is held down for long."""
        return "LET GO TO TURN OFF" if self.OFF <= self.seconds() < self.STUCK else ""

    def held(self):                                 # held down for 1 second
        self.was_held, self.before = True, self.colors
        self.next_colors()

    def released(self):                             # a press counts as short only if it wasn't held
        time_down, self.down = self.seconds(), None
        if self.OFF <= time_down < self.STUCK:
            self.turn_off, self.colors = True, self.before          # keep the look from before this press
            save_settings(self.file, {"colors": self.colors})
        elif not self.was_held:
            self.flip_boxes()
        self.was_held = False


def test_file(args):
    """Boxes the people in a photo, or in every picture of a video, and saves the result."""
    source, finder = Source(args), Finder(args)
    if source.still is not None:
        grey, _ = source.read()
        people = finder.look(grey)
        for *_, sure in people:
            print(f"person {sure:.0%}")
        cv2.imwrite(args.save or "result.png", draw(grey, people, "", 640, 480, args.colors))
        return
    out = cv2.VideoWriter(args.save, cv2.VideoWriter_fourcc(*"mp4v"), 25, (640, 480))
    while (grey := source.read()[0]) is not None:
        out.write(draw(grey, finder.look(grey), "", 640, 480, args.colors))
    out.release()


def view(args, choices):
    """The live view: runs until Q, Ctrl+C, or the end of a test video."""
    screen = Eyepiece(args.mhz, args.light) if args.eyepiece else None
    if screen:
        from gpiozero import Button
        button = Button(args.button, bounce_time=0.05, hold_time=1)
        button.when_pressed, button.when_held, button.when_released = choices.pressed, choices.held, choices.released
    ends = crashes() if screen else 0
    if screen:
        crashes(ends + 1)                           # taken back after a minute without a crash
    began = time.monotonic()
    camera, finder, health = Camera(Source(args)), Finder(args, min(ends // 2, 2)), Health()
    for thread in (camera, finder, health):
        thread.start()
    count = 0
    try:
        while not camera.over:
            still_alive()
            if began and time.monotonic() - began > 60:
                began = crashes(0) if screen else 0
            if choices.turn_off and screen:
                choices.turn_off = False
                screen.show(message("TURNING OFF", "wait for the green light to stop"))
                if subprocess.run(["sudo", "-n", "/usr/sbin/poweroff"]).returncode == 0:
                    time.sleep(20)                  # systemd stops this program before that
                screen.show(message("STILL ON", "could not turn off"))
                time.sleep(2)
            seen = count
            grey, hottest, count = camera.newest(seen)
            if grey is None:
                picture = message("NO CAMERA", "check its USB cable")
            else:
                if count != seen:
                    finder.give(grey)
                people, ms, working = finder.latest()
                finder.rest = 0.25 if health.hot else 0.0
                if not working and finder.level < 2:
                    finder = finder.backup()
                name = finder.NAMES[finder.level]
                note = "AI STOPPED" if not working else f"{name} starting" if not ms else f"{name} {1000 / ms:.0f}/s"
                if working and not choices.boxes:
                    note = "boxes off"
                if hottest is not None:
                    note += f"  max {hottest:.0f}C"
                picture = draw(grey, people if choices.boxes else [], note, colors=choices.colors,
                               warning=choices.ask() or health.warning or camera.source.warning)
            if screen:
                screen.show(picture)
                continue
            cv2.imshow("thermal", cv2.resize(picture, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC))
            key = cv2.waitKey(1) & 0xFF
            if key == ord("q"):
                break
            if key == ord("b"):
                choices.flip_boxes()
            if key == ord("c"):
                choices.next_colors()
    finally:
        if screen:
            screen.off()
            if sys.exc_info()[0] in (SystemExit, KeyboardInterrupt):
                crashes(0)                          # stopped on purpose, so that wasn't a crash


def main():
    args = settings(file=SETTINGS)
    if args.export:
        return export(args)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))      # "systemctl stop" turns the screen off too
    try:
        if args.check:
            import check_pi
            sys.exit(check_pi.run(args))
        photo = args.source and Path(args.source).suffix.lower() in {".jpg", ".jpeg", ".png"}
        if args.source and (photo or args.save):
            test_file(args)
        else:
            view(args, Choices(args, SETTINGS))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
