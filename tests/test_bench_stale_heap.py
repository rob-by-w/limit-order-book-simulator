import itertools
import re

import pytest

from workloads import stale_heap_setup
from bench_stale_heap import TRIAL_COUNT, NO_SWEEP_RESULT_ERROR_MSG, StaleHeapTrial, StaleHeapTrialSummary, run_trial, \
    collect_trials, sweep, check_live_prices, summarize_stale_heap_sweep, generate_stale_heap_sweep_table

from orderbook.order import Side
from orderbook.simulator import Simulator


def get_heap_length(simulator: Simulator, side: Side) -> int:
    return len(simulator.order_book.bid_heap) if side == Side.BID else len(simulator.order_book.ask_heap)


class FakeOrderBook:
    def __init__(self):
        self.bid_prices = itertools.count(1)
        self.ask_prices = itertools.count(100, 100)
        self.bid_calls = 0
        self.ask_calls = 0

    def best_bid(self):
        self.bid_calls += 1
        return next(self.bid_prices)

    def best_ask(self):
        self.ask_calls += 1
        return next(self.ask_prices)


class FakeSimulator:
    def __init__(self):
        self.order_book = FakeOrderBook()


@pytest.fixture
def fake_simulator():
    return FakeSimulator()


@pytest.mark.parametrize(
    "side, expected_slow_best_price, expected_fast_best_price, expected_bid_calls, expected_ask_calls", [
        (Side.BID, 1, 2, 2, 0),
        (Side.ASK, 100, 200, 0, 2)
    ])
def test_run_trial_on_fake_simulator(fake_simulator, side, expected_slow_best_price, expected_fast_best_price,
                                     expected_bid_calls, expected_ask_calls):
    trial_result = run_trial(fake_simulator, side)

    assert trial_result.slow_best_price == expected_slow_best_price
    assert trial_result.fast_best_price == expected_fast_best_price
    assert fake_simulator.order_book.bid_calls == expected_bid_calls
    assert fake_simulator.order_book.ask_calls == expected_ask_calls


@pytest.mark.parametrize("no_of_stale_heap_entries, side, expected_best_price", [
    (5, Side.BID, 6),
    (0, Side.BID, 1),
    (5, Side.ASK, 11),
    (0, Side.ASK, 1),
])
def test_slow_and_fast_call_return_live_price(no_of_stale_heap_entries, side, expected_best_price):
    simulator = stale_heap_setup(no_of_stale_heap_entries, side)

    trial_result = run_trial(simulator, side)

    assert trial_result.slow_best_price == expected_best_price
    assert trial_result.fast_best_price == expected_best_price


@pytest.mark.parametrize("no_of_stale_heap_entries, side", [
    (5, Side.BID),
    (0, Side.BID),
    (5, Side.ASK),
    (0, Side.ASK),
])
def test_heap_length_is_one_after_trial_run(no_of_stale_heap_entries, side):
    simulator = stale_heap_setup(no_of_stale_heap_entries, side)
    run_trial(simulator, side)

    heap_length_after_run_trial = get_heap_length(simulator, side)

    assert heap_length_after_run_trial == 1


@pytest.mark.parametrize("no_of_stale_heap_entries, side", [
    (5, Side.BID),
    (0, Side.BID),
    (5, Side.ASK),
    (0, Side.ASK),
])
def test_trial_time_result_is_non_negative_integer(no_of_stale_heap_entries, side):
    simulator = stale_heap_setup(no_of_stale_heap_entries, side)
    trial_result = run_trial(simulator, side)

    assert isinstance(trial_result.slow_elapsed_ns, int)
    assert isinstance(trial_result.fast_elapsed_ns, int)

    assert trial_result.slow_elapsed_ns >= 0
    assert trial_result.fast_elapsed_ns >= 0


@pytest.mark.parametrize("no_of_stale_heap_entries, side, warm_up_count, trial_count", [
    (10, Side.BID, 2, 3),
    (10, Side.ASK, 2, 3),
])
def test_collect_trials_return_exact_number_of_trials(no_of_stale_heap_entries, side, warm_up_count, trial_count):
    trial_result = collect_trials(no_of_stale_heap_entries, side, warm_up_count, trial_count)

    assert len(trial_result) == trial_count


