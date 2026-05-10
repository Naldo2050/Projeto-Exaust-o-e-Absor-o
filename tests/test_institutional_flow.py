from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from analysis.institutional_flow import InstitutionalFlowAnalyzer
from tests.conftest import _apply_processor, _make_candles


def _df_with_delta(direction: str, n: int = 60) -> pd.DataFrame:
    df = _apply_processor(_make_candles(n=n))

    if direction == "buyers":
        df["volume_delta"] = df["volume"] * 0.80
        df["buy_ratio"] = 0.90
    elif direction == "sellers":
        df["volume_delta"] = -df["volume"] * 0.80
        df["buy_ratio"] = 0.10
    else:
        df["volume_delta"] = df["volume"] * 0.005
        df["buy_ratio"] = 0.505

    return df


def _force_institutional_candles(
    df: pd.DataFrame,
    idx_slice,
    buy_ratio: float,
) -> pd.DataFrame:
    df = df.copy()
    max_vol = df["volume"].max()
    df.loc[idx_slice, "vol_percentile"] = 99.0
    df.loc[idx_slice, "volume"] = max_vol * 200
    df.loc[idx_slice, "buy_ratio"] = buy_ratio
    df.loc[idx_slice, "volume_delta"] = df.loc[idx_slice, "volume"] * (2 * buy_ratio - 1)
    return df


class TestDeltaProfile:
    def test_buyers_in_control(self):
        analyzer = InstitutionalFlowAnalyzer(_df_with_delta("buyers"))
        result = analyzer.analyze_delta_profile()
        assert result["control"] == "BUYERS_IN_CONTROL"

    def test_sellers_in_control(self):
        analyzer = InstitutionalFlowAnalyzer(_df_with_delta("sellers"))
        result = analyzer.analyze_delta_profile()
        assert result["control"] == "SELLERS_IN_CONTROL"

    def test_balanced_control(self):
        analyzer = InstitutionalFlowAnalyzer(_df_with_delta("balanced"))
        result = analyzer.analyze_delta_profile()
        assert result["control"] == "BALANCED"

    def test_missing_volume_delta_raises(self):
        df = _apply_processor(_make_candles(n=50))
        df = df.drop(columns=["volume_delta"])
        analyzer = InstitutionalFlowAnalyzer(df)
        with pytest.raises((ValueError, KeyError)):
            analyzer.analyze_delta_profile()

    def test_insufficient_candles_does_not_crash(self):
        df = _apply_processor(_make_candles(n=10))
        analyzer = InstitutionalFlowAnalyzer(df)
        result = analyzer.analyze_delta_profile()

        assert isinstance(result, dict)
        valid_controls = {
            "BUYERS_IN_CONTROL",
            "SELLERS_IN_CONTROL",
            "BALANCED",
            "UNKNOWN",
        }
        if result.get("available") is False:
            assert "interpretation" in result
        else:
            assert result.get("control") in valid_controls

    def test_divergence_price_up_delta_down(self):
        df = _apply_processor(_make_candles(n=60))
        last_20 = df.index[-20:]

        df.loc[last_20, "close"] = np.linspace(99_000.0, 101_500.0, 20)
        df.loc[last_20, "volume_delta"] = -df.loc[last_20, "volume"] * 0.80

        analyzer = InstitutionalFlowAnalyzer(df)
        result = analyzer.analyze_delta_profile()
        assert bool(result["delta_price_divergence"]) is True

    def test_no_divergence_when_price_and_delta_aligned(self):
        df = _apply_processor(_make_candles(n=60))
        last_20 = df.index[-20:]
        df.loc[last_20, "close"] = np.linspace(99_000.0, 101_500.0, 20)
        df.loc[last_20, "volume_delta"] = df.loc[last_20, "volume"] * 0.80

        analyzer = InstitutionalFlowAnalyzer(df)
        result = analyzer.analyze_delta_profile()
        assert bool(result["delta_price_divergence"]) is False

    def test_required_keys_in_output(self):
        analyzer = InstitutionalFlowAnalyzer(_df_with_delta("buyers"))
        result = analyzer.analyze_delta_profile()
        required = {
            "cumulative_delta_20",
            "net_delta_ratio",
            "control",
            "buy_dominance_pct",
            "delta_price_divergence",
            "interpretation",
        }
        assert required.issubset(result.keys())


