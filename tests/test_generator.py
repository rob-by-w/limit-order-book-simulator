import collections

import pytest

from helpers import generate_events
from orderbook.events import New, Cancel


@pytest.mark.parametrize("seed_1, seed_2", [
    (101, 10),
    (25, 1000),
    (156984, 873)
])
def test_same_seed_generate_same_events(seed_1, seed_2):
    events_list_seed_1_first = generate_events(seed_1, 100)
    events_list_seed_1_second = generate_events(seed_1, 100)
    events_list_seed_2 = generate_events(seed_2, 100)

    assert events_list_seed_1_first == events_list_seed_1_second
    assert events_list_seed_1_first != events_list_seed_2


@pytest.mark.parametrize("n", [1, 5, 13, 89, 100, 9239])
def test_generated_events_length(n):
    event_list = generate_events(101, n)

    assert len(event_list) == n


def test_generated_first_event_is_new_event():
    for seed in range(1000):
        events_list = generate_events(seed, 1)
        first_event = events_list[0]

        assert isinstance(first_event, New), f"seed {seed}: first event is not New"


def test_fresh_ids_are_sequential():
    for seed in range(1000):
        events_list = generate_events(seed, 1000)

        seen_ids = set()
        id_counter = 1

        for idx, event in enumerate(events_list):
            if isinstance(event, New):
                if event.id not in seen_ids:
                    assert event.id == f"ORD_{id_counter:04d}", (
                        f"seed {seed}, event {idx}: fresh id {event.id}, expected ORD_"
                        f"{id_counter:04d}")

                    seen_ids.add(event.id)
                    id_counter += 1


def test_cancel_targets_were_issued_earlier():
    for seed in range(1000):
        events_list = generate_events(seed, 1000)

        seen_ids = set()
        all_new_order_ids = set([event.id for event in events_list if isinstance(event, New)])

        for idx, event in enumerate(events_list):
            if isinstance(event, New):
                seen_ids.add(event.id)

            elif isinstance(event, Cancel):
                if event.id.startswith("GHOST_"):
                    assert event.id not in all_new_order_ids, (
                        f"seed {seed}, event {idx}: ghost id {event.id} collides with new "
                        f"order id")

                else:
                    assert event.id in seen_ids, f"seed {seed}, event {idx}: cancel id {event.id} not in seen_ids"
