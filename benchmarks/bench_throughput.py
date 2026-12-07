"""Throughput benchmark: how many events per second, per scenario.

Run (from the repo root, after `pip install -e .`):
    python benchmarks/bench_throughput.py
"""

# TODO (scenarios): a table of named scenarios, one per path from
#   workloads.py, plus one "realistic mix" scenario.
#   Report each separately. Never add them into one number.


# TODO (timed region): for each repetition, time the WHOLE loop over the
#   events and divide by the event count. Per-event timing is the wrong tool
#   here: timer overhead would be comparable to the work.
#   The loop contains process_event calls and nothing else (no stats
#   counting, no depth(), no invariant checks).


# TODO (sanity check, OUTSIDE the timed region): after each run, verify the
#   run did the work you think it did. For example:
#     - rest-only scenarios produced zero trades and zero rejections
#     - fill scenarios produced the expected number of trades
#     - no duplicate-id rejections slipped in
#   If a check fails, the benchmark must fail loudly rather than print a
#   fast but meaningless number.


# TODO (repetitions): warm-up runs (discarded), then several timed runs,
#   each with a FRESH simulator and freshly built state.
#   Decide the event count so one run lasts long enough to measure
#   (tens of ms or more). Write down why you chose it.


# TODO (cancel cost): a scenario that times cancels on their own:
#   cancel the top order vs cancel a non-top order in a deep level.
#   Setup builds the resting orders first. Think about what the timed
#   region contains and what happens to the heap in each case.


# TODO (output): print the environment line first, then one row per scenario:
#   name, events, min / median / max time, events per second (derived from
#   the min or median; say which).


# TODO (entry point): a main() that runs everything, guarded so importing
#   this file runs nothing.
