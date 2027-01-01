"""Simulated annealing over the same schedules, rules and fitness as the genetic algorithm.
It exists for comparison (scripts/benchmark.py). The app itself schedules with the genetic algorithm only."""
import math
import random

from .base import Problem, Result, Schedule
from .ga import MOVES, fitness, mutate, random_schedule
from .validity import violations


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
            candidate = mutate(problem, current, rng, MOVES)
            if candidate is current or violations(problem, candidate):
                continue
            new = fitness(problem, candidate)
            if new >= score or rng.random() < math.exp((new - score) / temperature):
                current, score = candidate, new
                if score > best.fitness:
                    best = Result(current, score)
        return best
