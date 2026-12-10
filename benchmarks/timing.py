"""Timing and statistics helpers shared by every benchmark.

Nothing in this file knows about order books. It only knows how to time
things and summarize the numbers.
"""
import statistics
import time
from dataclasses import dataclass
from typing import TypeVar, Generic
from collections.abc import Callable, Sequence

WARM_UP_LOOP = 10

# Monotonic, non-adjustable, highest-resolution clock; all timings are stored as integer nanoseconds.
_clock = time.perf_counter_ns


def time_overhead(sample_number: int) -> Summary:
    if sample_number < 1:
        raise ValueError(f"Sample number must be greater than 0, got {sample_number}")

    def empty_function():
        return None

    for _ in range(WARM_UP_LOOP):
        timer(empty_function)

    output_time_list = [timer(empty_function).elapsed_ns for _ in range(sample_number)]

    return summarize(output_time_list)


T = TypeVar("T")


@dataclass(frozen=True)
class TimerResult(Generic[T]):
    elapsed_ns: int
    function_output: T


def timer(func_to_measure: Callable[[], T]) -> TimerResult[T]:
    start_time = _clock()
    result = func_to_measure()
    end_time = _clock()

    return TimerResult(end_time - start_time, result)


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
