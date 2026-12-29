"""The genetic algorithm as the paper describes it, without our changes: 20 generations, mutation only swaps places, and
neither single long rides nor differences between travellers count. It exists for comparison (scripts/benchmark.py)."""
import random
from dataclasses import replace

from .base import Problem, Result, Schedule
from .ga import PAPER_MOVES, GeneticScheduler, fitness


class PaperScheduler(GeneticScheduler):
    name = "paper"

    def __init__(self):
        super().__init__(generations=20, moves=PAPER_MOVES)

    def schedule(self, problem: Problem, seed: int) -> Result:
        """Planned with the paper's goals, then scored with ours so that all methods can be compared."""
        goals = replace(problem, weights=replace(problem.weights, short_hops=0, fairness=0))
        best = super().schedule(goals, seed).schedule
        return Result(best, fitness(problem, best))

    @staticmethod
    def _roulette(ranked: list[tuple[float, Schedule]], rng: random.Random) -> Schedule:
        low = min(0, ranked[-1][0])
        return rng.choices([s for _, s in ranked], [f - low + 1e-6 for f, _ in ranked])[0]
