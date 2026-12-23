"""Timing and statistics helpers shared by every benchmark.

Nothing in this file knows about order books. It only knows how to time
things and summarize the numbers.
"""
import math
import os
import platform
import statistics
import time
from dataclasses import dataclass
from statistics import quantiles
from typing import TypeVar, Generic
from collections.abc import Callable, Sequence

WARM_UP_LOOP = 10

NS_PER_SECOND = 1_000_000_000
NS_PER_MS = 1_000_000
NS_PER_US = 1_000

TIME_UNIT_TUPLE = (
    (NS_PER_US, "us"),
    (NS_PER_MS, "ms"),
    (NS_PER_SECOND, "s"),
)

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


@dataclass(frozen=True)
class Percentiles:
    p50: float
    p99: float
    p99_9: float
    sample_count: int


def percentiles(time_list: Sequence[int]) -> Percentiles:
    """Return p50, p99 and p99.9 of the given timing samples.

    Values are interpolated between neighboring samples, so a percentile can
    be a number that never occurred (the "inclusive" method keeps every value
    within the observed min and max).

    A percentile is only meaningful with enough samples: p99 needs roughly 100
    or more to differ from the max, and p99.9 roughly 1,000. The result carries
    sample_count so a report can show how many samples each number rests on.

    Raises ValueError if fewer than 2 samples are given. The input is not modified.
    """
    if len(time_list) < 2:
        raise ValueError(f"Input samples are less than 2, got {len(time_list)} samples")

    quantiles_list = quantiles(time_list, n=1000, method="inclusive")

    return Percentiles(p50=quantiles_list[499], p99=quantiles_list[989], p99_9=quantiles_list[998],
                       sample_count=len(time_list))


@dataclass(frozen=True)
class EnvInfo:
    python_version: str
    python_implementation: str
    os_name: str
    os_release: str
    machine_architecture: str
    cpu_count: int | None
    clock_resolution_ns: float


def collect_env_info() -> EnvInfo:
    return EnvInfo(
        python_version=platform.python_version(),
        python_implementation=platform.python_implementation(),
        os_name=platform.system(),
        os_release=platform.release(),
        machine_architecture=platform.machine(),
        cpu_count=os.cpu_count(),
        clock_resolution_ns=time.get_clock_info("perf_counter").resolution * NS_PER_SECOND,
    )


def format_env_info(env_info: EnvInfo) -> str:
    python_info = f"Python {env_info.python_version} ({env_info.python_implementation})"
    os_info = f"{env_info.os_name} {env_info.os_release} {env_info.machine_architecture}"
    cpu_info = f"{env_info.cpu_count if env_info.cpu_count is not None else 'unknown'} CPUs"
    clock_info = f"perf_counter resolution {format_time_ns(env_info.clock_resolution_ns)}"

    return f"{python_info} | {os_info} | {cpu_info} | {clock_info}"


def format_time_ns(time_ns: float | None) -> str:
    if time_ns is None:
        return "n/a"

    if not math.isfinite(time_ns):
        raise ValueError(f"Input time must be a finite number, got {time_ns}")

    rounded_time_ns = round(time_ns, 0)

    if abs(rounded_time_ns) < NS_PER_US:
        return f"{int(rounded_time_ns)} ns"

    for unit_conversion, unit_notation in TIME_UNIT_TUPLE[:-1]:
        converted_time = round(time_ns / unit_conversion, 2)

        if abs(converted_time) < 1000:
            return f"{converted_time:.2f} {unit_notation}"

    converted_time = round(time_ns / NS_PER_SECOND, 2)

    return f"{converted_time:.2f} s"
