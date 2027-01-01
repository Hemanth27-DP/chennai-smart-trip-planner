# Five ways to build a schedule, compared

Run on 29 December 2026 with `python -m scripts.benchmark`: 14 problem sizes, 30 random draws of places each, 5 methods,
2,100 runs. Every itinerary passed the validity checker. Raw data: `benchmark.csv`; means: `summary.csv`. The same numbers are
drawn on the website's Method page.

![Fitness and CPU time against days and places](benchmark.png)

The fitness axis does not start at zero.

| 3 days, 26 places | Fitness (mean ± SD) | Longest single ride | Rides over 30 min a day | Riding a day | Stops | CPU time |
|---|---|---|---|---|---|---|
| Our genetic algorithm (used by the app) | 3.22 ± 0.07 | 38 min | 0.4 | 118 min | 14.2 | 0.18 s |
| Base paper's version | 2.72 ± 0.21 | 61 min | 1.9 | 157 min | 12.7 | 0.10 s |
| Simulated annealing | 3.25 ± 0.08 | 34 min | 0.2 | 116 min | 14.2 | 0.26 s |
| Greedy: best nearby place next | 2.52 ± 0.17 | 75 min | 1.7 | 190 min | 21.0 | 0.03 s |
| Best of 30 random | 2.65 ± 0.16 | 55 min | 1.6 | 128 min | 9.6 | 0.04 s |

"Base paper's version" is our own build of the method in Cena et al. (2024): 30 schedules, 20 rounds, mutation that only
swaps places, and only the total travel time counted. It is not the authors' code.

## What it shows
- Our version scores higher than the paper's version in 416 of 420 draws. The score counts long single rides, which the paper's
  version does not aim for, so that comparison favours ours. The ride columns are plain minutes and do not depend on the score.
- It beats the greedy planner and the best of its own 30 random starting schedules in all 420 draws.
- **Simulated annealing still scores slightly higher**, by 3% at most on average. The genetic algorithm beats it in 105 of 420 draws and uses
  less computing time. Both try about 2,900 changes.

## What made the genetic algorithm better
A small test (30 draws, not the ones above) tried the changes one at a time. Letting mutation add and remove stops did little
alone. Picking parents by how far they are above the weakest schedule helped, and 60 rounds in place of 20 helped most.

## Limits
- Fitness is our own formula. A higher value has not been shown to mean a trip people like more; the feedback form is for that.
- Ours tries about three times as many schedules as the paper's version, so part of its lead comes from more computing.
- Opening hours and visit times are unverified, and travel times are straight-line estimates.
- Beyond 55 places the extra ones are made up, to test scale only.
- Annealing's temperatures (0.2 down to 0.005) were chosen once, not tuned. No spending limit or must-see place was set, and
  no traveller had their own interests.
- CPU times come from a shared machine with several runs side by side. Compare them with each other, not with other computers.
