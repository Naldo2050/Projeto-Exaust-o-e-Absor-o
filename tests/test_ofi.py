from __future__ import annotations

import math

import pytest

from metrics.ofi import BestBook, calculate_ofi, normalize_ofi


def _book(
    bid_price: float = 100_000.0,
    bid_qty: float = 1.0,
    ask_price: float = 100_100.0,
    ask_qty: float = 1.0,
) -> BestBook:
    return BestBook(
        bid_price=bid_price,
        bid_qty=bid_qty,
        ask_price=ask_price,
        ask_qty=ask_qty,
    )


class TestBestBook:
    def test_fields_are_accessible(self):
        book = _book(bid_price=99_900.0, bid_qty=0.5, ask_qty=0.3)
        assert book.bid_price == 99_900.0
        assert book.bid_qty == 0.5
        assert book.ask_price == 100_100.0
        assert book.ask_qty == 0.3

    def test_dataclass_is_immutable(self):
        book = _book()
        with pytest.raises(Exception):
            book.bid_qty = 2.0


class TestCalculateOFI:
    def test_bid_size_increase_is_positive(self):
        prev = _book(bid_qty=1.0, ask_qty=1.0)
        curr = _book(bid_qty=2.0, ask_qty=1.0)
        assert calculate_ofi(prev, curr) > 0

    def test_ask_size_increase_is_negative(self):
        prev = _book(bid_qty=1.0, ask_qty=1.0)
        curr = _book(bid_qty=1.0, ask_qty=2.0)
        assert calculate_ofi(prev, curr) < 0

    def test_no_change_is_zero(self):
        book = _book()
        assert calculate_ofi(book, book) == pytest.approx(0.0)

    def test_bid_price_improvement_is_buy_pressure(self):
        prev = _book(bid_price=99_900.0, bid_qty=1.0)
        curr = _book(bid_price=100_000.0, bid_qty=1.5)
        assert calculate_ofi(prev, curr) > 0

    def test_ask_price_improvement_is_sell_pressure(self):
        prev = _book(ask_price=100_200.0, ask_qty=1.0)
        curr = _book(ask_price=100_100.0, ask_qty=1.5)
        assert calculate_ofi(prev, curr) < 0

    def test_ofi_is_finite_with_tiny_quantities(self):
        prev = _book(bid_qty=0.001, ask_qty=0.001)
        curr = _book(bid_qty=2.0, ask_qty=0.001)
        assert math.isfinite(calculate_ofi(prev, curr))


class TestNormalizeOFI:
    def test_zero_ofi_normalizes_to_zero(self):
        book = _book()
        assert normalize_ofi(0.0, book, book) == pytest.approx(0.0)

    def test_positive_ofi_remains_positive(self):
        prev = _book(bid_qty=1.0, ask_qty=1.0)
        curr = _book(bid_qty=3.0, ask_qty=1.0)
        ofi = calculate_ofi(prev, curr)
        assert normalize_ofi(ofi, prev, curr) > 0

    def test_negative_ofi_remains_negative(self):
        prev = _book(bid_qty=1.0, ask_qty=1.0)
        curr = _book(bid_qty=1.0, ask_qty=3.0)
        ofi = calculate_ofi(prev, curr)
        assert normalize_ofi(ofi, prev, curr) < 0

    def test_zero_denominator_returns_zero(self):
        prev = _book(bid_qty=0.0, ask_qty=0.0)
        curr = _book(bid_qty=0.0, ask_qty=0.0)
        assert normalize_ofi(10.0, prev, curr) == pytest.approx(0.0)

    def test_normalized_value_is_finite_not_clamped(self):
        prev = _book(bid_qty=1.0, ask_qty=1.0)
        curr = _book(bid_qty=5.0, ask_qty=0.1)
        ofi = calculate_ofi(prev, curr)
        normalized = normalize_ofi(ofi, prev, curr)
        assert math.isfinite(normalized)
