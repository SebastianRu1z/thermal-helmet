"""Full rehearsal without a Pi: pictures go in as raw TC001 camera data, run through the real program,
and the bytes meant for the eyepiece screen are turned back into a video.
    python tests/rehearsal.py FOLDER_OF_PICTURES result.mp4        (needs: pip install ncnn)"""
import sys, threading, time
from pathlib import Path
from unittest import mock
sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).parent.parent)]
import cv2
import numpy as np
import test_thermal_view as fakes
import thermal_view as tv

files = sorted(Path(sys.argv[1]).glob("*.png"))
at, plugged, screen = [0], [True], []


def raw(grey):
    """A grey picture -> the bytes a TC001 would send if it ran from 8 to 33 degrees C."""
    heat = 8 + cv2.resize(grey, (256, 192)).astype(np.float32) / 255 * 25 + np.random.randn(192, 256) * 0.08     # its usual noise
    frame = np.zeros((384, 256, 2), np.uint8)
    frame[192:] = ((heat + 273.15) * 64).round().astype("<u2").view(np.uint8).reshape(192, 256, 2)
    return frame


class Camera(fakes.FakeCapture):
    def read(self):
        time.sleep(0.04)                            # 25 pictures a second, like the real one
        return (True, raw(cv2.imread(str(files[at[0] % len(files)]), 0))) if plugged[0] else (False, None)


class Screen(fakes.FakeSpi):
    def writebytes2(self, data):
        if len(data) == 320 * 240 * 2:              # a whole picture: undo the 16-bit color
            p = np.frombuffer(bytes(data), ">u2").reshape(240, 320)
            screen.append((at[0], np.dstack([(p & 31) << 3, (p >> 5 & 63) << 2, (p >> 11) << 3]).astype(np.uint8)))


pins = dict(spidev=fakes.types.SimpleNamespace(SpiDev=Screen), gpiozero=fakes.types.SimpleNamespace(
    OutputDevice=fakes.FakePin, PWMLED=fakes.FakePin, Button=fakes.FakePin))
with mock.patch.dict(sys.modules, pins), mock.patch.object(tv.cv2, "VideoCapture", Camera):
    args = tv.settings(["--eyepiece", "--model", "pi", "--camera", "0"])
    choices = tv.Choices(args, Path("/tmp/rehearsal_settings.txt"))
    threading.Thread(target=tv.view, args=(args, choices), daemon=True).start()
    time.sleep(8)                                   # the AI loads
    for at[0] in range(len(files)):
        time.sleep(0.5)
        if at[0] == len(files) // 2:
            choices.next_colors()                   # what holding the button does
    plugged[0] = False
    time.sleep(4)
    lost = screen[-1][1]
    plugged[0] = True
    time.sleep(3)
    back = screen[-1][1]
out = cv2.VideoWriter(sys.argv[2], cv2.VideoWriter_fourcc(*"mp4v"), 10, (640, 480))
start = next(i for i, (n, _) in enumerate(screen) if n > 0)
for _, picture in screen[start:]:
    out.write(cv2.resize(picture, (640, 480), interpolation=cv2.INTER_NEAREST))
out.release()
print(len(files), "camera pictures in,", len(screen), "screen pictures out")
last = {}
for n, picture in screen:
    last[n] = picture
np.savez_compressed("/tmp/rehearsal.npz", last=np.array([last[k] for k in sorted(last)]), lost=lost, back=back)
