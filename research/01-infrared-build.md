# Build one-eye night vision for $180

**Build this one:** a RunCam Night Eagle 3 V2 camera, a 2-inch composite-video screen behind a 50 mm magnifying lens, and an 850 nm infrared torch on its widest beam. Hang the camera and screen from the helmet's front mount with printed PETG parts. Expect to spend **about $160-180**, before filament, screws, tax and most shipping. A smaller version with a ready-made eyepiece costs **about $255-275**. Both totals mix prices seen in December 2026 with my estimates for small parts. A finished digital unit, the NVG50, was reviewed at [$550](https://www.thefirearmblog.com/blog/the-good-nite-gear-nvg50-offers-night-vision-on-the-cheap-ish-44820436).

Start with only the camera and torch, plugged into a TV. That costs about $85-95 and proves the hardest part before you buy a screen or print anything. Use the finished device for slow walking on ground you know, never for driving or cycling.

## How it works: a camera sees light you can't

**Near-infrared (IR)** is light just past red. Your eye barely detects it, but a camera sensor does, unless an **IR-cut filter** blocks it to keep daytime colours correct. You need a camera without that filter.

The chain is: IR torch → scene → camera → video wire → screen → magnifier → eye.

The video wire carries **composite video** (also called CVBS or AV), an analog signal on one wire plus ground. Keep your ESP32 and Arduinos out of this path: they are poor at live video, but fine for dimming a light or checking a battery.

You need the magnifier because your eye can't focus on a bare screen a few centimetres away.

## Parts: two versions

