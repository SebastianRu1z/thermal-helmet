"""Tests that run on any computer: the camera, screen, button and AI are all faked.
Run with:  python tests/test_thermal_view.py"""
import importlib.util
import contextlib
import io
import sys
import tempfile
import threading
import time
import types
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import check_pi
import thermal_view as tv

REAL_FRAME = Path("/home/claude/thermal_ai/raw/tc_Thermal-Camera-Redux/media/TC00120240122-131607.raw")


def raw_frame(room=21.0, person=33.5):
    """A made-up TC001 frame: a warm block in a cooler room."""
    heat = np.full((192, 256), room, np.float32)
    heat[60:130, 100:130] = person
    raw = np.zeros((384, 256, 2), np.uint8)
    raw[192:] = ((heat + 273.15) * 64).round().astype("<u2").view(np.uint8).reshape(192, 256, 2)
    return raw, heat


def wait_until(true, seconds=5):
    end = time.monotonic() + seconds
    while not true() and time.monotonic() < end:
        time.sleep(0.01)
    return true()


class FakeCapture:
    """Stands in for cv2.VideoCapture. `plugged` and `opened` are shared by all of them."""
    plugged, opened = True, []

    def __init__(self, where, *_):
        self.opened.append(where)

    def set(self, *_):
        return True

    def read(self):
        time.sleep(0.005)
        return (True, raw_frame()[0]) if FakeCapture.plugged else (False, None)

    def release(self):
        pass


class FakeSpi:
    sent = []

    def close(self):
        pass

    def open(self, *_):
        FakeSpi.sent = []

    def writebytes2(self, data):
        FakeSpi.sent.append(bytes(data))


class FakePin:
    made = {}

    def __init__(self, pin, **_):
        self.value, self.is_pressed = 0, False
        FakePin.made[pin] = self

    def on(self):
        self.value = 1

    def off(self):
        self.value = 0

    def wait_for_press(self, timeout):
        return True


def fake_pi():
    return mock.patch.dict(sys.modules, spidev=types.SimpleNamespace(SpiDev=FakeSpi), gpiozero=types.SimpleNamespace(
        OutputDevice=FakePin, PWMLED=FakePin, Button=FakePin))


def quiet():
    return contextlib.redirect_stdout(io.StringIO())


class Picture(unittest.TestCase):
    def test_raw_frame_gives_temperatures(self):
        raw, heat = raw_frame()
        for shape in (384, 256, 2), (1, 384 * 256 * 2):     # OpenCV may hand it over in either shape
            self.assertLess(abs(tv.split_raw(raw.reshape(shape)) - heat).max(), 0.02)
        self.assertIsNone(tv.split_raw(raw[:192]))

    def test_grey(self):
        grey = tv.to_grey(raw_frame()[1], 4.0, real=True)
        self.assertEqual((grey[90, 110], grey[0, 0]), (255, 0))

    @unittest.skipUnless(REAL_FRAME.exists(), "the real TC001 frame is not on this computer")
    def test_real_frame(self):
        raw = np.fromfile(REAL_FRAME, np.uint8)[8:].reshape(384, 256, 2)
        heat = tv.split_raw(raw)
        self.assertTrue(-20 < heat.min() < heat.max() < 150)
        # The two halves show the same scene, so they must agree. If the bytes were mixed up they wouldn't.
        self.assertGreater(np.corrcoef(heat.ravel(), raw[:192, :, 0].ravel())[0, 1], 0.8)
        self.assertEqual(tv.draw(tv.to_grey(heat, 4.0, real=True), [], "x").shape, (240, 320, 3))