@pytest.mark.parametrize("no_of_stale_heap_entries, side, expected_price", [
    (5, Side.BID, 6),
    (0, Side.BID, 1),
    (5, Side.ASK, 11),
    (0, Side.ASK, 1),
])
def test_collect_trials_return_correct_price(no_of_stale_heap_entries, side, expected_price):
    trial_result = collect_trials(no_of_stale_heap_entries, side)

    assert len(trial_result) == TRIAL_COUNT
    assert all([result.slow_best_price == expected_price for result in trial_result])
    assert all([result.fast_best_price == expected_price for result in trial_result])


def test_collect_trials_default_trial_count():
    trial_result = collect_trials(0, Side.BID)

    assert len(trial_result) == TRIAL_COUNT


@pytest.mark.parametrize("stale_entry_list, side", [
    ((0, 3, 5), Side.BID),
    ((0, 3, 5), Side.ASK),
])
def test_sweep_output_dict_keys_match_input_stale_heap_entries(stale_entry_list, side):
    sweep_result = sweep(side, stale_entry_list, 3, 5)

    assert tuple(sweep_result) == stale_entry_list


@pytest.mark.parametrize("stale_entry_list, side, trial_count", [
    ((0, 3, 5), Side.BID, 5),
    ((0, 3, 5), Side.ASK, 5),
])
def test_every_sweep_entry_matches_input_trial_count(stale_entry_list, side, trial_count):
    sweep_result = sweep(side, stale_entry_list, 3, trial_count)

    for result in sweep_result.values():
        assert len(result) == trial_count


@pytest.mark.parametrize("stale_entry_list, side, expected_prices", [
    ((0, 3, 5), Side.BID, {0: 1, 3: 4, 5: 6}),
    ((0, 3, 5), Side.ASK, {0: 1, 3: 7, 5: 11}),
])
def test_sweep_result_price_follow_each_stale_entry(stale_entry_list, side, expected_prices):
    trial_count = 5

    sweep_result = sweep(side, stale_entry_list, 3, trial_count)

    assert tuple(sweep_result) == tuple(expected_prices)

    for no_of_stale_entries, result_list in sweep_result.items():
        assert len(result_list) == trial_count

        for result in result_list:
            assert result.slow_best_price == expected_prices[no_of_stale_entries]
            assert result.fast_best_price == expected_prices[no_of_stale_entries]


@pytest.mark.parametrize("stale_entry_list, side, duplicate_entry", [
    ((0, 3, 5, 3), Side.BID, [3]),
    ((0, 1, 1, 5, 3), Side.BID, [1]),
    ((0, 0), Side.BID, [0]),
    ((0, 3, 5, 3), Side.ASK, [3]),
    ((0, 1, 1, 5, 3), Side.ASK, [1]),
    ((0, 0), Side.ASK, [0]),
])
def test_sweep_with_duplicate_stale_entries(stale_entry_list, side, duplicate_entry):
    with pytest.raises(ValueError,
                       match=re.escape(f"Input stale entry list contains duplicate entries: {duplicate_entry}")):
        sweep(side, stale_entry_list, 3, 5)


@pytest.mark.parametrize("stale_entry_list, side, negative_entry", [
    ((0, 3, 5, -10), Side.BID, [-10]),
    ((0, 3, 5, -10), Side.ASK, [-10]),
])
def test_sweep_with_negative_stale_entry(stale_entry_list, side, negative_entry):
    with pytest.raises(ValueError,
                       match=re.escape(f"Input stale entry list contains negative entries: {negative_entry}")):
        sweep(side, stale_entry_list, 3, 5)


@pytest.mark.parametrize("side", [
    Side.BID, Side.ASK
])
def test_sweep_with_empty_stale_entry_list(side):
    with pytest.raises(ValueError, match="Input stale entry list contains no entries"):
        sweep(side, [], 3, 5)


def make_trial(slow_price, fast_price, slow_elapsed_time=0, fast_elapsed_time=0):
    return StaleHeapTrial(slow_elapsed_ns=slow_elapsed_time, slow_best_price=slow_price,
                          fast_elapsed_ns=fast_elapsed_time, fast_best_price=fast_price)


