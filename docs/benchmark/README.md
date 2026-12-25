# Four ways to build a schedule, compared

Run on 25 December 2026 with `python -m scripts.benchmark`: 14 problem sizes, 30 random draws of places each, 4 methods,
1,680 runs. Every itinerary passed the validity checker. Raw data: `benchmark.csv`; means: `summary.csv`. The same numbers are
drawn on the website's Method page.

![Fitness and CPU time against days and places](benchmark.png)

The fitness axis does not start at zero.

| 3 days, 26 places | Fitness (mean ± SD) | CPU time | Stops |
|---|---|---|---|
| Genetic algorithm (used by the app) | 2.57 ± 0.08 | 0.11 s | 12.6 |
| Simulated annealing | 2.76 ± 0.05 | 0.11 s | 14.8 |
| Greedy: best nearby place next | 2.49 ± 0.08 | 0.04 s | 21.0 |
| Best of 30 random (the algorithm's first generation) | 2.41 ± 0.09 | 0.05 s | 12.6 |

## What it shows
- The genetic algorithm beats the greedy planner in 386 of 420 draws. The gap is only 2% to 3% on a 3-day trip with 26 or more
  places, and 37% on a 7-day trip, where greedy fills the first days and leaves the last ones empty.
- It beats the best of its own 30 random starting schedules in 381 of 420, so the evolving helps.
- **Simulated annealing scores higher.** The genetic algorithm beats it in only 32 of 420 draws, and is up to 8% behind on average.
- All four take well under a second.

## Why annealing wins
Annealing can add and remove stops. The paper's mutation only replaces one, so the genetic algorithm can change the number
of stops only through crossover. An earlier test on 20 draws showed that annealing limited to replacing stops is the weaker
method. Moves matter more than the method, so giving the genetic algorithm the same moves is the next step.

## Limits
- Fitness is our own formula. A higher value has not been shown to mean a trip people like more; the feedback form is for that.
- Opening hours and visit times are unverified, and travel times are straight-line estimates.
- Beyond 55 places the extra ones are made up, to test scale only.
- Annealing's temperatures (0.2 down to 0.005) were chosen once, not tuned. No spending limit or must-see place was set.
- CPU times come from a shared machine with several runs side by side. Compare them with each other, not with other computers.
