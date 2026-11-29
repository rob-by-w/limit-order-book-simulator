import pytest
from pathlib import Path

from orderbook.events import read_order_flow_csv
from orderbook.simulator import Simulator
from helpers import replay_and_check_invariant


@pytest.fixture
def simulator():
    return Simulator()


@pytest.mark.parametrize("input_file, is_trade_expected", [
    ("sample_orders.csv", True),
    ("sample_orders_with_errors.csv", True),
    ("sample_full_filled_orders.csv", True),
    ("sample_headers_only.csv", False),
    ("sample_empty_zero_byte.csv", False),
])
def test_invariant_order_book(simulator, input_file, is_trade_expected):
    events = read_order_flow_csv(Path(__file__).parent.parent / "data" / input_file)

    output_stats = replay_and_check_invariant(simulator, events)

    assert bool(output_stats.trades) == is_trade_expected