| Part | Budget (recommended) | Compact |
|---|---|---|
| Camera: Night Eagle 3 V2 | [$69.99](https://team-blacksheep.com/products/product:7408) | $69.99 |
| Screen | 2" composite LCD, [$49.75, 2-week lead time](https://www.jameco.com/z/911-Adafruit-Industries-NTSC-PAL-Television-TFT-Display-2-0-Diagonal_2503295.html) | V760A-3 eyepiece display, [about $145 shipped](https://www.ebay.com/itm/197872602977) |
| Magnifier | 50 mm focal length, about 38 mm wide: $5-10 (estimate) | Built in |
| M12 camera lens, no IR-cut filter | $5-10 (estimate) | $10-20 (estimate) |
| 850 nm zoom torch | [$13.20](https://www.ebay.com/itm/407355287056) to [$24.34](https://www.ebay.com/itm/233663713217) | Same |
| Wire, switch, fuse, voltage converter | About $15 (estimate) | About $15 (estimate) |
| **Total** | **About $160-180** | **About $255-275** |

Totals assume you own a USB power bank. Check whether the torch includes a cell and charger.

People have built both types. One goggle used [2-inch screens with 50 mm lenses](https://hackaday.com/2022/06/26/diy-night-vision-where-four-is-better-than-two) and worked for walking, though the 320x240 screens limited detail. A one-eye build paired the [Night Eagle 3 with a V760A-3](https://alerest285.github.io/projects/PSV-Night-Vision_Module).

Three buying traps:

- **Camera filter.** The Night Eagle store pages I read don't say "no IR filter". Builders use it, and one reader reports it [picked up a 980 nm source](https://oscarliang.com/flying-fpv-at-night/). Ask the seller, and test it on arrival.
- **V760A-3 input.** One listing for this model says its input is [VGA](https://www.alibaba.com/product-detail/V760A-3-headmounted-monocular-0-39inch_1600983149367.html), which will not work with this camera. Get the seller to confirm "AV/CVBS input" in writing.
- **Cheap SPI screens.** The $20 ST7789 type made for Arduinos has no composite input.

## Optics: make the picture life-size

At **1x**, objects on screen look the same size as they do to your bare eye. Below 1x they look farther away than they are.

The stock lens is too wide for this. The camera's view is [75° across in 4:3 mode](https://newbeedrone.com/a/p/products/runcam-night-eagle-3-v2), which I calculate as a focal length near 2.8 mm. **Focal length** sets a lens's zoom: longer means a narrower, closer view. With the stock lens, I calculate roughly half life-size on the budget build and a quarter on the compact one.

For life-size viewing:

$$f_{cam} = f_{eye} \cdot \frac{W_{sensor}}{W_{screen}}$$

- $f_{cam}$: camera lens focal length, your unknown.
- $f_{eye}$: magnifier focal length.
- $W_{sensor}$: width of the sensor area in use, about 4.2 mm in 4:3 mode (estimate).
- $W_{screen}$: width of the lit picture. The 2-inch LCD's is [40.67 mm](https://mm.digikey.com/Volume0/opasdata/d220001/medias/docus/2083/911_Web.pdf).

**Worked example, different screen:** a 70 mm wide screen behind a 90 mm lens needs $90 \times 4.2 / 70 = 5.4$ mm.

First predict which way the answer moves if the magnifier gets stronger. Then calculate yours and pick the nearest M12 lens sold (M12 is the camera's screw-in lens size).

For the V760A-3, don't trust the label: sellers call it both 12x and [16x](https://www.aliexpress.us/item/3256803763502644.html). Measure it instead. Look into it with one eye and at a wall with the other, and mark where the picture's edges seem to land. With mark spacing $S$ and wall distance $D$:

$$\theta = 2\arctan\left(\frac{S}{2D}\right), \qquad f_{cam} = \frac{W_{sensor}}{2\tan(\theta/2)}$$

**Focus slide (budget build).** Place the screen about one focal length from the magnifier. Changing focus by one **dioptre** (the unit on a glasses prescription) takes about $f_{eye}^2/1000$ mm of travel, with $f_{eye}$ in mm. A 100 mm lens would need 10 mm per dioptre. Work out yours to size the printed slot.

## Wiring: choose the voltage first

| Part | Supply range |
|---|---|
| Camera | [5-24 V; 250 mA at 5 V](https://shop.runcam.com/runcam-night-eagle-3-v2/) |
| 2" LCD | [6-12 V DC only; about 50 mA at 12 V](https://mm.digikey.com/Volume0/opasdata/d220001/medias/docus/2083/911_Web.pdf) |
| V760A-3 | [3.7-5 V](https://www.alibaba.com/product-detail/V760A-3-headmounted-monocular-0-39inch_1600983149367.html); **5 V is the maximum** |

- **Budget build:** one regulated 9 V supply runs the camera and LCD. A boost converter (a board that raises voltage) can make 9 V from a USB power bank.
- **Compact build:** one 5 V supply runs both. **Never connect the V760A-3 to a 9 V or 12 V supply.**

Set the converter with a multimeter before connecting anything. Join all grounds, then run camera video out to screen video in. Follow the labels on your parts, not wire colours from build pages.

To estimate runtime, add up the power using $P = VI$, then:

$$t \approx \frac{E_{battery} \times 0.8 \times 0.85}{P}$$

$E_{battery}$ is in watt-hours; 0.8 and 0.85 are my estimates for usable capacity and converter efficiency. Example: a 20 Wh pack feeding a 4 W load lasts about 3.4 hours.

**Battery safety:**

- Use a commercial protected power bank or NiMH AA cells for the camera and screen.
- Mount that battery at the rear of the helmet, or run a cable to a pocket. Keep it off your forehead and temples.
- Don't use bare, salvaged or soft-pouch lithium cells on your head.
- For a lithium-cell torch, use a protected cell from a known brand and remove it to charge.
- Add a fuse near the battery, strain relief on the wires, and a cable that pulls apart if snagged.

## IR light: the hazard is invisible

Choose **850 nm**. It has a [faint red glow](https://commonlands.com/blogs/technical/nir-imaging-machine-vision), while 940 nm looks dark. Sensors respond much less at 940 nm, and I calculate only about 0.6 times the range.

**Bright IR can harm your eye with no warning.** It doesn't look bright, so you [won't blink or look away in time](https://www.mikrocontroller.net/attachment/430118/Eye_Safety_of_IREDs_used_in_Lamp_Applications.pdf). For exposures over 1,000 seconds, that same Osram note puts the limit at the front of the eye at **100 W/m²**. LED maker Vishay turns this into [4 W/sr, checked at 0.2 m](https://www.vishay.com/docs/81935/eyesafe.pdf). W/sr measures how concentrated a beam is.

The distance where a beam falls to that limit is $d = \sqrt{I/100}$, with $I$ in W/sr and $d$ in metres. These values are **calculated** for one [strong 850 nm LED](https://look.ams-osram.com/m/17f34037dffb9adb/original/SFH-4715AS-A01.pdf) at 1 A:

| Beam, centre to edge | Intensity | Distance to limit |
|---|---|---|
| 40°, bare LED | 0.77 W/sr | 0.09 m |
| 20° | 2.9 W/sr | 0.17 m |
| 10° | 11.4 W/sr | 0.34 m |
| 5° | 45 W/sr | 0.67 m |

The table covers only the front of the eye. A focusing lens also makes the source look larger, which tightens the retina limit. For this LED focused as tightly as possible through a 20 mm lens, my worst-case estimates are about 0.8 m for the retina and 1.2 m for the front of the eye. A cheap torch's output is unknown, so follow these rules (my cautious estimates, not a published standard):

- Lock the torch at its **widest** beam.
- Keep it **at least 2 m from any face**, including pets' faces.
- Never look into it to check it, and never look into any IR LED within 0.5 m. Aim at a matte wall and view it through the camera.
- Treat it as on whenever a battery is fitted. Remove the battery before working near the front.
- Avoid IR lasers entirely.

**Optional: build your own light.** Use one LED on a metal-core board with a metal heatsink, clear of plastic. Keep it at 1 A or less, with a beam at least 20° from centre to edge. Add a switch and a visible "IR ON" light. To choose the resistor:

$$R = \frac{V_{supply} - V_f}{I}, \qquad P_R = I^2R$$

$V_f$ is the voltage the LED uses up. For the LED above, it is typically 2.95 V at 1 A and ranges from 2.8 to 3.3 V. Example with a small white LED: 9 V supply, 3.2 V drop and 20 mA gives 290 Ω and 0.12 W.

For yours, start at 350-500 mA from 5 V. Check the current at both ends of the $V_f$ range, and choose a resistor rated for at least twice the calculated heat. A constant-current driver avoids that variation.

On ordinary surfaces, doubling the range takes four times the light.

## Helmet mount: measure, then print a test piece

**Don't drill the helmet if it is ballistic or impact-rated.** Drilling can weaken the shell, and a fitting guide [warns against it](https://www.opticsplanet.com/howto/setting-up-a-helmet-for-night-vision-use.html). Look inside for a maker's safety label; without one, assume no proven protection and still use a no-drill mount.

A front plate with a slotted pocket is a **shroud**, the standard night vision mount. If yours has none, use Velcro, straps or side rails.

**I found no published dimensions for the shroud pocket or the 3-hole pattern, so you must measure yours.** Use calipers on the pocket's width, height, depth and lip thickness, at several points each. Hole spacing is the gap between hole edges plus one diameter. Print a 2-3 mm thick test piece first.

A good starting file is this [shroud-to-GoPro insert](https://makerworld.com/models/1910463). It springs into the pocket without drilling, but it was tested only on a Team Wendy EXFIL. The GoPro joint gives you tilt; you design the link from there to the camera-and-screen pod.

Three measurements set the shape:

- **Sideways:** half the distance between your pupils, measured from the helmet's centreline. Add a slot for adjustment.
- **Forward:** the eye-to-lens distance where you see the whole picture, found on the bench.
- **Light tilt:** $\arctan(h/D)$, where $h$ is the torch's height above the camera and $D$ is the distance where you want the beam centred. A torch 20 cm higher, aimed 5 m out, tilts down 2.3°.

Putting the torch on top is a sound choice, because distance from the lens cuts glare from fog and dust. Give it its own tilt joint, and shield the camera from direct light.

**Balance.** To cancel the forward tipping, match mass times distance from your ear, front and back:

$$m_{front}\,d_{front} = m_{rear}\,d_{rear}$$

Example: 100 g at 10 cm balances 80 g at 12.5 cm. Weigh your finished pod, battery and torch, then solve for the battery position.

**Printing.** The A1 mini has a [180 mm cube build space and supports PLA, PETG and TPU](https://wiki.bambulab.com/en/a1-mini/manual/faq). Use PETG for structure, because PLA can soften in a hot car. Use rubbery TPU for the eyecup. Start at 0.2 mm layers, 4-5 walls and at least 40% infill (my estimate). Work out which way the arm bends, and orient the print so the load doesn't pull its layers apart. Use a through-bolt at the main joint.

Round edges near your face, wear eye protection, and make the pod release if knocked. Tie it to the **helmet** with a short cord, never your neck.

## Build in six stages, testing each one

1. **Camera and torch on a TV.** Use a TV or monitor with a yellow AV input. In a dark room, point the torch at a wall. *Pass: the torch clearly lights the room on screen.* A bright dot from a TV remote is weak proof, since filtered cameras can leak some IR.
2. **Screen on the bench.** Check the voltage, then connect the screen. *Pass: a steady picture for 30 minutes with nothing hot.*
3. **Optics on the bench.** Slide the magnifier until the picture is sharp and relaxed to view. Record both distances. Fit your calculated lens and focus it under IR, because focus shifts from visible light. *Pass: with both eyes open, a doorway looks the same size in each.*
4. **Printed fit test.** Print the shroud test piece, then the adapter. *Pass: it clicks in and doesn't wobble.*
5. **Dummy load.** Hang an equal weight on the mount, with the cord attached, over something soft. Shake it. *Pass: nothing slips or cracks.*
6. **Full assembly.** Add the pod, torch and rear battery. Walk indoors with the lights on, then in a dark room you know, then outside on flat ground.

## Mistakes that cost money or hurt

- **Trusting the picture for distance.** Even aviation goggles [narrow your view and always worsen depth perception](https://atsb.gov.au/sites/default/files/media/36432/Night_vision_goggles.pdf). Expect worse here. Watch for stairs, and carry a normal torch.
- **Covering both eyes.** Leave the other eye clear, and keep the screen dim.
- **Hunting without checking.** Pennsylvania allows [hand-held and firearm-mounted night vision for furbearers only](https://regulations.justia.com/states/pennsylvania/title-58/part-iii/chapter-141/subchapter-a/section-141-18), and helmet-mounted units aren't named. Ask the Game Commission first.

## What I could not confirm

- **Your helmet:** I don't know the model, so no printable file is a proven fit.
- **Performance:** I found no measured range or video delay for these builds.
- **Parts:** I found no measured output for the torches and no current draw for the V760A-3.
- **Eye limits:** these come from LED makers' notes; I did not read the safety standards.
- **Federal law:** I did not check the rules on owning night vision or taking it abroad.
