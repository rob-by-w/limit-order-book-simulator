"""Lazy-deletion experiment: does a lookup after a burst of cancels get slow?

This tests a claim the README already makes ("a single lookup can
occasionally be slow after a burst of cancels").

Run (from the repo root, after `pip install -e .`):
    python benchmarks/bench_stale_heap.py
"""
import collections
from dataclasses import dataclass

from workloads import stale_heap_setup
from timing import timer, repeat_with_warm_up
from orderbook.order import Side
from orderbook.simulator import Simulator

WARM_UP_COUNT = 5
TRIAL_COUNT = 1000
STALE_ENTRY_COUNTS = (0, 10, 100, 1_000, 10_000)


# HYPOTHESIS (written before any data; all claims are about medians)
# Per-entry cost = (slow median at N - slow median at N = 0) / N.
# 1. Slow call: the first best_*() after the burst pops N stale entries, so total
#    time grows near-linearly with N. Estimated from measured pieces (ordered heap):
#      N = 100:    heappop 103.8 ns + 22.7 ns other loop-body work = ~126 ns per entry
#      N = 10,000: heappop 209.5 ns + 22.7 ns                      = ~232 ns per entry
#    Allowed band (1.5x either side): N = 100: 85-190 ns; N = 10,000: 155-350 ns.
#    Per-entry cost rises with N because heappop is O(log n): the expected ratio
#    (N = 10,000 over N = 100) is about 1.8. N = 10 is dominated by fixed overhead
#    and is not used in the thresholds.
# 2. Fast call: within 2 ticks (~84 ns) of the N = 0 slow call median, at every N.
# 3. Bids and asks behave the same (same code path apart from the sign).
# REFUTED IF:
#   (a) per-entry cost falls outside the band above at N = 100 or N = 10,000
#       (flat time included, since that gives a per-entry cost near 0),
#   (b) the ratio of per-entry cost, N = 10,000 over N = 100, is outside 1.2-3.0,
#   (c) the fast median at any N is more than 2 ticks above the N = 0 slow median,
#   (d) bid and ask slow medians differ by more than 15% at the same N >= 1,000.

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


def sweep(side: Side, stale_entry_list: tuple[int, ...] = STALE_ENTRY_COUNTS,
          warm_up_count: int = WARM_UP_COUNT, trial_count: int = TRIAL_COUNT) -> dict[int, tuple[StaleHeapTrial, ...]]:
    if len(stale_entry_list) == 0:
        raise ValueError("Input stale entry list contains no entries")

    if len(stale_entry_list) != len(set(stale_entry_list)):
        stale_entry_duplicate = [stale_entry for stale_entry, count in collections.Counter(stale_entry_list).items() if
                                 count > 1]

        raise ValueError(f"Input stale entry list contains duplicate entries: {stale_entry_duplicate}")

    negative_stale_entry = [stale_entry for stale_entry in stale_entry_list if stale_entry < 0]
    if len(negative_stale_entry) > 0:
        raise ValueError(f"Input stale entry list contains negative entries: {negative_stale_entry}")

    time_result_dict = {}
    for no_of_stale_entries in stale_entry_list:
        time_result_dict[no_of_stale_entries] = collect_trials(no_of_stale_entries, side, warm_up_count, trial_count)

    return time_result_dict


def check_live_prices(sweep_result: dict[int, tuple[StaleHeapTrial, ...]], side: Side) -> None:
    if len(sweep_result) == 0:
        raise ValueError("Sweep result contains no entries")

    for no_of_stale_entries, trial_result_list in sweep_result.items():
        if len(trial_result_list) == 0:
            raise ValueError(f"Trial results for N={no_of_stale_entries} contain no entries")

        expected_price = no_of_stale_entries + 1 if side == Side.BID else 2 * no_of_stale_entries + 1

        for idx, trial_result in enumerate(trial_result_list, start=1):
            if trial_result.slow_best_price != expected_price:
                raise RuntimeError(
                    f"Slow best price is not same as expected price for N={no_of_stale_entries}, trial number={idx}, "
                    f"slow best price={trial_result.slow_best_price}, expected={expected_price}")

            if trial_result.fast_best_price != expected_price:
                raise RuntimeError(
                    f"Fast best price is not same as expected price for N={no_of_stale_entries}, trial number={idx}, "
                    f"fast best price={trial_result.fast_best_price}, expected={expected_price}")

    return None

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
