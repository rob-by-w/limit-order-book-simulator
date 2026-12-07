"""Builders for benchmark inputs.

Rule for this whole file: everything here runs BEFORE the timer starts.
Each builder returns ready-to-time state and does no timing itself.
"""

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


# TODO (stale-heap setup): a builder for the lazy-deletion experiment.
#   Inputs: N (number of stale entries), side.
#   Build order matters:
#     1) rest one order per price (N + 1 distinct levels, uncrossed)
#     2) cancel the N BEST levels through the public API
#     3) nothing else touches the book (no New events, no best_*() calls)
#   Output: the simulator, left in the stale state, with one live level behind
#   the cancelled ones.