@pytest.mark.parametrize("sweep_result, side", [
    ({0: (make_trial(1, 1), make_trial(1, 1)),
      3: (make_trial(4, 4), make_trial(4, 4)), }, Side.BID),
    ({0: (make_trial(1, 1), make_trial(1, 1)),
      3: (make_trial(7, 7), make_trial(7, 7)), }, Side.ASK)
])
def test_check_live_prices_return_none_for_correct_input(sweep_result, side):
    assert check_live_prices(sweep_result, side) is None


@pytest.mark.parametrize("sweep_result, side, wrong_n, wrong_trial_number, wrong_price, expected_price", [
    ({0: (make_trial(1, 1), make_trial(3, 1))},
     Side.BID, 0, 2, 3, 1),
    ({3: (make_trial(1, 4), make_trial(4, 4))},
     Side.BID, 3, 1, 1, 4),
    ({0: (make_trial(1, 1), make_trial(1, 1)),
      3: (make_trial(4, 4), make_trial(3, 4))},
     Side.BID, 3, 2, 3, 4),
    ({0: (make_trial(1, 1), make_trial(3, 1))},
     Side.ASK, 0, 2, 3, 1),
    ({3: (make_trial(1, 7), make_trial(7, 7))},
     Side.ASK, 3, 1, 1, 7),
    ({0: (make_trial(1, 1), make_trial(1, 1)),
      3: (make_trial(7, 7), make_trial(3, 7))},
     Side.ASK, 3, 2, 3, 7),
])
def test_check_live_prices_raise_runtime_error_for_wrong_slow_price(sweep_result, side, wrong_n, wrong_trial_number,
                                                                    wrong_price, expected_price):
    with pytest.raises(RuntimeError,
                       match=f"Slow best price is not same as expected price for N={wrong_n}, trial number="
                             f"{wrong_trial_number}, slow best price={wrong_price}, expected={expected_price}"):
        check_live_prices(sweep_result, side)


@pytest.mark.parametrize("sweep_result, side, wrong_n, wrong_trial_number, wrong_price, expected_price", [
    ({0: (make_trial(1, 1), make_trial(1, 3))},
     Side.BID, 0, 2, 3, 1),
    ({3: (make_trial(4, 1), make_trial(4, 4))},
     Side.BID, 3, 1, 1, 4),
    ({0: (make_trial(1, 1), make_trial(1, 1)),
      3: (make_trial(4, 4), make_trial(4, 3))},
     Side.BID, 3, 2, 3, 4),
    ({0: (make_trial(1, 1), make_trial(1, 3))},
     Side.ASK, 0, 2, 3, 1),
    ({3: (make_trial(7, 1), make_trial(7, 7))},
     Side.ASK, 3, 1, 1, 7),
    ({0: (make_trial(1, 1), make_trial(1, 1)),
      3: (make_trial(7, 7), make_trial(7, 3))},
     Side.ASK, 3, 2, 3, 7),
])
def test_check_live_prices_raise_runtime_error_for_wrong_fast_price(sweep_result, side, wrong_n, wrong_trial_number,
                                                                    wrong_price, expected_price):
    with pytest.raises(RuntimeError,
                       match=f"Fast best price is not same as expected price for N={wrong_n}, trial number="
                             f"{wrong_trial_number}, fast best price={wrong_price}, expected={expected_price}"):
        check_live_prices(sweep_result, side)


@pytest.mark.parametrize("sweep_result, side, wrong_n, wrong_trial_number, expected_price", [
    ({0: (make_trial(1, 1), make_trial(None, 1))},
     Side.BID, 0, 2, 1),
    ({3: (make_trial(None, 4), make_trial(4, 4))},
     Side.BID, 3, 1, 4),
    ({0: (make_trial(1, 1), make_trial(None, 1))},
     Side.ASK, 0, 2, 1),
    ({3: (make_trial(None, 7), make_trial(7, 7))},
     Side.ASK, 3, 1, 7),
])
def test_check_live_prices_raise_runtime_error_for_none_slow_price(sweep_result, side, wrong_n, wrong_trial_number,
                                                                   expected_price):
    with pytest.raises(RuntimeError,
                       match=f"Slow best price is not same as expected price for N={wrong_n}, trial number="
                             f"{wrong_trial_number}, slow best price=None, expected={expected_price}"):
        check_live_prices(sweep_result, side)


