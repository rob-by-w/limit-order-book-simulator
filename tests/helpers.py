import random
from dataclasses import dataclass

from orderbook.book import OrderBook
from orderbook.events import Rejection, Cancel, New
from orderbook.order import Trade, Side
from orderbook.simulator import Simulator, BusinessRejectionCode


@dataclass(frozen=True)
class ReplayStats:
    # Number of generated orders
    new_orders: int
    # Number of generated orders that is rejected due to duplicate ID
    duplicate_id_rejections: int
    # Number of cancels that are successfully processed, EventResult returns empty trades and rejection
    cancels_succeeded: int
    # Number of cancels that are rejected, EventResult returns a rejection message
    cancels_rejected: int
    # Number of rejection events generated
    parser_rejections: int
    # Number of trades executed
    trades: int
    # Number of event that produced 2 or more trades
    sweeps: int
    # Most price levels seen on bid side after any event
    max_bid_levels: int
    # Most price levels seen on ask side after any event
    max_ask_levels: int


def assert_book_uncrossed(orderbook: OrderBook) -> None:
    best_bid = orderbook.best_bid()
    best_ask = orderbook.best_ask()

    if best_bid is not None and best_ask is not None:
        assert best_bid < best_ask, f"Crossed bid and ask. Best Bid: {best_bid} >= Best Ask: {best_ask}"


def replay_and_check_invariant(simulator: Simulator, events: list[tuple[int, New | Cancel | Rejection]]) -> ReplayStats:
    new_orders_count = 0
    trade_count = 0
    sweep_count = 0
    duplicate_id_count = 0
    cancels_succeeded_count = 0
    cancels_rejected_count = 0
    rejection_count = 0
    max_bid_levels = 0
    max_ask_levels = 0

    for position, event in events:
        match event:
            case New():
                new_orders_count += 1

                result = simulator.process_event(event)

                if result.rejection is not None:
                    assert len(result.trades) == 0
                    assert result.rejection is BusinessRejectionCode.DUPLICATE_ORDER_ID

                    duplicate_id_count += 1

                elif result.trades:
                    trade_count += len(result.trades)
                    if len(result.trades) > 1:
                        sweep_count += 1

            case Cancel():
                result = simulator.process_event(event)

                assert result.trades == ()

                if result.rejection is None:
                    cancels_succeeded_count += 1
                else:
                    cancels_rejected_count += 1

            case Rejection():
                rejection_count += 1

            case _:
                raise TypeError(f"Unexpected event type: {event}")

        try:
            assert_book_uncrossed(simulator.order_book)
        except AssertionError as e:
            raise AssertionError(f"Book crossed after event at position {position}: {event!r}. {e}") from e

        max_bid_levels = max(max_bid_levels, len(simulator.order_book.depth(Side.BID)))
        max_ask_levels = max(max_ask_levels, len(simulator.order_book.depth(Side.ASK)))

    total_events = new_orders_count + cancels_succeeded_count + cancels_rejected_count + rejection_count
    assert total_events == len(events), f"Counted {total_events} events, stream has {len(events)}"

    return ReplayStats(
        new_orders=new_orders_count,
        duplicate_id_rejections=duplicate_id_count,
        cancels_succeeded=cancels_succeeded_count,
        cancels_rejected=cancels_rejected_count,
        parser_rejections=rejection_count,
        trades=trade_count,
        sweeps=sweep_count,
        max_bid_levels=max_bid_levels,
        max_ask_levels=max_ask_levels
    )


def generate_events(seed, n):
    rng = random.Random(seed)
    id_counter = 1
    used_ids_list = []
    events_list = []

    for idx in range(1, n + 1):
        if rng.random() < 0.8 or used_ids_list == []:
            if used_ids_list and rng.random() < 0.05:
                # Generate New event with used ID
                new_order_id = rng.choice(used_ids_list)

            else:
                # Generate New event with new ID
                new_order_id = f"ORD_{id_counter:04d}"
                used_ids_list.append(new_order_id)
                id_counter += 1

            events_list.append(New(id=new_order_id,
                                   side=Side.BID if rng.random() < 0.5 else Side.ASK,
                                   price=rng.randint(90, 110),
                                   order_quantity=rng.randint(1, 20),
                                   timestamp=idx))

        else:
            random_roll = rng.random()

            if random_roll < 0.7:
                # Generate cancel of a recently issued ID
                cancel_order_id = rng.choice(used_ids_list[-5:])

            elif random_roll < 0.95:
                # Generate cancel of an issued ID
                cancel_order_id = rng.choice(used_ids_list)

            else:
                # Generate cancel of a never-issued ID
                cancel_order_id = f"GHOST_{rng.randint(1, 1000)}"

            events_list.append(Cancel(id=cancel_order_id, timestamp=idx))

    return events_list
