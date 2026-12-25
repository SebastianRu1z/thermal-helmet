# Thermal person finder: results

These test pictures were remade to look like the output of the Topdon TC001: same size, softness, noise and sharpening, measured from a real TC001 frame.

Scored at the 0.35 confidence cutoff on pictures kept out of training. **Wrong** is the number of boxes per 100 pictures that landed where nobody was labelled.

| Finder | Street (real) | Park (real) | Indoor (real) | Simulated | Hot day (simulated) | Yards, woods, roads (real) | Hot sunny street (real) | Walking view (real) |
|---|---|---|---|---|---|---|---|---|
| warm patches, no AI | 3% found, 366 wrong | 16% found, 200 wrong | 45% found, 97 wrong | 42% found, 173 wrong | 4% found, 215 wrong | 50% found, 282 wrong | 0% found, 474 wrong | 20% found, 449 wrong |
| old infrared AI | 5% found, 0 wrong | 40% found, 10 wrong | 26% found, 0 wrong | 41% found, 4 wrong | 65% found, 2 wrong | 43% found, 2 wrong | 6% found, 3 wrong | 27% found, 4 wrong |
| thermal round 4 | 52% found, 5 wrong | 88% found, 3 wrong | 87% found, 5 wrong | 88% found, 3 wrong | 86% found, 0 wrong | 68% found, 8 wrong | 3% found, 17 wrong | 42% found, 5 wrong |
| thermal round 6 | 64% found, 22 wrong | 91% found, 5 wrong | 89% found, 6 wrong | 88% found, 3 wrong | 92% found, 3 wrong | 76% found, 8 wrong | 2% found, 14 wrong | 47% found, 5 wrong |
| thermal round 7 | 55% found, 9 wrong | 88% found, 10 wrong | 90% found, 7 wrong | 89% found, 5 wrong | 90% found, 7 wrong | 84% found, 5 wrong | 10% found, 17 wrong | 74% found, 14 wrong |
| round 7 on the Pi, 320x416 | 54% found, 9 wrong | 88% found, 10 wrong | 90% found, 8 wrong | 89% found, 5 wrong | 90% found, 7 wrong | 83% found, 5 wrong | 10% found, 17 wrong | 74% found, 14 wrong |
| round 7 on the Pi, 256x320 | 47% found, 10 wrong | 88% found, 13 wrong | 90% found, 7 wrong | 89% found, 5 wrong | 88% found, 4 wrong | 81% found, 8 wrong | 7% found, 44 wrong | 71% found, 10 wrong |

- Street: 58 frames from the end of a clip whose earlier part was used in training, full of small, far, overlapping people. Extra or badly placed boxes on a person are not counted as wrong there.
- Park: 61 pictures, 43 people, plus dogs. Indoor: 348 pictures from one session.
- Yards, woods, roads: 689 pictures from clips kept out of training. Walking view: 96 pictures; the same places may appear in training.
- Hot sunny street: 108 pictures of one clip where people are about as warm as the ground. It was split from the yards group after round 7 because it behaves so differently.
- In the garden pictures some labels are on reflections in a window, which counts against the AI unfairly.
- The best round was picked with these same tests, so the scores are slightly flattering.
- They copy the look of the TC001, but were not taken with one, because it has not arrived. Expect different numbers on the real camera.

## By distance (final AI on the Pi size, real pictures, hot sunny street left out)

| Distance | People found |
|---|---|
| under 10 m | 96% |
| 10 to 20 m | 75% |
| 20 to 30 m | 63% |
| over 30 m | 52% (only 63 people) |

Distance is worked out from how tall each person looks, for a 1.7 m person in the TC001's 42.2 degree view, so people sitting or lying down count as farther away than they are.