@pytest.mark.parametrize("sweep_result, side, wrong_n, wrong_trial_number, expected_price", [
    ({0: (make_trial(1, 1), make_trial(1, None))},
     Side.BID, 0, 2, 1),
    ({3: (make_trial(4, None), make_trial(4, 4))},
     Side.BID, 3, 1, 4),
    ({0: (make_trial(1, 1), make_trial(1, None))},
     Side.ASK, 0, 2, 1),
    ({3: (make_trial(7, None), make_trial(7, 7))},
     Side.ASK, 3, 1, 7),
])
def test_check_live_prices_raise_runtime_error_for_none_fast_price(sweep_result, side, wrong_n, wrong_trial_number,
                                                                   expected_price):
    with pytest.raises(RuntimeError,
                       match=f"Fast best price is not same as expected price for N={wrong_n}, trial number="
                             f"{wrong_trial_number}, fast best price=None, expected={expected_price}"):
        check_live_prices(sweep_result, side)


@pytest.mark.parametrize("side", [Side.BID, Side.ASK])
def test_check_live_prices_reject_empty_sweep_result(side):
    with pytest.raises(ValueError, match="Sweep result contains no entries"):
        check_live_prices({}, side)


@pytest.mark.parametrize("sweep_result, side, empty_key", [
    ({0: ()}, Side.BID, 0),
    ({0: (make_trial(1, 1), make_trial(1, 1)),
      3: ()}, Side.BID, 3),
    ({0: ()}, Side.ASK, 0),
    ({0: (make_trial(1, 1), make_trial(1, 1)),
      3: ()}, Side.ASK, 3),
])
def test_check_live_prices_reject_empty_trial_result(sweep_result, side, empty_key):
    with pytest.raises(ValueError, match=f"Trial results for N={empty_key} contain no entries"):
        check_live_prices(sweep_result, side)


@pytest.mark.parametrize("sweep_result, expected_output_dict", [
    ({0: (make_trial(1, 1, 300, 30), make_trial(1, 1, 100, 10), make_trial(1, 1, 200, 20)),
      10: (make_trial(1, 1, 1400, 140), make_trial(1, 1, 1200, 120), make_trial(1, 1, 1300, 130))},
     {0: StaleHeapTrialSummary(
         no_of_stale_entries=0,
         sample_count=3,
         slow_median_ns=200,
         slow_p99_ns=pytest.approx(298),
         fast_median_ns=20,
         fast_p99_ns=pytest.approx(29.8),
         per_entry_cost_ns=None
     ), 10: StaleHeapTrialSummary(
         no_of_stale_entries=10,
         sample_count=3,
         slow_median_ns=1300,
         slow_p99_ns=pytest.approx(1398),
         fast_median_ns=130,
         fast_p99_ns=pytest.approx(139.8),
         per_entry_cost_ns=110
     )}
     )
])
def test_summarize_stale_heap_sweep_return_correct_output(sweep_result, expected_output_dict):
    output_list = summarize_stale_heap_sweep(sweep_result)

    assert len(output_list) == len(sweep_result)
    for output in output_list:
        assert output == expected_output_dict[output.no_of_stale_entries]


@pytest.mark.parametrize("sweep_result", [
    {5: (make_trial(1, 1, 300, 30), make_trial(1, 1, 100, 10), make_trial(1, 1, 200, 20)),
     10: (make_trial(1, 1, 1400, 140), make_trial(1, 1, 1200, 120), make_trial(1, 1, 1300, 130))},
])
def test_summarize_stale_heap_sweep_without_baseline_return_none_per_entry_cost(sweep_result):
    output_list = summarize_stale_heap_sweep(sweep_result)

    assert len(output_list) == len(sweep_result)
    for output in output_list:
        assert output.per_entry_cost_ns is None


