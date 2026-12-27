"""Breaks one part at a time, with a pretend camera and screen, and checks that the view carries on.
    python tests/test_backups.py"""
import socket
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).parent.parent)]
import numpy as np
import thermal_view as tv
from test_thermal_view import FakeCapture, FakePin, FakeSpi, fake_pi, quiet, raw_frame, wait_until

GREY = np.full((192, 256), 60, np.uint8)
GREY[60:130, 100:130] = 230                                 # one warm, person-shaped patch
BOX = [(.4, .3, .5, .7, .8)]


def noisy():
    raw = raw_frame()[0].copy()
    raw[192:, :, 0] ^= np.random.randint(0, 4, (192, 256), np.uint8)
    return raw


class Capture(FakeCapture):
    make = staticmethod(noisy)

    def read(self):
        time.sleep(0.01)
        return True, Capture.make()


class Running:
    """The whole program in a thread. Collects what the screen shows."""

    def __init__(self, test, look=lambda self, grey: BOX, capture=Capture, extra=()):
        folder = tempfile.TemporaryDirectory()
        self.notes, self.warnings, self.pictures, self.error = [], [], 0, None
        real_draw = tv.draw

        def draw(grey, people, note, *a, warning="", **k):
            self.notes.append((note, len(people)))
            self.warnings.append(warning)
            return real_draw(grey, people, note, *a, warning=warning, **k)
        patches = [fake_pi(), quiet(), mock.patch.object(tv.cv2, "VideoCapture", capture),
                   mock.patch.object(tv, "draw", draw), mock.patch.object(tv.Finder, "look", look),
                   mock.patch.object(tv, "CRASHES", Path(folder.name, "crashes")), *extra]
        for p in patches:
            test.enterContext(p)
        test.addCleanup(folder.cleanup)
        args = tv.settings(["--eyepiece", "--camera", "0"])
        self.choices = tv.Choices(args, Path(folder.name, "s.txt"))
        self.stop, alive = False, tv.still_alive

        def tick():
            alive()
            if self.stop:
                raise SystemExit
        p = mock.patch.object(tv, "still_alive", tick)
        p.start()
        test.addCleanup(p.stop)

        def go():
            try:
                tv.view(args, self.choices)
            except BaseException as problem:
                self.error = problem
        self.thread = threading.Thread(target=go, daemon=True)
        self.thread.start()
        test.addCleanup(self.end)

    def end(self):
        self.stop = True
        self.thread.join(5)

    def shows(self, text, seconds=6):
        return wait_until(lambda: any(text in n for n, _ in self.notes[-5:]) or any(text in w for w in self.warnings[-5:]), seconds)


