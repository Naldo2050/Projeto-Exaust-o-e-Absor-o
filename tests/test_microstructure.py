from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from analysis.microstructure import MicrostructureAnalyzer
from data.data_processor import DataProcessor


def _levels(order_book: dict) -> dict:
    return DataProcessor.process_order_book_levels(order_book)


def _previous_snapshot(order_book: dict, levels: dict) -> dict:
    bids = order_book["bids"].sort_values("price", ascending=False)
    asks = order_book["asks"].sort_values("price", ascending=True)
    return {
        "available": True,
        "timestamp": "2024-01-01T00:00:00",
        "best_bid": float(bids["price"].iloc[0]) - 10.0,
        "best_bid_qty": float(bids["quantity"].iloc[0]),
        "best_ask": float(asks["price"].iloc[0]) + 10.0,
        "best_ask_qty": float(asks["quantity"].iloc[0]),
        "mid_price": levels["mid_price"],
        "microprice": levels["microprice"] - 5.0,
        "spread": levels["spread"] + 1.0,
        "spread_pct": levels["spread_pct"],
        "book_pressure_10": levels["book_pressure_10"],
        "bid_ask_imbalance": levels["bid_ask_imbalance"],
        "bid_ask_imbalance_10": levels["bid_ask_imbalance_10"],
        "bid_ask_imbalance_total": levels["bid_ask_imbalance_total"],
    }


class TestMicrostructureFirstCycle:
    def test_empty_order_book_returns_unavailable(self, empty_order_book):
        stub_memory = MagicMock()
        with patch("analysis.microstructure.BookSnapshotMemory", return_value=stub_memory):
            analyzer = MicrostructureAnalyzer(empty_order_book, {"available": False})

        result = analyzer.get_summary()
        assert result == {"available": False, "reason": "empty_order_book"}
        stub_memory.load.assert_not_called()
        stub_memory.save.assert_not_called()

    def test_no_previous_snapshot_returns_safe_summary(self, order_book):
        levels = _levels(order_book)
        stub_memory = MagicMock()
        stub_memory.load.return_value = None

        with patch("analysis.microstructure.BookSnapshotMemory", return_value=stub_memory):
            analyzer = MicrostructureAnalyzer(order_book, levels)
            result = analyzer.get_summary()

        assert result["available"] is False
        assert result["reason"] == "no_previous_snapshot"
        assert result["current_snapshot"]["available"] is True
        assert result["current_snapshot"]["symbol"] == "BTCUSDT"
        assert result["current_snapshot"]["schema_version"] == "1.0"
        stub_memory.save.assert_called_once()

    def test_no_previous_snapshot_has_interpretation(self, order_book):
        levels = _levels(order_book)
        stub_memory = MagicMock()
        stub_memory.load.return_value = None

        with patch("analysis.microstructure.BookSnapshotMemory", return_value=stub_memory):
            result = MicrostructureAnalyzer(order_book, levels).get_summary()

        assert result["interpretation"]


class TestMicrostructureSecondCycle:
    def test_previous_snapshot_enables_ofi(self, order_book):
        levels = _levels(order_book)
        previous = _previous_snapshot(order_book, levels)
        stub_memory = MagicMock()
        stub_memory.load.return_value = previous

        with patch("analysis.microstructure.BookSnapshotMemory", return_value=stub_memory):
            result = MicrostructureAnalyzer(order_book, levels).get_summary()

        assert result["available"] is True
        assert isinstance(result["ofi"], float)
        assert isinstance(result["ofi_normalized"], float)
        assert result["bias"] in {
            "BUY_PRESSURE",
            "SELL_PRESSURE",
            "MILD_BUY_PRESSURE",
            "MILD_SELL_PRESSURE",
            "NEUTRAL",
        }
        stub_memory.save.assert_called_once()

    def test_second_cycle_required_keys(self, order_book):
        levels = _levels(order_book)
        stub_memory = MagicMock()
        stub_memory.load.return_value = _previous_snapshot(order_book, levels)

        with patch("analysis.microstructure.BookSnapshotMemory", return_value=stub_memory):
            result = MicrostructureAnalyzer(order_book, levels).get_summary()

        required = {
            "ofi",
            "ofi_normalized",
            "bias",
            "previous_snapshot_time",
            "current_snapshot_time",
            "interpretation",
        }
        assert required.issubset(result)

    def test_incompatible_previous_snapshot_returns_unavailable(self, order_book):
        levels = _levels(order_book)
        stub_memory = MagicMock()
        stub_memory.load.return_value = {
            "available": True,
            "best_bid": 99_900.0,
            "best_ask": 100_100.0,
            "best_ask_qty": 1.0,
        }

        with patch("analysis.microstructure.BookSnapshotMemory", return_value=stub_memory):
            result = MicrostructureAnalyzer(order_book, levels).get_summary()

        assert result["available"] is False
        assert result["reason"] == "previous_snapshot_incompatible"


class TestMicrostructureHelpers:
    @pytest.mark.parametrize(
        ("ofi_normalized", "microprice_change", "expected"),
        [
            (0.50, None, "BUY_PRESSURE"),
            (-0.50, None, "SELL_PRESSURE"),
            (0.05, 0.1, "MILD_BUY_PRESSURE"),
            (0.05, -0.1, "MILD_SELL_PRESSURE"),
            (0.0, None, "NEUTRAL"),
            (0.0, 0.0, "NEUTRAL"),
        ],
    )
    def test_classify_cases(self, monkeypatch, ofi_normalized, microprice_change, expected):
        import analysis.microstructure as module

        monkeypatch.setattr(
            module,
            "settings",
            type("SettingsStub", (), {"OFI_BIAS_THRESHOLD": 0.20, "SYMBOL": "BTCUSDT"})(),
        )
        assert MicrostructureAnalyzer._classify(ofi_normalized, microprice_change) == expected

    def test_delta_computes_difference(self):
        curr = {"microprice": 100_005.0}
        prev = {"microprice": 100_000.0}
        assert MicrostructureAnalyzer._delta(curr, prev, "microprice") == pytest.approx(5.0)

    def test_delta_returns_none_when_key_missing(self):
        assert MicrostructureAnalyzer._delta({}, {"microprice": 100.0}, "microprice") is None
        assert MicrostructureAnalyzer._delta({"microprice": 100.0}, {}, "microprice") is None
