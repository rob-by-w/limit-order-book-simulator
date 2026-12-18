import pytest

from workloads import stale_heap_setup

from orderbook.order import Side
from orderbook.simulator import Simulator


def get_heap_length(simulator: Simulator, side) -> int:
    return len(simulator.order_book.bid_heap) if side == Side.BID else len(simulator.order_book.ask_heap)


def get_best_price(simulator: Simulator, side) -> int | None:
    return simulator.order_book.best_bid() if side == Side.BID else simulator.order_book.best_ask()


@pytest.mark.parametrize("side", [
    Side.BID, Side.ASK
])
def test_negative_no_of_stale_heap_entries(side):
    with pytest.raises(ValueError, match="No of stale entries is negative, got"):
        stale_heap_setup(-1, side)


@pytest.mark.parametrize("no_of_stale_heap_entries, side", [
    (5, Side.BID),
    (0, Side.BID),
    (5, Side.ASK),
    (0, Side.ASK),
])
def test_stale_heap_setup_stale_state_exist(no_of_stale_heap_entries, side):
    simulator = stale_heap_setup(no_of_stale_heap_entries, side)

    heap_entries = get_heap_length(simulator, side)
    live_levels = len(simulator.order_book.depth(side))

    assert heap_entries == no_of_stale_heap_entries + 1
    assert live_levels == 1


@pytest.mark.parametrize("no_of_stale_heap_entries, side, expected_best_price", [
    (5, Side.BID, 6),
    (0, Side.BID, 1),
    (5, Side.ASK, 11),
    (0, Side.ASK, 1),
])
def test_stale_level_is_removed_after_best_bid_ask_call(no_of_stale_heap_entries, side, expected_best_price):
    simulator = stale_heap_setup(no_of_stale_heap_entries, side)

    heap_entries_before_call = get_heap_length(simulator, side)

    best_price = get_best_price(simulator, side)

    heap_entries_after_call = get_heap_length(simulator, side)

    assert heap_entries_before_call - heap_entries_after_call == no_of_stale_heap_entries
    assert heap_entries_after_call == 1
    assert best_price == expected_best_price


@pytest.mark.parametrize("no_of_stale_heap_entries, side", [
    (5, Side.BID),
    (0, Side.BID),
    (5, Side.ASK),
    (0, Side.ASK),
])
def test_second_best_bid_ask_call_return_same_price_and_heap_length(no_of_stale_heap_entries, side):
    simulator = stale_heap_setup(no_of_stale_heap_entries, side)

    best_price_first_call = get_best_price(simulator, side)
    heap_entries_first_call = get_heap_length(simulator, side)

    best_price_second_call = get_best_price(simulator, side)
    heap_entries_second_call = get_heap_length(simulator, side)

    assert heap_entries_first_call == heap_entries_second_call == 1
    assert best_price_first_call == best_price_second_call
