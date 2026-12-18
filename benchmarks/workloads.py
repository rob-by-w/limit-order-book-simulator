"""Builders for benchmark inputs.

Rule for this whole file: everything here runs BEFORE the timer starts.
Each builder returns ready-to-time state and does no timing itself.
"""
from orderbook.events import New, Cancel, Rejection
from orderbook.order import Side
from orderbook.simulator import Simulator

# TODO (decision): the seeded generator lives in tests/. Decide whether to
#   (a) import it, or (b) write a benchmark-specific generator here.
#   Think: your test generator gives ~50% trades per event. Real exchange
#   feeds are mostly cancels/modifies with few trades. Is that mix what you
#   want to benchmark? Whatever you choose, write the reason in a comment.


# TODO (materialized events): build a LIST of events (never a lazy generator,
#   or generation cost leaks into the timed loop).
#   Parameters to expose: number of events, seed, fraction of cancels,
#   price range, quantity range.
#   Document what mix each preset represents (e.g. "trade-heavy" vs
#   "cancel-heavy, exchange-like").


# TODO (fresh simulator): one small function that returns a brand-new
#   Simulator. Every repetition and every warm-up must call it.
#   Why: reusing a simulator turns the replay into duplicate-id rejections.


# TODO (resting liquidity): a builder that fills one side of the book with
#   resting orders BEFORE timing.
#   Inputs: side, number of orders, number of distinct price levels,
#   orders per level.
#   Output: a simulator whose book is in the requested state.
#   Edge cases: keep the book uncrossed; ids must be unique; integer ticks
#   (N levels needs N distinct tick values, not a fixed 90-110 range).


# TODO (scenario setups): one builder per New-event path you listed:
#     - rests at a NEW price level
#     - rests at an EXISTING price level
#     - fully fills against one resting order
#     - sweeps k price levels
#     - partially fills, then rests the remainder
#   Each returns (simulator, events_to_time). The events to time must hit
#   exactly ONE path. Mixed paths give a blended, meaningless number.


BASE_QUANTITY = 1


def stale_heap_setup(no_of_stale_entries: int, side: Side) -> Simulator:
    if no_of_stale_entries < 0:
        raise ValueError(f"No of stale entries is negative, got {no_of_stale_entries}")

    lowest_price = no_of_stale_entries + 1
    base_cancel_timestamp = no_of_stale_entries

    simulator = Simulator()

    # Rest orders worst price first, best last (bids ascending, asks descending); insertion order shapes the heap,
    # so it affects the cost of the pops.
    price_range = [lowest_price + price for price in range(no_of_stale_entries + 1)]
    if side == Side.ASK:
        price_range.reverse()

    live_price = price_range[0]
    cancel_id_list = []

    for idx, price in enumerate(price_range, start=1):
        process_event_output = simulator.process_event(New(f"ORD_{idx}", side, price, BASE_QUANTITY, idx))

        if process_event_output.rejection is not None:
            raise RuntimeError(f"New ORD_{idx} is rejected due to {process_event_output.rejection}")

        if process_event_output.trades:
            raise RuntimeError(f"New ORD_{idx} generates trades: {process_event_output.trades}")

        if price != live_price:
            cancel_id_list.append(f"ORD_{idx}")

    for idx, cancel_id in enumerate(cancel_id_list, start=1):
        process_event_output = simulator.process_event(Cancel(cancel_id, base_cancel_timestamp + 1 + idx))

        if process_event_output.rejection is not None:
            raise RuntimeError(f"Cancel {cancel_id} is rejected due to {process_event_output.rejection}")

    return simulator
