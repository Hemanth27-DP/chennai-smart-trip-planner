# Genetic algorithm and simulated annealing compared

Run on 25 December 2026 with `python -m scripts.benchmark`: 14 problem sizes, 20 random draws of places each, 3 methods,
840 runs. Every itinerary passed the validity checker. Raw data: `benchmark.csv`; means: `summary.csv`.

![Fitness and CPU time against days and places](benchmark.png)

The fitness axis does not start at zero.

| 3 days, 26 places | Fitness (mean ± SD) | CPU time | Stops |
|---|---|---|---|
| Genetic algorithm (used by the app) | 2.62 ± 0.05 | 0.15 s | 11.5 |
| Simulated annealing | 2.78 ± 0.04 | 0.14 s | 14.4 |
| Best of 30 random (the algorithm's first generation) | 2.40 ± 0.12 | 0.07 s | 10.6 |

## What it shows
- Evolution helps: the genetic algorithm beats its own first generation at every size.
- **Simulated annealing scores higher at every size**, by 0.5% to 8%, in about the same time.
- Both take well under a second up to 7 days or 100 places.

## Why annealing wins
A second test, 3 days and 26 places, 20 draws:

| Method | Fitness | CPU time |
|---|---|---|
| Genetic, 20 generations (the paper's settings) | 2.62 | 0.22 s |
| Genetic, 100 generations | 2.70 | 0.80 s |
| Genetic, population 100, 60 generations | 2.76 | 1.60 s |
| Annealing | 2.79 | 0.20 s |
| Annealing that can only replace a stop | 2.51 | 0.37 s |
| Best of 600 random | 2.66 | 2.17 s |

Annealing can add and remove stops. The paper's mutation only replaces one, so the genetic algorithm can change the number
of stops only through crossover. Without add and remove, annealing is the weaker method. Moves matter more than the method.
Many random draws also do well, because each is built to fit, but they cost about ten times as much.

## Limits
- Fitness is our own formula. A higher value has not been shown to mean a trip people like more; the feedback form is for that.
- Opening hours and visit times are unverified, and travel times are straight-line estimates.
- Beyond 26 places the extra ones are made up, to test scale only.
- Annealing's temperatures (0.2 down to 0.005) were chosen once, not tuned. No spending limit or must-see place was set.
- CPU times come from a shared machine with three runs side by side. Compare them with each other, not with other computers.
