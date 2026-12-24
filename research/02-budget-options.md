# Build AI night vision under $50

**Build the Raspberry Pi version on the free Pi 4 from a friend. The new parts cost $47.79 before shipping and tax**, so shipping could still push you past your $50 cap. Buy in two stages. Spend **$27.39** on the camera and light, then test outside at night. Buy the $20.40 screen and lens only if that test passes. **The big unknown is range.** I found no proof that parts this cheap show a person at 20-30 m, so plan for about 5-10 m. You already have the AI program, so light matters most.

## Your free Pi 4 beats every other option

| Rank | Option | Cost to you | AI? | Main catch |
|---|---|---|---|---|
| **1** | **Pi 4 + camera + small screen** | **$47.79** | Yes | Short range; boxes lag a little |
| 2 | Same build on a borrowed Pi 5 | $50.29 (adds a $2.50 cable) | Yes, faster | You must give it back |
| 3 | Plain night vision: analog camera wired to a screen | About $45-50 (earlier quote) | No | No person detection |
| 4 | HuskyLens 2, an all-in-one AI camera | [$89.90](https://stemfinity.com/products/huskylens-2) plus a night module | Yes | Over budget; module price not found |
| 5 | Ready-made NVG30 | [$400](https://goodnitegearshop.com/products/nvg30nvg20-digital-night-vision-monocular) | No | Far over budget |
| Skip | Wogree NV600 you found | $119 (also seen [new for $72](https://www.vinted.com/items/9630818427-wogree-4k-digital-night-vision-goggles-binoculars)) | No | No video output found, so I see no way to add your AI |

The NV600 is also heavy for a helmet: a sister brand's manual lists [about 530 g](https://manuals.plus/wosports/nv600-night-vision-goggles-manual).

**The Pi 4 is fast enough if you shrink the image.** At full 640 size, a similar small AI model ran only [3.1 times per second](https://github.com/Qengineering/YoloFastestV2-ncnn-Raspberry-Pi-4). At 320, I estimate 8-10 checks per second, good for people out to about 10-20 m if they are well lit. Measure this on your Pi before buying the screen.

**These are only good for bench tests:**

- **CYD board as the screen:** a similar ESP32 setup showed [about 2 frames per second](https://bitbanksoftware.blogspot.com/2025/04/use-your-esp32-as-remote-web-cam-viewer.html) over WiFi. That's too slow to walk with.
- **A friend's 8x8 thermal sensor:** it has only 64 pixels. If its view is about 60° wide, I calculate that a person fills one pixel at around 4 m.

## Shopping list: $27.39 now, $20.40 later

| Stage | Part | Price |
|---|---|---|
| 1 | Auto day/night OV5647 Pi camera (check that the lens is 3.6 mm and a Pi 4 cable is included) | $19.90 |
| 1 | 850 nm infrared torch, "5W" | [$7.49](https://www.walmart.com/c/kp/invisible-ir-torch) |
| | **Stage 1 total** | **$27.39** |
| 2 | Waveshare 2.0" ST7789V SPI screen | [$13.49](https://www.robotshop.com/products/waveshare-general-2-inch-240320-ips-lcd-display-module) |
| 2 | Fresnel lens, 50 x 50 mm, **50 mm focal length** | [$6.91](https://www.aliexpress.us/w/wholesale-small-fresnel-lens.html) |
| | **Stage 2 total** | **$20.40** |
| | **Full total** | **$47.79** |

These are single listings, and prices move. The $19.90 camera price is from earlier research and I have no saved link for it. Similar cameras were listed at [$18.99-25.99](https://www.walmart.com/c/kp/raspberry-pi-camera-infrared).

**Not included:**

- An 18650 battery and charger, if the torch has none
- A microSD card and wires
- A micro-HDMI cable or adapter for the stage 1 test, because the Pi 4 has no full-size HDMI port
- A longer camera cable, if the Pi sits at the back of the helmet (price not checked)
- A power bank, [about $23](https://www.pishop.us/product/power-bank-10000-mah-usb-c-fast-charge/). One you own works if its label says 5 V at 3 A.

**Avoid two traps:**

- **Fisheye cameras (130-160°).** They cost less, but people look tiny on the screen.
- **Google Cardboard lenses.** With goggles holding the lens about 57 mm from your eye (my guess), a 37 mm wide one shows only about 72% of this screen. The Fresnel shows all of it, though a little hazier. Things will look about 0.8 times life size.

The screen's [picture area](https://www.waveshare.com/2inch-lcd-module.htm) matches the pod you already modeled. The board outline and wiring still need a small change.

## Test after about $30, then stop or go

Connect the camera to the Pi 4 and the Pi to any monitor. Go outside at night with a friend and the torch. Have them stand at 5 m, 10 m and 15 m, then crouch at each spot.

- **Go:** you can clearly see them at 10 m, and the AI boxes them most of the time. Buy stage 2.
- **Stop:** you can't see them past about 5 m. You are out about $30, and more AI work won't fix it.
- **In between:** try a better light before buying the screen.

The 10 m line is my judgment, based on one published Pi build. Those goggles saw [4-5 m with the camera's own lights and about 10 m with six 3 W LEDs](https://diyodemag.com/projects/build_your_own_raspberry_pi_powered_diy_night_vision_goggles_nvg). The torch listing claims 60 m, but I found no test that backs it up.

**Your own AI results also point to the light.** On photos it had never seen, at 640 size, the model found:

| Scene | Near people found |
|---|---|
| Day | 81% |
| Lit night | 59% |
| Very dark (simulated) | 22% |

It also drew 27 false boxes across 300 empty night photos. At 320, the size your Pi 4 will use, it found 41% of near people in the very dark scenes but drew 41 false boxes. **Expect it to miss more people far away at 320**, because they shrink to a few pixels. It has never run on a real Pi or on real infrared video, so save your test footage for retraining.

## Keep the picture fast and your eyes safe

**Never let the video wait for the AI.** Show every camera frame right away and draw the newest box when it is ready. One builder found [100-150 ms of delay](https://diyodemag.com/projects/build_your_own_raspberry_pi_powered_diy_night_vision_goggles_nvg) too much. If the boxes lag too much, a simple "person ahead" light is a fallback. That's my idea; I found no published build that does it.

**Test the screen on the bench before printing.** I calculate a limit of about 33 frames per second at a common wiring speed (40 MHz), but I found no measured Pi 4 result on current software.

**Treat the torch as an eye hazard.** Infrared doesn't look bright, so [you won't blink or look away](https://www.mikrocontroller.net/attachment/430118/Eye_Safety_of_IREDs_used_in_Lamp_Applications.pdf). Keep it at least 2 m from faces and never look into it. Other players with night vision will see it too.

**Don't count on safety glasses.** Some fields [require sealed goggles with a strap](https://sites.google.com/view/harrisairsoft/rules) and ban shooting glasses. Measure your lens distance with the goggles you will really wear. Also ask your field about infrared lights and AI, because I found no written rule on either.

## Conclusion

If the test fails, switching to plain night vision won't automatically fix it, because that needs infrared light too. Put any extra money into a better light or a more sensitive camera, not a faster computer.
