"""Tests the helmet's parts one by one and says in plain words what to do if one fails.
Start it with:  ./run_on_pi.sh --check"""
import sys
import time

import cv2
import numpy as np

import thermal_view as tv


def ask(question):
    """True or False, or None when nobody is at a keyboard."""
    if not sys.stdin.isatty():
        return None
    return input(question + " (y/n) ").strip().lower().startswith("y")


def check_camera(args, seconds=4):
    if args.camera == "auto" and tv.find_camera() is None:
        return False, "Not found on USB. Try another cable or another of the Pi's USB-A ports.\n" \
                      "`lsusb` should list 0bda:5830. If it does, restart the Pi."
    camera = tv.Camera(tv.Source(args))
    camera.start()
    grey, hottest, first = camera.newest(0, patience=8)
    if grey is None:
        return False, "Found, but it gives no picture. Unplug it, wait 5 seconds, plug it back in.\n" \
                      "Make sure no other program is using it."
    time.sleep(seconds)
    speed = (camera.count - first) / seconds
    if hottest is None:
        return False, f"{speed:.0f} pictures a second, but no temperatures. Is this really the TC001?"
    if speed < 15:
        return False, f"Only {speed:.0f} pictures a second (25 is normal). Try another cable or USB port."
    return True, f"{speed:.0f} pictures a second, hottest spot {camera.hottest:.0f} C. Your hand should read about 30 to 36."


def test_pattern(turn=0):
    """Named color bars, a fine checkerboard and text. Any wire glitch is easy to see on these."""
    out = np.zeros((240, 320, 3), np.uint8)
    bars = (("RED", (0, 0, 255)), ("GREEN", (0, 255, 0)), ("BLUE", (255, 0, 0)), ("WHITE", (255, 255, 255)))
    for i, (name, color) in enumerate(bars):
        out[:100, i * 80:i * 80 + 80] = color
        tv.write(out, name, (i * 80 + 14, 55), (255, 255, 255))
    out[100:140] = np.linspace(0, 255, 320).astype(np.uint8)[None, :, None]     # smooth grey ramp
    across, down = np.meshgrid(np.arange(320), np.arange(60))
    out[140:200] = (((across + down + turn) % 2) * 255).astype(np.uint8)[..., None]
    tv.write(out, f"The quick brown fox 0123456789  {turn}", (8, 224), (255, 255, 255))
    cv2.rectangle(out, (0, 0), (319, 239), (0, 255, 255), 1)                    # all 4 edges must show
    return out


def check_screen(args, seconds=6):
    screen = tv.Eyepiece(args.mhz, args.light)
    start, turns = time.monotonic(), 0
    while time.monotonic() - start < seconds:       # redraw all the time, since glitches come and go
        screen.show(test_pattern(turns))
        turns += 1
    speed = turns / (time.monotonic() - start)
    print("   Look at the eyepiece: 4 color bars with the right names, a grey ramp, sharp text, a yellow edge.")
    good = ask("   Does it look clean, with no sparkles, stripes or shifted lines?")
    screen.off()
    if good is False:
        return False, "Nothing at all: check the wires against docs/wiring.md, with the power off.\n" \
                      f"Sparkles or shifted lines: lower `mhz` in my_settings.txt (now {args.mhz:g}; try 16, 12, 8)."
    return True, f"Sent {speed:.0f} pictures a second" + ("" if good else ". Nobody answered, so look at it yourself.")


def check_button(args, seconds=15):
    from gpiozero import Button
    button = Button(args.button, bounce_time=0.05)
    if button.is_pressed:
        return False, f"It reads as pressed all the time. GPIO {args.button} is touching ground somewhere."
    print(f"   Press the button now (you have {seconds} seconds)...", flush=True)
    if button.wait_for_press(timeout=seconds):
        return True, "Press seen."
    return False, f"No press seen. It should connect GPIO {args.button} to ground (pins 11 and 9 on the Pi)."


def check_ai(args, rounds=20):
    picture = np.random.default_rng(0).integers(0, 256, (tv.HIGH, tv.WIDE), np.uint8)
    if args.rotate in (90, 270):
        picture = np.rot90(picture).copy()
    finder = tv.Finder(args)
    print("   Loading the AI, this can take a minute...", flush=True)
    try:
        for _ in range(3):
            finder.look(picture)                    # the first ones are always slow
        finder.check_shape()
        start = time.monotonic()
        for _ in range(rounds):
            finder.look(picture)
    except Exception as problem:
        return False, f"{problem}\nRun ./setup_pi.sh again, with internet."
    speed = rounds / (time.monotonic() - start)
    if speed < 5:
        return False, f"Only {speed:.1f} looks a second. It works, but boxes will trail behind people.\n" \
                      "Is the Pi hot, or on a weak power bank? A smaller `size` in my_settings.txt also helps:\n" \
                      "set 256,320, then run ./run_on_pi.sh --export"
    return True, f"{speed:.1f} looks a second."


def run(args):
    """Runs every check, even if one fails. Returns 0 if all are fine, 1 if not."""
    results = []
    for name, check in (("Camera", check_camera), ("Screen", check_screen),
                        ("Button", check_button), ("AI", check_ai)):
        print(f"\n{name}:", flush=True)
        try:
            good, text = check(args)
        except (Exception, SystemExit) as problem:  # for example a missing library
            good, text = False, f"{problem}\nIf that isn't clear, run ./setup_pi.sh again and restart the Pi."
        results.append((name, good))
        print(("   OK. " if good else "   PROBLEM. ") + text.replace("\n", "\n   "), flush=True)
    print("\nSummary: " + ", ".join(f"{name} {'OK' if good else 'PROBLEM'}" for name, good in results))
    return 0 if all(good for _, good in results) else 1
