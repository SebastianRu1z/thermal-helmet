# Test results

People found, on photos the model never trained on. The night photos are simulated. Confidence cutoff 0.35.

| Scene | Original, 640 | Trained, 640 | Original, 320 | Trained, 320 |
|---|---|---|---|---|
| Day, near | 79% | 81% | 67% | 70% |
| Day, far | 58% | 63% | 32% | 42% |
| Lit night, near | 56% | 59% | 54% | 59% |
| Lit night, far | 30% | 41% | 19% | 31% |
| Very dark, near | 13% | 22% | 31% | 41% |
| Very dark, far | 5% | 14% | 8% | 18% |
| False boxes in 300 empty night photos | 72 | 27 | 38 | 41 |

The Pi 4 would run at 320. In the text files, "Original" is `yolo26n.pt` and "Trained" is `r3_0.75.pt`, which became `night_people.pt`.
The third training round scored about the same as the second, so more simulated photos probably won't help much.
