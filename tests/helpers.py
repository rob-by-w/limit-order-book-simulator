from orderbook.book import OrderBook


def assert_book_uncrossed(orderbook: OrderBook) -> None:
    best_bid = orderbook.best_bid()
    best_ask = orderbook.best_ask()

    if best_bid is not None and best_ask is not None:
        assert best_bid < best_ask, f"Crossed bid and ask. Best Bid: {best_bid} >= Best Ask: {best_ask}"
