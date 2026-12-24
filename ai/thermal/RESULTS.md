# Thermal person finder: results

Scored at the 0.35 confidence cutoff on pictures kept out of training. **Wrong** is the number of boxes per 100 pictures that landed where nobody was labelled.

| Finder | Street (real) | Park (real) | Indoor (real) | Simulated | Hot day (simulated) |
|---|---|---|---|---|---|
| warm patches, no AI | 2% found, 355 wrong | 16% found, 187 wrong | 45% found, 94 wrong | 42% found, 162 wrong | 4% found, 212 wrong |
| old infrared AI, 320 | 6% found, 0 wrong | 51% found, 16 wrong | 28% found, 0 wrong | 44% found, 5 wrong | 69% found, 2 wrong |
| thermal round 1 | 52% found, 9 wrong | 81% found, 3 wrong | 90% found, 6 wrong | 87% found, 5 wrong | 60% found, 7 wrong |
| thermal round 2 | 63% found, 19 wrong | 88% found, 5 wrong | 92% found, 9 wrong | 92% found, 4 wrong | 77% found, 4 wrong |
| thermal round 3 | 60% found, 9 wrong | 88% found, 10 wrong | 91% found, 7 wrong | 91% found, 4 wrong | 88% found, 4 wrong |
| thermal round 4 | 59% found, 10 wrong | 91% found, 5 wrong | 90% found, 8 wrong | 93% found, 3 wrong | 89% found, 2 wrong |
| round 4, Pi version (NCNN) | 60% found, 10 wrong | 91% found, 5 wrong | 91% found, 8 wrong | 92% found, 3 wrong | 89% found, 3 wrong |

- Street: 58 frames from the end of a clip whose earlier part was used in training, full of small, far, overlapping people. Extra or badly placed boxes on a person are not counted as wrong there.
- Park: 61 pictures, 43 people, plus dogs. Indoor: 348 pictures from one session.
- The best round was picked with these same tests, so the scores are slightly flattering.
- None of these pictures come from the Topdon TC001, because it has not arrived. Expect different numbers on the real camera.
