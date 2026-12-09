"""Timing and statistics helpers shared by every benchmark.

Nothing in this file knows about order books. It only knows how to time
things and summarize the numbers.
"""
import statistics
from dataclasses import dataclass
from typing import Sequence, List


# TODO (clock): pick ONE clock for the whole benchmark suite and define it
#   here, so every benchmark uses the same one. Write a one-line comment
#   explaining why you chose it (monotonic? resolution? can it jump?).
#   Decide on the unit you store (float seconds vs integer nanoseconds)
#   and document it. Everything downstream must use the same unit.


# TODO (timer overhead): a function that measures the cost of the timer itself
#   by timing an EMPTY region many times.
#   Output: the floor (e.g. the minimum) you will compare real results against.
#   Edge case: what is the right number of samples for a stable floor?


# TODO (time one run): a function that times a zero-argument callable once.
#   Input: a callable. Setup must already be done by the caller.
#   Output: elapsed time in your chosen unit.
#   Think: should it return the callable's own result too? Why might you
#   need that (hint: sanity checks that the run did real work)?


# TODO (repeat with warm-up): a function that runs a scenario several times.
#   Inputs: a "factory" that builds FRESH state (new Simulator, events),
#   a function that times that state, number of warm-up runs, number of
#   timed repetitions.
#   Responsibilities:
#     - fresh state for EVERY run, including warm-up (ids are unique per session)
#     - building state is never inside the timed region
#     - warm-up results are discarded
#   Output: the list of per-repetition timings.


# TODO (summaries): two kinds of summary, kept separate on purpose.
#   1) Repetitions of a whole workload (few samples, ~5-15):
#      min, median, max (or IQR). Percentiles are meaningless at this size.
#   2) Per-event latency samples (thousands):
#      p50, p99, p99.9.
#   Edge cases: empty list, a single sample, fewer samples than a
#   percentile needs. Decide what each case returns or raises.

@dataclass(frozen=True)
class Summary:
    min_time: float
    max_time: float
    median_time: float
    sample_count: int


def summarize(time_list: Sequence[float]) -> Summary:
    if len(time_list) == 0:
        raise ValueError("Input time list is empty")

    return Summary(min_time=min(time_list), max_time=max(time_list), median_time=statistics.median(time_list),
                   sample_count=len(time_list))

# TODO (environment): a function that returns a short description of the
#   machine: Python version, OS/platform, CPU info you can get from the
#   standard library. Every benchmark prints it with its results, because
#   absolute numbers mean nothing without it.


# TODO (formatting): a small helper that turns your stored unit into a
#   readable string (e.g. choose us/ms automatically). Keep printing
#   concerns here, out of the benchmark logic.
