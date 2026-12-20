"""Lazy-deletion experiment: does a lookup after a burst of cancels get slow?

This tests a claim the README already makes ("a single lookup can
occasionally be slow after a burst of cancels").

Run (from the repo root, after `pip install -e .`):
    python benchmarks/bench_stale_heap.py
"""
from dataclasses import dataclass

from workloads import stale_heap_setup
from timing import timer, repeat_with_warm_up
from orderbook.order import Side
from orderbook.simulator import Simulator

WARM_UP_COUNT = 5
TRIAL_COUNT = 1000


# TODO (hypothesis, write it down before running): in a comment, state your
#   prediction for how the FIRST best_bid()/best_ask() call after the burst
#   scales with N (number of stale entries), and what result would REFUTE it.
#   Fill this in before you see any data, then compare afterwards.


@dataclass(frozen=True)
class StaleHeapTrial:
    slow_elapsed_ns: int
    slow_best_price: int | None
    fast_elapsed_ns: int
    fast_best_price: int | None


def run_trial(simulator: Simulator, side: Side) -> StaleHeapTrial:
    book = simulator.order_book
    best_price_function = book.best_bid if side == Side.BID else book.best_ask

    slow_trial = timer(best_price_function)
    fast_trial = timer(best_price_function)

    return StaleHeapTrial(slow_elapsed_ns=slow_trial.elapsed_ns, slow_best_price=slow_trial.function_output,
                          fast_elapsed_ns=fast_trial.elapsed_ns, fast_best_price=fast_trial.function_output)


def collect_trials(no_of_stale_entries: int, side: Side,
                   warm_up_count: int = WARM_UP_COUNT, trial_count: int = TRIAL_COUNT) -> tuple[StaleHeapTrial, ...]:
    time_result = repeat_with_warm_up(lambda: stale_heap_setup(no_of_stale_entries, side),
                                      lambda simulator: run_trial(simulator, side), warm_up_count, trial_count)

    return tuple(result.function_output for result in time_result)

# TODO (N sweep): a list of N values, e.g. 0, 10, 100, 1_000, 10_000.
#   N = 0 is your control: the cost of a lookup on a clean heap.


# TODO (one trial): for a given N:
#     1) build the stale state (workloads.py), outside the timer
#     2) time ONE call to best_bid() (or best_ask()) -> "slow call" sample
#     3) time a SECOND call immediately after -> "fast call" sample
#   Nothing else sits inside the timed region.
#   Per-event timing is correct here: use the timer helper from timing.py.
#   Think: should the first and second call be on the same side?


# TODO (sanity check, once, OUTSIDE the timing): before trusting any number,
#   peek at the private heap size and confirm it holds N stale entries
#   (plus the live ones). Confirm the first call removed them and the
#   second found a clean top. Reaching into internals is acceptable for
#   verifying setup, never for the timed code.
#   Also confirm the returned price is the expected live level, not None.


# TODO (repetitions): one setup gives exactly two samples, so repeat the
#   whole trial many times, each with a freshly built book.
#   Choose the number of trials per N (percentiles need many samples).
#   Warm up first, discard the warm-up trials.


# TODO (baselines): measure two floors and subtract or report them:
#     - pure timer overhead (empty region, from timing.py)
#     - the N = 0 lookup (timer overhead + clean-heap lookup)
#   Report the slow call as "cost above the N = 0 baseline".


# TODO (output): one table row per N with:
#   N, slow-call p50 / p99, fast-call p50, and (slow time / N).
#   The last column is the one to look at: near-flat means linear total cost.
#   Print the environment line first.


# TODO (entry point): main() guarded so importing runs nothing.
