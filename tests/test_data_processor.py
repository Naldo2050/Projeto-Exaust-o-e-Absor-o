from __future__ import annotations

import math

import numpy as np
import pandas as pd
import pytest

from data.data_processor import DataProcessor


class TestAddVolumeMetrics:
    def test_expected_columns_present(self, base_candles):
        result = DataProcessor.add_volume_metrics(base_candles.copy())
        expected = {
            "vol_ma",
            "vol_std",
            "vol_zscore",
            "vol_percentile",
            "cvd",
            "cvd_ma",
            "cvd_divergence",
            "vol_category",
        }
        assert expected.issubset(result.columns)

    def test_vol_zscore_no_inf(self, base_candles):
        result = DataProcessor.add_volume_metrics(base_candles.copy())
        assert not result["vol_zscore"].isin([np.inf, -np.inf]).any()

    def test_vol_zscore_warmup_rows_are_finite(self, base_candles):
        result = DataProcessor.add_volume_metrics(base_candles.copy())
        warmup = result["vol_zscore"].iloc[:4]
        assert all(math.isfinite(value) for value in warmup)

    def test_missing_volume_delta_raises_valueerror(self):
        df = pd.DataFrame({"volume": [1.0, 2.0, 3.0]})
        with pytest.raises(ValueError, match="volume_delta"):
            DataProcessor.add_volume_metrics(df)

    def test_cvd_equals_cumsum_of_delta(self, base_candles):
        result = DataProcessor.add_volume_metrics(base_candles.copy())
        expected = base_candles["volume_delta"].cumsum().reset_index(drop=True)
        actual = result["cvd"].reset_index(drop=True)
        pd.testing.assert_series_equal(actual, expected, check_names=False)

    def test_vol_percentile_in_0_to_100(self, base_candles):
        result = DataProcessor.add_volume_metrics(base_candles.copy())
        assert result["vol_percentile"].between(0, 100).all()

    def test_vol_category_labels_are_valid(self, base_candles):
        result = DataProcessor.add_volume_metrics(base_candles.copy())
        valid = {"normal", "elevated", "high", "institutional"}
        actual = set(result["vol_category"].dropna().astype(str))
        assert actual.issubset(valid)


class TestAddPriceMetrics:
    def test_expected_columns_present(self, base_candles):
        result = DataProcessor.add_price_metrics(base_candles.copy())
        expected = {
            "range",
            "body",
            "body_ratio",
            "upper_wick",
            "lower_wick",
            "close_position",
            "is_bullish",
            "atr",
            "ema_21",
            "ema_50",
            "ema_200",
        }
        assert expected.issubset(result.columns)

    def test_body_ratio_in_0_to_1(self, base_candles):
        result = DataProcessor.add_price_metrics(base_candles.copy())
        valid = result["body_ratio"].dropna()
        assert valid.between(0.0, 1.0).all()

    def test_close_position_in_0_to_1(self, base_candles):
        result = DataProcessor.add_price_metrics(base_candles.copy())
        valid = result["close_position"].dropna()
        assert valid.between(0.0, 1.0).all()

    def test_zero_range_candle_body_ratio_not_inf(self):
        df = pd.DataFrame(
            {
                "open": [100_000.0] * 30,
                "high": [100_000.0] * 30,
                "low": [100_000.0] * 30,
                "close": [100_000.0] * 30,
            },
            index=pd.date_range("2024-01-01", periods=30, freq="5min"),
        )
        result = DataProcessor.add_price_metrics(df)
        assert not result["body_ratio"].isin([np.inf, -np.inf]).any()

    def test_missing_close_column_raises_valueerror(self):
        df = pd.DataFrame({"open": [1.0], "high": [2.0], "low": [0.5]})
        with pytest.raises(ValueError, match="close"):
            DataProcessor.add_price_metrics(df)

    def test_atr_is_positive_after_warmup(self, base_candles):
        result = DataProcessor.add_price_metrics(base_candles.copy())
        atr_valid = result["atr"].dropna()
        assert (atr_valid > 0).all()

    def test_is_bullish_type_is_bool(self, base_candles):
        result = DataProcessor.add_price_metrics(base_candles.copy())
        assert result["is_bullish"].dtype == bool


