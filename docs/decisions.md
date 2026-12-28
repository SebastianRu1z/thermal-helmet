# Decisions

| Date | Decision | Why |
|---|---|---|
| Dec 22, 2026 | 3D print the mounts in PLA | Cheapest way to fit everything |
| Dec 23, 2026 | Use a Raspberry Pi 4 | It can run the AI, and it was free |
| Dec 23, 2026 | Switch from infrared to thermal | Infrared range is limited by the flashlight. Thermal needs no light |
| Dec 23, 2026 | Topdon TC001 thermal camera | Shows up as a normal USB webcam on Linux, 256 x 192 at 25 frames a second |
| Dec 23, 2026 | Keep the screen on one eye | Eyes can't aim at a screen 6 cm away between them, and a two-eye display blocks the real view |
| Dec 27, 2026 | Use a Raspberry Pi 5 instead of the Pi 4 | It is the one on hand. Same pins. It needs a cooler and more power, and its USB and network sockets are swapped, so the rear box must change |

## Cameras ruled out
- **FOTRIC TP320A:** made for its Android app. No proof it works on Linux
- **Topdon TC002:** iPhone plug
- **Topdon TC001 Mini:** works on Linux, but only 96 x 96
- **Digital night vision goggles and monoculars:** no video output found, so the Pi has nothing to work with
