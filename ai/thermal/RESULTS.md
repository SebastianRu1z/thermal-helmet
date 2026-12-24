# Thermal person finder: results so far

Score at the 0.35 confidence cutoff, on pictures kept out of training. "False" is wrong boxes per 100 pictures.

| Finder | Street, day (real) | Park (real) | Indoor (real) | Simulated |
|---|---|---|---|---|
| warm patches, no AI | 2% found, 426 false | 16% found, 192 false | 45% found, 138 false | 42% found, 219 false |
| old infrared AI, 320 | 6% found, 3 false | 51% found, 16 false | 28% found, 8 false | 44% found, 9 false |
| thermal round 1 | 52% found, 45 false | 81% found, 3 false | 90% found, 18 false | 87% found, 14 false |
| thermal round 2 | 63% found, 79 false | 88% found, 5 false | 92% found, 25 false | 92% found, 14 false |

None of these pictures come from the Topdon TC001, because it has not arrived. Expect different numbers on the real camera.