class FindCamera(unittest.TestCase):
    def test_picks_the_picture_node_by_usb_id(self):
        with tempfile.TemporaryDirectory() as folder:
            nodes = ("video0", "046d", "0825", "0"), ("video2", "0bda", "5830", "1"), ("video3", "0bda", "5830", "0")
            for name, vendor, product, index in nodes:
                usb, node = Path(folder, "usb", vendor), Path(folder, "class", name)
                (usb / "port").mkdir(parents=True, exist_ok=True)
                (usb / "idVendor").write_text(vendor + "\n")
                (usb / "idProduct").write_text(product + "\n")
                node.mkdir(parents=True)
                (node / "index").write_text(index + "\n")
                (node / "device").symlink_to(usb / "port")
            Path(folder, "class", "video10").mkdir()        # the Pi's own video chip: no USB id
            self.assertEqual(tv.find_camera(Path(folder, "class")), "/dev/video3")
            self.assertIsNone(tv.find_camera(Path(folder, "nothing")))


class CameraThread(unittest.TestCase):
    def test_newest_picture_and_coming_back_elsewhere(self):
        FakeCapture.plugged, FakeCapture.opened = True, []
        where = {"now": "/dev/video0"}
        with mock.patch.object(tv.cv2, "VideoCapture", FakeCapture), quiet(), \
                mock.patch.object(tv, "find_camera", lambda: where["now"]), mock.patch.object(tv, "LOST_AFTER", 0.3):
            camera = tv.Camera(tv.Source(tv.settings([])))
            camera.start()
            grey, hottest, count = camera.newest(0, 2)
            self.assertEqual(grey.shape, (192, 256))
            self.assertAlmostEqual(hottest, 33.5, delta=0.1)
            time.sleep(0.2)                                 # a slow reader skips ahead, it doesn't queue
            self.assertGreater(camera.newest(count)[2], count + 5)

            FakeCapture.plugged, where["now"] = False, None     # unplugged
            self.assertTrue(wait_until(lambda: camera.newest(camera.count, 0)[0] is None))
            start = time.monotonic()
            camera.newest(camera.count, 0.05)
            self.assertLess(time.monotonic() - start, 0.3)      # the display never waits for it

            FakeCapture.plugged, where["now"] = True, "/dev/video4"
            self.assertTrue(wait_until(lambda: camera.newest(camera.count, 0.05)[0] is not None))
            self.assertEqual(FakeCapture.opened, ["/dev/video0", "/dev/video4"])
            camera.over = True


class SteadyBoxes(unittest.TestCase):
    def steps(self, *checks):
        """How many boxes show after each check."""
        steady = tv.Steady()
        return [len(steady.update(people)) for people in checks]

    def test_rules(self):
        sure, weak = (.4, .3, .5, .7, .8), (.4, .3, .5, .7, .4)
        self.assertEqual(self.steps([sure], [], [sure]), [1, 1, 1])            # one miss: no blink
        self.assertEqual(self.steps([sure], [], [], []), [1, 1, 0, 0])         # two misses: gone
        self.assertEqual(self.steps([weak], [], [], []), [0, 0, 0, 0])         # seen once: never shown
        self.assertEqual(self.steps([weak], [weak]), [0, 1])
        self.assertEqual(self.steps([weak], [], [weak]), [0, 0, 1])            # 2 of the last 3
        self.assertEqual(self.steps([weak], [], [], [weak]), [0, 0, 0, 0])     # too long ago

    def test_moving_and_neighbours(self):
        a, moved = (.4, .3, .5, .7, .8), (.52, .3, .62, .7, .8)
        self.assertEqual(self.steps([a], [moved]), [1, 1])                     # same person, no ghost box
        far_away = (.8, .3, .9, .7, .8)
        self.assertEqual(self.steps([a], [far_away], [far_away]), [1, 2, 1])
        small = (.44, .48, .46, .54, .8)
        self.assertEqual(self.steps([a], [a, small], [small]), [1, 2, 2])      # near and far person overlap
        self.assertEqual(self.steps([a, moved], [moved, a]), [2, 2])