class Backups(unittest.TestCase):
    def test_works_with_no_network(self):
        def none(*_, **__):
            raise AssertionError("tried to use the network")
        cut = [mock.patch.object(socket, "getaddrinfo", none), mock.patch.object(socket, "create_connection", none)]
        run = Running(self, extra=cut)
        self.assertTrue(run.shows("AI "))
        self.assertTrue(wait_until(lambda: run.notes[-1][1] == 1))
        self.assertIsNone(run.error)

    def test_failing_ai_steps_down_to_warm_spots(self):
        def look(self, grey):
            if self.level < 2:
                raise RuntimeError("fake fault")
            return tv.warm_spots(grey)
        run = Running(self, look)
        self.assertTrue(run.shows("NO AI, warm spots", 12))
        self.assertIsNone(run.error)

    def test_hung_ai_is_replaced(self):
        def look(self, grey):
            if self.level == 0 and self.ms:
                time.sleep(60)
            return BOX
        run = Running(self, look, extra=[mock.patch.object(tv, "STUCK_AFTER", 0.3)])
        self.assertTrue(run.shows("BACKUP AI"))
        before = len(run.notes)
        self.assertTrue(wait_until(lambda: len(run.notes) > before + 20))   # the video never stopped

    def test_frozen_camera_is_reopened(self):
        still = noisy()
        Capture.make, Capture.opened = staticmethod(lambda: still), []
        self.addCleanup(setattr, Capture, "make", staticmethod(noisy))
        Running(self, extra=[mock.patch.object(tv, "FROZEN_AFTER", 0.3)])
        self.assertTrue(wait_until(lambda: len(Capture.opened) > 1, 6))

    def test_garbage_temperatures(self):
        def bad():
            raw = np.zeros((384, 256, 2), np.uint8)
            raw[:192, :, 0] = np.random.randint(0, 255, (192, 256))
            return raw
        Capture.make = staticmethod(bad)
        self.addCleanup(setattr, Capture, "make", staticmethod(noisy))
        self.assertTrue(Running(self).shows("NO TEMPERATURES"))

    def test_screen_connection_comes_back(self):
        fail, real = {"left": 3}, FakeSpi.writebytes2

        def write(self, data):
            if len(data) > 1000 and fail["left"]:
                fail["left"] -= 1
                raise OSError("fake wire fault")
            real(self, data)
        with fake_pi(), quiet(), mock.patch.object(FakeSpi, "writebytes2", write):
            screen = tv.Eyepiece(24)                        # the first picture already fails
            for _ in range(4):
                screen.show(np.zeros((240, 320, 3), np.uint8))
            self.assertEqual(len(FakeSpi.sent[-1]), 153600)

    def test_hot_pi_rests_the_ai_and_says_so(self):
        run = Running(self, extra=[mock.patch.object(tv.Health, "read", lambda self: (85.0, False))])
        self.assertTrue(run.shows("PI HOT 85C"))

    def test_weak_power_is_shown(self):
        run = Running(self, extra=[mock.patch.object(tv.Health, "read", lambda self: (50.0, True))])
        self.assertTrue(run.shows("LOW POWER"))

    def test_crash_loop_starts_with_the_backup(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(tv, "CRASHES", Path(folder, "c")):
            self.assertEqual((tv.crashes(), tv.crashes(2), tv.crashes()), (0, 2, 2))
        seen = []

        def look(self, grey):
            seen.append(self.level)
            return []
        Running(self, look, extra=[mock.patch.object(tv, "crashes", lambda new=None: 2)])
        self.assertTrue(wait_until(lambda: seen))
        self.assertEqual(set(seen), {1})

    def test_button_turns_off_but_a_wet_one_does_not(self):
        with tempfile.TemporaryDirectory() as folder, quiet():
            choices = tv.Choices(tv.settings([]), Path(folder, "s.txt"))
            for seconds, off in (0.3, False), (2, False), (6, True), (40, False):
                choices.turn_off = False
                choices.pressed()
                choices.down -= seconds
                if seconds > 1:
                    choices.held()
                self.assertEqual(choices.ask() != "", off)
                choices.released()
                self.assertEqual(choices.turn_off, off, seconds)

    def test_turning_off(self):
        asked = []
        answer = mock.patch.object(tv.subprocess, "run", lambda command, **_: asked.append(command) or mock.Mock(returncode=1, stdout=""))
        run = Running(self, extra=[answer])
        self.assertTrue(run.shows("AI"))
        run.choices.turn_off = True
        self.assertTrue(wait_until(lambda: ["sudo", "-n", "/usr/sbin/poweroff"] in asked))
        self.assertTrue(wait_until(lambda: run.thread.is_alive()))

    def test_scene_warnings(self):
        rng = np.random.default_rng(0)
        cool = 12 + rng.normal(0, 2, (192, 256)).astype(np.float32)
        self.assertEqual(tv.scene_warning(cool), "")
        self.assertIn("WARM GROUND", tv.scene_warning(cool + 20))
        self.assertIn("wipe lens", tv.scene_warning(12 + (cool - 12) * 0.05))

    def test_warm_spots(self):
        (x1, y1, x2, y2, sure), = tv.warm_spots(GREY)
        self.assertEqual(sure, 0)
        self.assertLess(abs(x1 - 100 / 256) + abs(y2 - 130 / 192), 0.03)

    def test_settings_on_the_sd_card(self):
        with tempfile.TemporaryDirectory() as folder, quiet():
            card = Path(folder, "helmet.txt")
            card.write_text("rotate = 180\r\nmhz = 12\r\n")         # as Windows Notepad saves it
            with mock.patch.object(tv, "CARD_FILES", (card,)):
                args = tv.settings([], Path(folder, "s.txt"))
        self.assertEqual((args.rotate, args.mhz), (180, 12))


if __name__ == "__main__":
    unittest.main()
