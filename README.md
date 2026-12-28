# Thermal helmet

A cheap DIY helmet display for airsoft: a camera feeds a Raspberry Pi 5, the Pi marks people, and a small screen in front of one eye shows the picture.

**Status:** design stage. Nothing has been printed, wired or worn yet.

## Goals
- Spot people in the dark
- Keep it cheap: 3D print the mounts, buy only what can't be printed
- Fit over sealed goggles
- Low eye strain

## Current design
![The helmet with the thermal camera, eyepiece and Pi box](cad/v3-thermal-pi/preview.png)

Thermal camera (USB) -> Raspberry Pi 5 -> 2 inch screen and lens in front of the right eye. The eyepiece can sit in front of the eye, sit raised so you glance up at it, or flip out of the way.

| Folder | What's in it |
|---|---|
| [`docs`](docs) | Decisions, wiring and next steps |
| [`cad`](cad) | The 3D models, v1 to v3 |
| [`ai/thermal`](ai/thermal) | **The AI for the helmet:** thermal person finder, Pi program and test results |
| [`ai`](ai) | The earlier person finder, for normal and infrared video |
| [`cad/v3-thermal-pi/print`](cad/v3-thermal-pi/print) | Print files, and what to measure first |
| [`research`](research) | Notes and prices from December 2026 |

## Parts
| Part | Price seen |
|---|---|
| Topdon TC001 thermal camera, open box | $115 |
| Raspberry Pi 5 | free |
| 2 inch ST7789 SPI screen | $13.49 |
| Fresnel lens, 50 x 50 mm, 50 mm focal length | $6.91 |
| Printed parts, screws, cables, power bank | not counted |

## Safety
- Everyone playing always wears sealed, impact-rated goggles. The eyepiece is not eye protection.
- Nothing here has been strength tested. Have someone qualified check it before anyone wears it.
- A Fresnel lens can focus sunlight, so cap it when it isn't in use.

## Credits
Research, code and CAD were made with help from Claude. The AI is based on YOLO26n by Ultralytics, whose models are licensed under AGPL-3.0.