class FinderThread(unittest.TestCase):
    def test_boxes_stop_with_the_camera_and_faults_show(self):
        finder = tv.Finder(tv.settings([]))
        finder.model, answer = object(), {"fail": False}

        def look(grey):
            if answer["fail"]:
                raise RuntimeError("fake fault")
            return [(.4, .3, .5, .7, .8)]
        finder.look = look
        with mock.patch.object(tv, "BOX_LIFE", 0.2), mock.patch.object(tv.time, "sleep", lambda _: None), quiet():
            finder.start()
            finder.give(np.zeros((192, 256), np.uint8))
            self.assertTrue(wait_until(lambda: len(finder.latest()[0]) == 1))
            self.assertTrue(wait_until(lambda: finder.latest()[0] == []))      # no new pictures: box goes
            self.assertTrue(finder.latest()[2])                                # but the AI isn't "stopped"
            answer["fail"] = True
            for _ in range(3):
                before = finder.fails
                finder.give(np.zeros((192, 256), np.uint8))
                wait_until(lambda: finder.fails > before)
            self.assertFalse(finder.latest()[2])
            answer["fail"] = False
            finder.give(np.zeros((192, 256), np.uint8))
            self.assertTrue(wait_until(lambda: finder.latest()[2]))

    def test_size_follows_rotation(self):
        self.assertEqual(tv.ai_size(tv.settings([])), [320, 416])
        self.assertEqual(tv.ai_size(tv.settings(["--size", "256,320"])), [256, 320])
        self.assertEqual(tv.ai_size(tv.settings(["--size", "320,416", "--rotate", "90"])), [416, 320])
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            tv.settings(["--size", "250,320"])


class SettingsFile(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name, "my_settings.txt")

    def test_made_edited_and_overruled(self):
        with quiet() as said:
            self.assertEqual(tv.settings([], self.file).mhz, 24)               # makes the file
            self.assertEqual(said.getvalue(), "")
        text = self.file.read_text()
        self.file.write_text(text.replace("mhz = 24", "mhz = 12  # long wires").replace("size = 320,416", "size = 256,320"))
        self.assertEqual(tv.settings([], self.file).mhz, 12)
        self.assertEqual(tv.ai_size(tv.settings([], self.file)), [256, 320])
        self.assertEqual(tv.settings(["--mhz", "8"], self.file).mhz, 8)        # command line wins
        tv.save_settings(self.file, {"colors": "glow"})
        args = tv.settings([], self.file)
        self.assertEqual((args.colors, args.mhz), ("glow", 12))
        self.assertIn("# long wires", self.file.read_text())

    def test_typos_do_not_stop_it(self):
        self.file.write_bytes(b"mhz = fast\ncolors = pink\nlight = 9\nwhat\n\xff\x00\x00\nrotate = 90\n")
        with quiet() as said:
            args = tv.settings([], self.file)
        self.assertEqual((args.mhz, args.colors, args.light, args.rotate), (24, "grey", 0.6, 90))
        self.assertEqual(said.getvalue().count("Skipped"), 5)

    def test_button(self):
        choices = tv.Choices(tv.settings([], self.file), self.file)
        choices.released()                                                     # short press
        self.assertEqual((choices.boxes, choices.colors), (False, "grey"))
        choices.held()                                                         # long press
        choices.released()
        self.assertEqual((choices.boxes, choices.colors), (False, "red"))
        args = tv.settings([], self.file)                                      # remembered
        self.assertEqual((args.boxes, args.colors), ("off", "red"))
        choices.next_colors()
        choices.next_colors()
        self.assertEqual(choices.colors, "grey")


