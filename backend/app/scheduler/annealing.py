"""Simulated annealing over the same schedules, rules and fitness as the genetic algorithm.
It exists for comparison (scripts/benchmark.py). The app itself schedules with the genetic algorithm only."""
import math
import random

from .base import HOTEL, STEP, Problem, Result, Schedule
from .ga import fitness, random_schedule, replace_one
from .validity import fit_visit, violations


def add_one(p: Problem, s: Schedule, rng: random.Random) -> Schedule:
    """Fit one unused place into a random gap. Returns s unchanged if it does not fit."""
    used = {v.place_id for visits in s for v in visits}
    unused = [i for i in p.places if i not in used]
    if not unused:
        return s
    d = rng.randrange(len(s))
    w, visits, i = p.days[d], s[d], rng.randint(0, len(s[d]))
    prev, prev_end = (visits[i - 1].place_id, visits[i - 1].end) if i else (HOTEL, w.start)
    nxt, nxt_start = (visits[i].place_id, visits[i].start) if i < len(visits) else (HOTEL, w.end)
    place = p.places[rng.choice(unused)]
    v = fit_visit(p, place, w, prev, prev_end, nxt, nxt_start,
                  length=rng.randrange(place.visit_min, place.visit_max + 1, STEP))
    if v is None:
        return s
    return [visits[:i] + [v] + visits[i:] if k == d else day for k, day in enumerate(s)]


def remove_one(p: Problem, s: Schedule, rng: random.Random) -> Schedule:
    spots = [(d, i) for d, visits in enumerate(s) for i in range(len(visits))]
    if not spots:
        return s
    d, i = rng.choice(spots)
    return [day[:i] + day[i + 1:] if k == d else day for k, day in enumerate(s)]


class AnnealingScheduler:
    """One schedule, changed step by step. A worse one is accepted with probability exp(loss / temperature),
    and the temperature falls geometrically, so early steps explore and late steps only improve."""
    name = "annealing"

    def __init__(self, steps: int = 1200, start_temperature: float = 0.2, end_temperature: float = 0.005):
        self.steps, self.hot, self.cold = steps, start_temperature, end_temperature

    def schedule(self, problem: Problem, seed: int) -> Result:
        rng = random.Random(seed)
        current: Schedule = [[] for _ in problem.days]  # always valid
        start = random_schedule(problem, rng)
        if not violations(problem, start):
            current = start
        score = fitness(problem, current)
        best = Result(current, score)
        for step in range(self.steps):
            temperature = self.hot * (self.cold / self.hot) ** (step / max(1, self.steps - 1))
            move = rng.choices([replace_one, add_one, remove_one], [2, 2, 1])[0]
            candidate = move(problem, current, rng)
            if candidate is current or violations(problem, candidate):
                continue
            new = fitness(problem, candidate)
            if new >= score or rng.random() < math.exp((new - score) / temperature):
                current, score = candidate, new
                if score > best.fitness:
                    best = Result(current, score)
        return best
