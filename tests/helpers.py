from orderbook.book import OrderBook
from orderbook.events import Rejection, Cancel, New
from orderbook.order import Trade
from orderbook.simulator import Simulator


def assert_book_uncrossed(orderbook: OrderBook) -> None:
    best_bid = orderbook.best_bid()
    best_ask = orderbook.best_ask()

    if best_bid is not None and best_ask is not None:
        assert best_bid < best_ask, f"Crossed bid and ask. Best Bid: {best_bid} >= Best Ask: {best_ask}"


def replay_and_check_invariant(simulator: Simulator, events: list[tuple[int, New | Cancel | Rejection]]) -> list[Trade]:
    trade_list = []

    for position, event in events:
        match event:
            case New() | Cancel():
                result = simulator.process_event(event)
                trade_list.extend(result.trades)

            case Rejection():
                pass

            case _:
                raise TypeError(f"Unexpected event type: {event}")

        try:
            assert_book_uncrossed(simulator.order_book)
        except AssertionError as e:
            raise AssertionError(f"Book crossed after position/line {position}: {repr(event)}") from e

    return trade_list