@pytest.mark.parametrize("sweep_result, expected_per_entry_cost", [
    ({10: (make_trial(1, 1, 1400, 140), make_trial(1, 1, 1200, 120), make_trial(1, 1, 1300, 130)),
      0: (make_trial(1, 1, 300, 30), make_trial(1, 1, 100, 10), make_trial(1, 1, 200, 20))},
     {10: 110, 0: None}),
    ({10: (make_trial(1, 1, 1400, 140), make_trial(1, 1, 1200, 120), make_trial(1, 1, 1300, 130)),
      5: (make_trial(1, 1, 600, 60), make_trial(1, 1, 800, 80), make_trial(1, 1, 700, 70)),
      0: (make_trial(1, 1, 300, 30), make_trial(1, 1, 100, 10), make_trial(1, 1, 200, 20))},
     {10: 110, 5: 100, 0: None}),
])
def test_summarize_stale_heap_sweep_with_baseline_is_not_first_result(sweep_result, expected_per_entry_cost):
    output_list = summarize_stale_heap_sweep(sweep_result)

    assert len(output_list) == len(sweep_result)
    for output in output_list:
        assert output.per_entry_cost_ns == expected_per_entry_cost[output.no_of_stale_entries]


@pytest.mark.parametrize("sweep_result, expected_no_of_stale_entries, expected_sample_count", [
    ({0: (make_trial(1, 1, 300, 30), make_trial(1, 1, 100, 10), make_trial(1, 1, 200, 20)),
      10: (make_trial(1, 1, 1200, 120), make_trial(1, 1, 1300, 130))},
     (0, 10), (3, 2)),
    ({0: (make_trial(1, 1, 300, 30), make_trial(1, 1, 100, 10), make_trial(1, 1, 200, 20)),
      5: (make_trial(1, 1, 600, 60), make_trial(1, 1, 800, 80), make_trial(1, 1, 700, 70), make_trial(1, 1, 700, 70)),
      10: (make_trial(1, 1, 1200, 120), make_trial(1, 1, 1300, 130))},
     (0, 5, 10), (3, 4, 2)),
])
def test_summarize_stale_heap_sweep_return_in_sweep_result_order(sweep_result, expected_no_of_stale_entries,
                                                                 expected_sample_count):
    output_list = summarize_stale_heap_sweep(sweep_result)

    assert len(output_list) == len(sweep_result)
    for idx, output in enumerate(output_list):
        assert output.no_of_stale_entries == expected_no_of_stale_entries[idx]
        assert output.sample_count == expected_sample_count[idx]


def test_summarize_stale_heap_sweep_with_empty_sweep_result_raise_value_error():
    with pytest.raises(ValueError, match=NO_SWEEP_RESULT_ERROR_MSG):
        summarize_stale_heap_sweep({})


@pytest.mark.parametrize("sweep_result, empty_entry", [
    ({0: (),
      10: (make_trial(1, 1, 1200, 120), make_trial(1, 1, 1300, 130))},
     0),
    ({0: (make_trial(1, 1, 300, 30), make_trial(1, 1, 100, 10), make_trial(1, 1, 200, 20)),
      5: (),
      10: (make_trial(1, 1, 1200, 120), make_trial(1, 1, 1300, 130))},
     5)
])
def test_summarize_stale_heap_sweep_with_empty_trial_result_raise_value_error(sweep_result, empty_entry):
    with pytest.raises(ValueError, match=f"Trial results for N={empty_entry} contain no entries"):
        summarize_stale_heap_sweep(sweep_result)


@pytest.mark.parametrize("sweep_summary_list, side, expected_output", [
    ((StaleHeapTrialSummary(
        no_of_stale_entries=0,
        sample_count=1000,
        slow_median_ns=200,
        slow_p99_ns=298,
        fast_median_ns=20,
        fast_p99_ns=19,
        per_entry_cost_ns=None
    ), StaleHeapTrialSummary(
        no_of_stale_entries=10,
        sample_count=1000,
        slow_median_ns=1300,
        slow_p99_ns=1400,
        fast_median_ns=130,
        fast_p99_ns=140,
        per_entry_cost_ns=110
    )), Side.BID,
     "BID side\n"
     "Stale Entries  Samples  Per Entry Cost  Slow Median  Slow p99  Fast Median  Fast p99\n"
     "            0     1000             n/a       200 ns    298 ns        20 ns     19 ns\n"
     "           10     1000          110 ns      1.30 us   1.40 us       130 ns    140 ns\n"),
    ((StaleHeapTrialSummary(
        no_of_stale_entries=0,
        sample_count=1000,
        slow_median_ns=200,
        slow_p99_ns=298,
        fast_median_ns=20,
        fast_p99_ns=19,
        per_entry_cost_ns=None
    ), StaleHeapTrialSummary(
        no_of_stale_entries=10,
        sample_count=1000,
        slow_median_ns=1300,
        slow_p99_ns=1400,
        fast_median_ns=130,
        fast_p99_ns=140,
        per_entry_cost_ns=110
    ), StaleHeapTrialSummary(
        no_of_stale_entries=100,
        sample_count=1000,
        slow_median_ns=2000,
        slow_p99_ns=2980,
        fast_median_ns=200,
        fast_p99_ns=210,
        per_entry_cost_ns=120
    )), Side.BID,
     "BID side\n"
     "Stale Entries  Samples  Per Entry Cost  Slow Median  Slow p99  Fast Median  Fast p99\n"
     "            0     1000             n/a       200 ns    298 ns        20 ns     19 ns\n"
     "           10     1000          110 ns      1.30 us   1.40 us       130 ns    140 ns\n"
     "          100     1000          120 ns      2.00 us   2.98 us       200 ns    210 ns\n")
])
def test_generate_stale_heap_sweep_table_return_correct_format(sweep_summary_list, side, expected_output):
    assert generate_stale_heap_sweep_table(sweep_summary_list, side) == expected_output