class TestCalculatePriceLevels:
    def test_required_keys_present(self, base_candles):
        result = DataProcessor.calculate_price_levels(base_candles)
        required = {
            "poc",
            "value_area_high",
            "value_area_low",
            "session_high",
            "session_low",
            "current_price",
        }
        assert required.issubset(result.keys())

    def test_poc_within_session_range(self, base_candles):
        result = DataProcessor.calculate_price_levels(base_candles)
        assert result["session_low"] <= result["poc"] <= result["session_high"]

    def test_value_area_low_lte_high(self, base_candles):
        result = DataProcessor.calculate_price_levels(base_candles)
        assert result["value_area_low"] <= result["value_area_high"]

    def test_current_price_matches_last_close(self, base_candles):
        result = DataProcessor.calculate_price_levels(base_candles)
        assert result["current_price"] == pytest.approx(float(base_candles["close"].iloc[-1]))

    def test_empty_dataframe_does_not_raise_unhandled(self):
        df = pd.DataFrame(columns=["close", "volume", "high", "low"])
        try:
            result = DataProcessor.calculate_price_levels(df)
            assert isinstance(result, dict)
        except (ValueError, KeyError, IndexError) as exc:
            assert str(exc)
        except Exception as exc:
            pytest.fail(f"Unexpected exception type {type(exc).__name__}: {exc}")


class TestTemporalConsistency:
    def test_valid_regular_index_has_no_gaps(self, base_candles):
        result = DataProcessor.validate_temporal_consistency(base_candles, "5m")

        assert result["valid"] is True
        assert result["gap_count"] == 0

    def test_gap_is_reported(self, base_candles):
        df = base_candles.drop(base_candles.index[10:13])
        result = DataProcessor.validate_temporal_consistency(df, "5m")

        assert result["valid"] is False
        assert result["gap_count"] == 1
        assert result["max_gap_candles"] >= 3


class TestProcessOrderBookLevels:
    def test_available_true_on_valid_book(self, order_book):
        result = DataProcessor.process_order_book_levels(order_book)
        assert result["available"] is True

    def test_required_keys_present(self, order_book):
        result = DataProcessor.process_order_book_levels(order_book)
        required = {
            "best_bid",
            "best_ask",
            "mid_price",
            "spread",
            "spread_pct",
            "microprice",
            "book_pressure_10",
            "bid_walls",
            "ask_walls",
            "bid_clusters",
            "ask_clusters",
        }
        assert required.issubset(result.keys())

    def test_empty_order_book_returns_available_false(self, empty_order_book):
        result = DataProcessor.process_order_book_levels(empty_order_book)
        assert result["available"] is False

    def test_spread_positive(self, order_book):
        result = DataProcessor.process_order_book_levels(order_book)
        assert result["spread"] > 0

    def test_microprice_between_bid_and_ask(self, order_book):
        result = DataProcessor.process_order_book_levels(order_book)
        assert result["best_bid"] <= result["microprice"] <= result["best_ask"]

    def test_book_pressure_10_in_minus1_to_1(self, order_book):
        result = DataProcessor.process_order_book_levels(order_book)
        assert -1.0 < result["book_pressure_10"] < 1.0

    def test_default_bid_ask_imbalance_uses_top_10(self, order_book):
        result = DataProcessor.process_order_book_levels(order_book)
        assert result["bid_ask_imbalance"] == pytest.approx(
            result["bid_ask_imbalance_10"], rel=1e-6
        )

    def test_bid_walls_is_list_of_dicts_with_required_fields(self, order_book):
        result = DataProcessor.process_order_book_levels(order_book)
        assert isinstance(result["bid_walls"], list)
        for wall in result["bid_walls"]:
            assert "price" in wall
            assert "usd_value" in wall

    def test_missing_usd_value_column_raises(self, order_book):
        bad_book = {
            **order_book,
            "bids": order_book["bids"].drop(columns=["usd_value"]),
        }
        with pytest.raises(ValueError, match="usd_value"):
            DataProcessor.process_order_book_levels(bad_book)

    def test_spread_pct_formula(self, order_book):
        result = DataProcessor.process_order_book_levels(order_book)
        expected = result["spread"] / result["mid_price"] * 100
        assert result["spread_pct"] == pytest.approx(expected, rel=1e-6)
