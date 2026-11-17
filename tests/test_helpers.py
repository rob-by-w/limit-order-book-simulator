import re
import pytest

from orderbook.book import OrderBook
from orderbook.order import Side, Order
from helpers import assert_book_uncrossed


@pytest.fixture
def orderbook():
    return OrderBook()


@pytest.mark.parametrize("order_list, best_bid, best_ask", [
    ([
         Order(id="ORD_0001", side=Side.BID, price=100, order_quantity=1, timestamp=1, seq_number=1),
         Order(id="ORD_0002", side=Side.ASK, price=99, order_quantity=1, timestamp=2, seq_number=2)
     ], 100, 99),
    ([
         Order(id="ORD_0001", side=Side.BID, price=100, order_quantity=1, timestamp=1, seq_number=1),
         Order(id="ORD_0002", side=Side.ASK, price=105, order_quantity=1, timestamp=2, seq_number=2),
         Order(id="ORD_0003", side=Side.ASK, price=102, order_quantity=1, timestamp=3, seq_number=3),
         Order(id="ORD_0004", side=Side.BID, price=103, order_quantity=1, timestamp=4, seq_number=4)
     ], 103, 102)
])
def test_crossed_book(orderbook, order_list, best_bid, best_ask):
    for order in order_list:
        orderbook.add_order(order)

    with pytest.raises(AssertionError,
                       match=re.escape(f"Crossed bid and ask. Best Bid: {best_bid} >= Best Ask: {best_ask}")):
        assert_book_uncrossed(orderbook)


def test_locked_book_is_flagged(orderbook):
    order_list = [
        Order(id="ORD_0001", side=Side.BID, price=100, order_quantity=1, timestamp=1, seq_number=1),
        Order(id="ORD_0002", side=Side.ASK, price=100, order_quantity=1, timestamp=2, seq_number=2)
    ]

    for order in order_list:
        orderbook.add_order(order)

    with pytest.raises(AssertionError):
        assert_book_uncrossed(orderbook)


@pytest.mark.parametrize("order_list", [
    [
        Order(id="ORD_0001", side=Side.BID, price=100, order_quantity=1, timestamp=1, seq_number=1),
    ],
    [
        Order(id="ORD_0002", side=Side.ASK, price=99, order_quantity=1, timestamp=2, seq_number=2)
    ]
])
def test_book_with_one_side_empty(orderbook, order_list):
    for order in order_list:
        orderbook.add_order(order)

    assert_book_uncrossed(orderbook)


def test_book_with_empty_sides(orderbook):
    assert_book_uncrossed(orderbook)


def test_uncrossed_book(orderbook):
    order_list = [
        Order(id="ORD_0001", side=Side.BID, price=95, order_quantity=1, timestamp=1, seq_number=1),
        Order(id="ORD_0002", side=Side.ASK, price=100, order_quantity=1, timestamp=2, seq_number=2)
    ]

    for order in order_list:
        orderbook.add_order(order)

    assert_book_uncrossed(orderbook)