@pytest.mark.parametrize("sweep_summary_list, side, expected_output", [
    ((StaleHeapTrialSummary(
        no_of_stale_entries=10,
        sample_count=1000,
        slow_median_ns=1300,
        slow_p99_ns=1400,
        fast_median_ns=130,
        fast_p99_ns=140,
        per_entry_cost_ns=110
    ), StaleHeapTrialSummary(
        no_of_stale_entries=0,
        sample_count=1000,
        slow_median_ns=200,
        slow_p99_ns=298,
        fast_median_ns=20,
        fast_p99_ns=19,
        per_entry_cost_ns=None
    )), Side.BID,
     "BID side\n"
     "Stale Entries  Samples  Per Entry Cost  Slow Median  Slow p99  Fast Median  Fast p99\n"
     "            0     1000             n/a       200 ns    298 ns        20 ns     19 ns\n"
     "           10     1000          110 ns      1.30 us   1.40 us       130 ns    140 ns\n"),
    ((StaleHeapTrialSummary(
        no_of_stale_entries=10,
        sample_count=1000,
        slow_median_ns=1300,
        slow_p99_ns=1400,
        fast_median_ns=130,
        fast_p99_ns=140,
        per_entry_cost_ns=110
    ), StaleHeapTrialSummary(
        no_of_stale_entries=0,
        sample_count=1000,
        slow_median_ns=200,
        slow_p99_ns=298,
        fast_median_ns=20,
        fast_p99_ns=19,
        per_entry_cost_ns=None
    ), StaleHeapTrialSummary(
        no_of_stale_entries=100,
        sample_count=1000,
        slow_median_ns=2000,
        slow_p99_ns=2980,
        fast_median_ns=200,
        fast_p99_ns=210,
        per_entry_cost_ns=120
    )), Side.BID,
     "BID side\n"
     "Stale Entries  Samples  Per Entry Cost  Slow Median  Slow p99  Fast Median  Fast p99\n"
     "            0     1000             n/a       200 ns    298 ns        20 ns     19 ns\n"
     "           10     1000          110 ns      1.30 us   1.40 us       130 ns    140 ns\n"
     "          100     1000          120 ns      2.00 us   2.98 us       200 ns    210 ns\n")
])
def test_generate_stale_heap_sweep_table_ordered_by_stale_entries(sweep_summary_list, side, expected_output):
    assert generate_stale_heap_sweep_table(sweep_summary_list, side) == expected_output


@pytest.mark.parametrize("sweep_summary_list", [
    ((StaleHeapTrialSummary(
        no_of_stale_entries=10,
        sample_count=1000,
        slow_median_ns=1300,
        slow_p99_ns=1400,
        fast_median_ns=130,
        fast_p99_ns=140,
        per_entry_cost_ns=110
    ), StaleHeapTrialSummary(
        no_of_stale_entries=0,
        sample_count=1000,
        slow_median_ns=200,
        slow_p99_ns=298,
        fast_median_ns=20,
        fast_p99_ns=19,
        per_entry_cost_ns=None
    )))
])
def test_generate_stale_heap_sweep_table_lines_have_same_length(sweep_summary_list):
    output = generate_stale_heap_sweep_table(sweep_summary_list, Side.BID)

    assert len(output.split("\n")) > 3

    table_lines = output.split("\n")[1:-1]
    assert all(len(table_line) == len(table_lines[1]) for table_line in table_lines)


