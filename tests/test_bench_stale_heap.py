import itertools

import pytest

from workloads import stale_heap_setup
from bench_stale_heap import run_trial, collect_trials, TRIAL_COUNT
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
