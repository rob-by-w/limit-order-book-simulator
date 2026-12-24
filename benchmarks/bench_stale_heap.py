"""Lazy-deletion experiment: does a lookup after a burst of cancels get slow?

This tests a claim the README already makes ("a single lookup can
occasionally be slow after a burst of cancels").

Run (from the repo root, after `pip install -e .`):
    python benchmarks/bench_stale_heap.py
"""
import collections
from dataclasses import dataclass

from workloads import stale_heap_setup
from timing import timer, repeat_with_warm_up, summarize, percentiles, format_time_ns
from orderbook.order import Side
from orderbook.simulator import Simulator

WARM_UP_COUNT = 5
TRIAL_COUNT = 1000
STALE_ENTRY_COUNTS = (0, 10, 100, 1_000, 10_000)

NO_SWEEP_RESULT_ERROR_MSG = "Sweep result contains no entries"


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


SweepResult = dict[int, tuple[StaleHeapTrial, ...]]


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
          warm_up_count: int = WARM_UP_COUNT, trial_count: int = TRIAL_COUNT) -> SweepResult:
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


def check_live_prices(sweep_result: SweepResult, side: Side) -> None:
    if len(sweep_result) == 0:
        raise ValueError(NO_SWEEP_RESULT_ERROR_MSG)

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


@dataclass(frozen=True)
class StaleHeapTrialSummary:
    no_of_stale_entries: int
    sample_count: int
    slow_median_ns: float
    slow_p99_ns: float
    fast_median_ns: float
    fast_p99_ns: float
    per_entry_cost_ns: float | None


def summarize_stale_heap_sweep(sweep_result: SweepResult) -> tuple[
    StaleHeapTrialSummary, ...]:
    if len(sweep_result) == 0:
        raise ValueError(NO_SWEEP_RESULT_ERROR_MSG)

    output_list = []
    baseline_time = None

    for no_of_stale_entries, trial_result_list in sweep_result.items():
        if len(trial_result_list) == 0:
            raise ValueError(f"Trial results for N={no_of_stale_entries} contain no entries")

    if 0 in sweep_result:
        baseline_slow_time_list = [baseline_result.slow_elapsed_ns for baseline_result in sweep_result[0]]
        baseline_time = summarize(baseline_slow_time_list).median_time

    for no_of_stale_entries, trial_result_list in sweep_result.items():
        sample_count = len(trial_result_list)
        per_entry_cost = None

        baseline_slow_time_list = [trial_result.slow_elapsed_ns for trial_result in trial_result_list]
        fast_time_list = [trial_result.fast_elapsed_ns for trial_result in trial_result_list]

        slow_time_median = summarize(baseline_slow_time_list).median_time

        if baseline_time is not None and no_of_stale_entries > 0:
            per_entry_cost = (slow_time_median - baseline_time) / no_of_stale_entries

        output_list.append(StaleHeapTrialSummary(
            no_of_stale_entries=no_of_stale_entries,
            sample_count=sample_count,
            slow_median_ns=slow_time_median,
            slow_p99_ns=percentiles(baseline_slow_time_list).p99,
            fast_median_ns=summarize(fast_time_list).median_time,
            fast_p99_ns=percentiles(fast_time_list).p99,
            per_entry_cost_ns=per_entry_cost
        ))

    return tuple(output_list)


# TODO (baselines): measure two floors and subtract or report them:
#     - pure timer overhead (empty region, from timing.py)
#     - the N = 0 lookup (timer overhead + clean-heap lookup)
#   Report the slow call as "cost above the N = 0 baseline".


PROP_COLUMN_MAP = [("no_of_stale_entries", "Stale Entries", "count"),
                   ("sample_count", "Samples", "count"),
                   ("per_entry_cost_ns", "Per Entry Cost", "time"),
                   ("slow_median_ns", "Slow Median", "time"),
                   ("slow_p99_ns", "Slow p99", "time"),
                   ("fast_median_ns", "Fast Median", "time"),
                   ("fast_p99_ns", "Fast p99", "time")]


def format_stale_heap_summary_data(stale_heap_summary_list: tuple[StaleHeapTrialSummary, ...]) -> list[list[int | str]]:
    """Format sweep summaries as an aligned text table, sorted by stale-entry count."""
    stale_heap_summary_data = []

    for trial_summary in stale_heap_summary_list:
        current_trial = []
        for prop, _, unit in PROP_COLUMN_MAP:
            trial_value = getattr(trial_summary, prop)
            if unit == "time":
                trial_value = format_time_ns(trial_value)

            current_trial.append(trial_value)

        stale_heap_summary_data.append(current_trial)

    return stale_heap_summary_data


def generate_stale_heap_sweep_table(stale_heap_summary_list: tuple[StaleHeapTrialSummary, ...], side: Side) -> str:
    if len(stale_heap_summary_list) == 0:
        raise ValueError("Stale heap summary list is empty")

    ordered_stale_heap_summary_list = sorted(stale_heap_summary_list, key=lambda x: x.no_of_stale_entries)

    title_line = f"{side.name} side\n"

    table_column_name = [col for _, col, _ in PROP_COLUMN_MAP]

    table_row_data = format_stale_heap_summary_data(ordered_stale_heap_summary_list)

    column_width_list = [max(len(str(item)) for item in col) for col in zip(table_column_name, *table_row_data)]
    table_row_format = "  ".join(f"{{:>{column_width}}}" for column_width in column_width_list)

    table_lines = []
    for table_row in [table_column_name] + table_row_data:
        table_lines.append(table_row_format.format(*table_row))

    return title_line + "\n".join(table_lines) + "\n"

# TODO (entry point): main() guarded so importing runs nothing.