@pytest.mark.parametrize("sweep_summary_list, side, expected_output", [
    ((StaleHeapTrialSummary(
        no_of_stale_entries=0,
        sample_count=10_000_000,
        slow_median_ns=200,
        slow_p99_ns=298,
        fast_median_ns=20,
        fast_p99_ns=19,
        per_entry_cost_ns=None
    ), StaleHeapTrialSummary(
        no_of_stale_entries=10,
        sample_count=10_000_000,
        slow_median_ns=1300,
        slow_p99_ns=1400,
        fast_median_ns=130,
        fast_p99_ns=140,
        per_entry_cost_ns=110
    )), Side.BID,
     "BID side\n"
     "Stale Entries   Samples  Per Entry Cost  Slow Median  Slow p99  Fast Median  Fast p99\n"
     "            0  10000000             n/a       200 ns    298 ns        20 ns     19 ns\n"
     "           10  10000000          110 ns      1.30 us   1.40 us       130 ns    140 ns\n"),
    ((StaleHeapTrialSummary(
        no_of_stale_entries=0,
        sample_count=1000,
        slow_median_ns=1_234_567 * 10 ** 9,
        slow_p99_ns=298,
        fast_median_ns=20,
        fast_p99_ns=19,
        per_entry_cost_ns=None
    ), StaleHeapTrialSummary(
        no_of_stale_entries=10,
        sample_count=1000,
        slow_median_ns=123_456_789 * 10 ** 9,
        slow_p99_ns=1400,
        fast_median_ns=130,
        fast_p99_ns=140,
        per_entry_cost_ns=110
    )), Side.BID,
     "BID side\n"
     "Stale Entries  Samples  Per Entry Cost     Slow Median  Slow p99  Fast Median  Fast p99\n"
     "            0     1000             n/a    1234567.00 s    298 ns        20 ns     19 ns\n"
     "           10     1000          110 ns  123456789.00 s   1.40 us       130 ns    140 ns\n")
])
def test_generate_stale_heap_sweep_table_for_wide_cell(sweep_summary_list, side, expected_output):
    assert generate_stale_heap_sweep_table(sweep_summary_list, side) == expected_output


@pytest.mark.parametrize("sweep_summary_list, side, expected_output", [
    ((StaleHeapTrialSummary(
        no_of_stale_entries=10,
        sample_count=1000,
        slow_median_ns=1300,
        slow_p99_ns=1400,
        fast_median_ns=130,
        fast_p99_ns=140,
        per_entry_cost_ns=110
    ), StaleHeapTrialSummary(
        no_of_stale_entries=0,
        sample_count=1000,
        slow_median_ns=200,
        slow_p99_ns=298,
        fast_median_ns=20,
        fast_p99_ns=19,
        per_entry_cost_ns=None
    )), Side.BID, "BID side"),
    ((StaleHeapTrialSummary(
        no_of_stale_entries=10,
        sample_count=1000,
        slow_median_ns=1300,
        slow_p99_ns=1400,
        fast_median_ns=130,
        fast_p99_ns=140,
        per_entry_cost_ns=110
    ), StaleHeapTrialSummary(
        no_of_stale_entries=0,
        sample_count=1000,
        slow_median_ns=200,
        slow_p99_ns=298,
        fast_median_ns=20,
        fast_p99_ns=19,
        per_entry_cost_ns=None
    )), Side.ASK, "ASK side")
])
def test_generate_stale_heap_sweep_table_side_title(sweep_summary_list, side, expected_output):
    output = generate_stale_heap_sweep_table(sweep_summary_list, side)
    title_line = output.split("\n")[0]

    assert title_line == expected_output


@pytest.mark.parametrize("side", [Side.BID, Side.ASK])
def test_generate_stale_heap_sweep_table_with_empty_input(side):
    with pytest.raises(ValueError, match="Stale heap summary list is empty"):
        generate_stale_heap_sweep_table([], side)