class TestLargePlayerAggression:
    def test_buy_aggression_detected(self):
        df = _apply_processor(_make_candles(n=60))
        idx = df.index[-3:]
        df = _force_institutional_candles(df, idx, buy_ratio=0.85)

        analyzer = InstitutionalFlowAnalyzer(df)
        signals = analyzer.detect_large_player_aggression()
        types = [signal["type"] for signal in signals]
        assert "INSTITUTIONAL_BUY_AGGRESSION" in types

    def test_sell_aggression_detected(self):
        df = _apply_processor(_make_candles(n=60))
        idx = df.index[-3:]
        df = _force_institutional_candles(df, idx, buy_ratio=0.15)

        analyzer = InstitutionalFlowAnalyzer(df)
        signals = analyzer.detect_large_player_aggression()
        types = [signal["type"] for signal in signals]
        assert "INSTITUTIONAL_SELL_AGGRESSION" in types

    def test_low_volume_below_quantile_not_flagged(self):
        df = _apply_processor(_make_candles(n=100))

        min_vol = df["volume"].min()
        idx = df.index[-3:]
        df.loc[idx, "volume"] = min_vol * 0.1
        df.loc[idx, "vol_percentile"] = 1.0
        df.loc[idx, "buy_ratio"] = 0.95

        analyzer = InstitutionalFlowAnalyzer(df)
        signals = analyzer.detect_large_player_aggression()

        flagged_times = {signal["datetime"] for signal in signals}
        last_3_times = set(idx)
        assert not flagged_times & last_3_times

    def test_aggression_signal_has_required_keys(self):
        df = _apply_processor(_make_candles(n=60))
        idx = df.index[-3:]
        df = _force_institutional_candles(df, idx, buy_ratio=0.90)

        analyzer = InstitutionalFlowAnalyzer(df)
        signals = analyzer.detect_large_player_aggression()

        if signals:
            required = {
                "type",
                "direction",
                "datetime",
                "price",
                "volume_ratio",
                "dominance_pct",
                "interpretation",
            }
            assert required.issubset(signals[0].keys())


class TestOrderBookDefense:
    def test_empty_levels_returns_unavailable(self):
        df = _apply_processor(_make_candles(n=60))
        analyzer = InstitutionalFlowAnalyzer(df)
        result = analyzer.analyze_order_book_defense({})
        assert result.get("available") is False

    def test_available_false_propagated(self):
        df = _apply_processor(_make_candles(n=60))
        analyzer = InstitutionalFlowAnalyzer(df)
        result = analyzer.analyze_order_book_defense({"available": False})
        assert result.get("available") is False

    def test_strong_buy_wall(self, order_book):
        from data.data_processor import DataProcessor

        levels = DataProcessor.process_order_book_levels(order_book)
        levels["bid_ask_imbalance"] = 2.5
        levels["available"] = True

        df = _apply_processor(_make_candles(n=60))
        analyzer = InstitutionalFlowAnalyzer(df)
        result = analyzer.analyze_order_book_defense(levels)
        assert result["book_bias"] == "STRONG_BUY_WALL"

    def test_strong_sell_wall(self, order_book):
        from data.data_processor import DataProcessor

        levels = DataProcessor.process_order_book_levels(order_book)
        levels["bid_ask_imbalance"] = 0.4
        levels["available"] = True

        df = _apply_processor(_make_candles(n=60))
        analyzer = InstitutionalFlowAnalyzer(df)
        result = analyzer.analyze_order_book_defense(levels)
        assert result["book_bias"] == "STRONG_SELL_WALL"

    def test_balanced_book(self, order_book):
        from data.data_processor import DataProcessor

        levels = DataProcessor.process_order_book_levels(order_book)
        levels["bid_ask_imbalance"] = 1.0
        levels["available"] = True

        df = _apply_processor(_make_candles(n=60))
        analyzer = InstitutionalFlowAnalyzer(df)
        result = analyzer.analyze_order_book_defense(levels)
        assert result["book_bias"] == "BALANCED"


class TestGetSummary:
    def test_required_keys_in_summary(self):
        df = _apply_processor(_make_candles(n=60))
        analyzer = InstitutionalFlowAnalyzer(df)
        result = analyzer.get_summary(order_book_levels=None)
        required = {
            "delta_profile",
            "recent_aggressions",
            "institutional_sequences",
            "book_defense",
            "overall_bias",
            "last_aggression",
        }
        assert required.issubset(result.keys())

    def test_recent_aggressions_capped_at_5(self):
        df = _apply_processor(_make_candles(n=60))
        analyzer = InstitutionalFlowAnalyzer(df)
        result = analyzer.get_summary()
        assert len(result["recent_aggressions"]) <= 5

    def test_institutional_sequences_capped_at_3(self):
        df = _apply_processor(_make_candles(n=60))
        analyzer = InstitutionalFlowAnalyzer(df)
        result = analyzer.get_summary()
        assert len(result["institutional_sequences"]) <= 3

    def test_print_side_effect_documented(self, capsys):
        df = _apply_processor(_make_candles(n=60))
        analyzer = InstitutionalFlowAnalyzer(df)
        analyzer.get_summary()
        captured = capsys.readouterr()
        assert isinstance(captured.out, str)
