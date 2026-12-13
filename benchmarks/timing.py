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
S = TypeVar("S")


@dataclass(frozen=True)
class TimerResult(Generic[T]):
    elapsed_ns: int
    function_output: T


def timer(func_to_measure: Callable[[], T]) -> TimerResult[T]:
    start_time = _clock()
    result = func_to_measure()
    end_time = _clock()

    return TimerResult(end_time - start_time, result)


def repeat_with_warm_up(factory_func: Callable[[], S], run_func: Callable[[S], T], no_of_warm_up_runs: int,
                        no_of_timed_reps: int) -> tuple[TimerResult[T], ...]:
    """Run a scenario repeatedly, building fresh state for every run.

    For each run (warm-ups included), factory_func is called to build new
    state, and run_func is then called with that state. Only the run_func
    call is timed. Building the state is never inside the timed region.

    Warm-up runs are executed but their timings are discarded. A warm-up
    count of 0 skips warm-up.

    Returns one TimerResult per timed repetition, in order. Each holds the
    elapsed nanoseconds and whatever run_func returned.

    Raises ValueError if no_of_warm_up_runs is negative or no_of_timed_reps
    is less than 1. Validation happens before any factory call.
    """

    if no_of_warm_up_runs < 0:
        raise ValueError(f"Number of warm up runs must be 0 or greater, got {no_of_warm_up_runs}")

    if no_of_timed_reps <= 0:
        raise ValueError(f"Number of timed reps must be greater than 0, got {no_of_timed_reps}")

    output_list = []

    for _ in range(no_of_warm_up_runs):
        fresh_state = factory_func()
        timer(lambda: run_func(fresh_state))

    for _ in range(no_of_timed_reps):
        fresh_state = factory_func()
        output_list.append(timer(lambda: run_func(fresh_state)))

    return tuple(output_list)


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
