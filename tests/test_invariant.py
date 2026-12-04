import pytest
from pathlib import Path

from orderbook.events import read_order_flow_csv
from orderbook.simulator import Simulator
from helpers import replay_and_check_invariant, generate_events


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

@pytest.mark.parametrize("seed", range(100))
def test_seeded_random_stream_invariant(seed):
    events_list = list(enumerate(generate_events(seed, 1000)))

    simulation_stats = replay_and_check_invariant(Simulator(), events_list)

    assert simulation_stats.trades > 0, f"seed {seed}: there are no trades"
    assert simulation_stats.sweeps > 0, f"seed {seed}: there are no sweeps"
    assert simulation_stats.cancels_succeeded > 0, f"seed {seed}: there are no succeeded cancels"
    assert simulation_stats.cancels_rejected > 0, f"seed {seed}: there are no rejected cancels"
    assert simulation_stats.duplicate_id_rejections > 0, f"seed {seed}: there are no duplicate id rejections"

    assert simulation_stats.max_bid_levels > 1, f"seed {seed}: Only single bid level is used"
    assert simulation_stats.max_ask_levels > 1, f"seed {seed}: Only single ask level is used"