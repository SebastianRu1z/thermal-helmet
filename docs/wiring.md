# Wiring

![Wiring diagram](wiring.png)

Thermal camera -> Raspberry Pi 5 -> screen. A 5 V, 3 A power bank runs the Pi, and the Pi powers the rest.

**Camera:** needs a cable with a USB-C socket on one end and a USB-A plug on the other. Use one of the Pi's USB-A ports. Its USB-C port is only for power here.

**Screen** (Waveshare 2 inch, ST7789, SPI):

| Screen | Pi pin | GPIO |
|---|---|---|
| VCC | 1 | 3.3 V |
| GND | 6 | ground |
| DIN | 19 | 10 |
| CLK | 23 | 11 |
| CS | 24 | 8 |
| DC | 22 | 25 |
| RST | 13 | 27 |
| BL | 12 | 18 |

**AI button:** pin 11 (GPIO 17) and pin 9 (ground).

Check every pin against the label on the real board, with the power off.

**Biggest risk:** the screen wires are about 60 cm long, which can make the picture glitch. Test on a bench first. If it does, slow the screen down (`./run_on_pi.sh --mhz 12`) or use ribbon cable with ground wires between the signals.

**Where the wires run on the helmet:** see the Wiring tab of the 3D model, or this view:

![Wire routes on the helmet](wire-routes.png)
