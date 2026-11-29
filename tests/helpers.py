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