class Screen(unittest.TestCase):
    def test_colors_and_bytes(self):
        picture = np.zeros((240, 320, 3), np.uint8)
        picture[0, 0] = (0, 0, 255)
        with fake_pi():
            screen = tv.Eyepiece(12, 0.4)
            screen.show(picture)
            self.assertEqual(screen.spi.max_speed_hz, 12_000_000)
            self.assertEqual(FakePin.made[18].value, 0.4)
            self.assertEqual(len(FakeSpi.sent[-1]), 153600)
            self.assertEqual(FakeSpi.sent[-1][:2], b"\xf8\x00")                # pure red
            screen.off()
            self.assertEqual(FakePin.made[18].value, 0)

    def test_whole_view(self):
        """Camera, AI, button and screen together; then the camera is pulled out."""
        FakeCapture.plugged, shown = True, []
        args = tv.settings(["--eyepiece", "--camera", "/dev/video0"])

        class Stop(Exception):
            pass

        def show(self, picture):
            shown.append(picture)
            if len(shown) == 20:
                FakeCapture.plugged = False
            if len(shown) > 20 and np.array_equal(picture, tv.message("NO CAMERA", "check its USB cable")):
                raise Stop

        with tempfile.TemporaryDirectory() as folder, fake_pi(), quiet(), \
                mock.patch.object(tv.cv2, "VideoCapture", FakeCapture), mock.patch.object(tv, "LOST_AFTER", 0.3), \
                mock.patch.object(tv.Finder, "look", lambda self, grey: [(.4, .3, .5, .7, .8)]), \
                mock.patch.object(tv.Eyepiece, "show", show):
            with self.assertRaises(Stop):
                tv.view(args, tv.Choices(args, Path(folder, "s.txt")))
            self.assertEqual(FakePin.made[17].when_held.__name__, "held")
        self.assertTrue(any((p == (60, 255, 60)).all(-1).any() for p in shown))    # a green box was drawn
        self.assertEqual(FakePin.made[18].value, 0)                                # light off at the end


@unittest.skipUnless(importlib.util.find_spec("ncnn") and (tv.HERE / "pi_model").exists(), "needs ncnn and pi_model")
class PiCopies(unittest.TestCase):
    def test_every_shape_loads_and_answers(self):
        picture = tv.cv2.GaussianBlur(np.random.default_rng(0).integers(0, 256, (192, 256), np.uint8), (0, 0), 2)
        for shape in tv.PI_SHAPES:
            model = tv.PiModel(shape, 0.001)
            for *corners, sure in model(np.rot90(picture).copy() if shape[0] > shape[1] else picture):
                self.assertTrue(all(0 <= c <= 1 for c in corners) and 0 <= sure <= 1)

    def test_unknown_shape_says_what_exists(self):
        with self.assertRaisesRegex(FileNotFoundError, "256,320"):
            tv.PiModel((64, 64), 0.35)


class Check(unittest.TestCase):
    def test_reports_each_part(self):
        args = tv.settings(["--camera", "/dev/video0"])
        FakeCapture.plugged = True
        with fake_pi(), quiet() as said, mock.patch.object(tv.cv2, "VideoCapture", FakeCapture), \
                mock.patch.object(check_pi, "ask", lambda _: False), \
                mock.patch.object(check_pi.time, "sleep", lambda s, nap=time.sleep: nap(min(s, 0.2))), \
                mock.patch.object(tv.Finder, "look", lambda self, grey: time.sleep(0.01)), \
                mock.patch.object(check_pi.check_screen, "__defaults__", (0.2,)):
            self.assertEqual(check_pi.run(args), 1)
        summary = said.getvalue().splitlines()[-1]
        self.assertIn("Screen PROBLEM, Button OK, AI OK", summary)
        self.assertIn("lower `mhz`", said.getvalue())

    def test_missing_parts_do_not_crash_it(self):
        with quiet() as said, mock.patch.object(tv, "find_camera", lambda: None), \
                mock.patch.dict(sys.modules, spidev=None, gpiozero=None), \
                mock.patch.object(tv.Finder, "load", side_effect=OSError("no model")):
            self.assertEqual(check_pi.run(tv.settings([])), 1)
        self.assertEqual(said.getvalue().count("PROBLEM. "), 4)


if __name__ == "__main__":
    unittest.main()
