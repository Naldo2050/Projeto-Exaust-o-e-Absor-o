from __future__ import annotations

import pytest

from analysis.liquidity_sweep import LiquiditySweepAnalyzer
from tests.conftest import _apply_processor, _make_candles


def _df_with_sweep(direction: str = "bearish", volume_ratio: float = 3.0, lookback: int = 20):
    n = 60
    df = _apply_processor(_make_candles(n=n))
    df["volume"] = 10.0
    df["volume_delta"] = 0.0

    target_pos = lookback + 5
    target_idx = df.index[target_pos]
    context_idx = df.index[target_pos - lookback:target_pos]

    df.loc[context_idx, "high"] = 101_000.0
    df.loc[context_idx, "low"] = 99_000.0
    df.loc[context_idx, "close"] = 100_000.0
    df.loc[context_idx, "volume"] = 10.0

    swing_idx = context_idx[-5]
    if direction == "bearish":
        df.loc[context_idx, "high"] = 100_800.0
        df.loc[swing_idx, "high"] = 101_000.0
    else:
        df.loc[context_idx, "low"] = 99_300.0
        df.loc[swing_idx, "low"] = 99_000.0

    target_volume = 10.0 * volume_ratio
    df.loc[target_idx, "volume"] = target_volume

    if direction == "bearish":
        df.loc[target_idx, "high"] = 101_300.0
        df.loc[target_idx, "low"] = 100_400.0
        df.loc[target_idx, "close"] = 100_900.0
        df.loc[target_idx, "volume_delta"] = -target_volume * 0.5
    else:
        df.loc[target_idx, "high"] = 99_600.0
        df.loc[target_idx, "low"] = 98_700.0
        df.loc[target_idx, "close"] = 99_100.0
        df.loc[target_idx, "volume_delta"] = target_volume * 0.5

    return df, target_idx


class TestLiquiditySweepValidation:
    def test_missing_required_column_raises_in_constructor(self):
        df = _apply_processor(_make_candles(n=40)).drop(columns=["volume_delta"])

        with pytest.raises(ValueError, match="volume_delta"):
            LiquiditySweepAnalyzer(df)

    def test_valid_dataframe_returns_list(self):
        df = _apply_processor(_make_candles(n=40))
        assert isinstance(LiquiditySweepAnalyzer(df).detect_sweeps(), list)


class TestBearishSweep:
    def test_bearish_sweep_detected(self):
        df, target_idx = _df_with_sweep("bearish")
        sweeps = LiquiditySweepAnalyzer(df).detect_sweeps()
        matching = [sweep for sweep in sweeps if sweep["datetime"] == target_idx]

        assert matching
        assert matching[0]["type"] == "BEARISH_LIQUIDITY_SWEEP"
        assert matching[0]["direction"] == "BEARISH"

    def test_swept_level_is_previous_high(self):
        lookback = 20
        df, target_idx = _df_with_sweep("bearish", lookback=lookback)
        analyzer = LiquiditySweepAnalyzer(df, lookback=lookback)
        sweep = [item for item in analyzer.detect_sweeps() if item["datetime"] == target_idx][0]

        context = df.iloc[df.index.get_loc(target_idx) - lookback:df.index.get_loc(target_idx)]
        assert sweep["swept_level"] == pytest.approx(context["high"].max(), abs=0.01)

    def test_failed_close_condition_filters_target(self):
        df, target_idx = _df_with_sweep("bearish")
        df.loc[target_idx, "close"] = 101_500.0

        sweeps = LiquiditySweepAnalyzer(df).detect_sweeps()
        assert not [sweep for sweep in sweeps if sweep["datetime"] == target_idx]

    def test_positive_delta_filters_bearish_sweep(self):
        df, target_idx = _df_with_sweep("bearish")
        df.loc[target_idx, "volume_delta"] = abs(df.loc[target_idx, "volume_delta"])

        sweeps = LiquiditySweepAnalyzer(df).detect_sweeps()
        assert not [sweep for sweep in sweeps if sweep["datetime"] == target_idx]

    def test_no_swing_high_filters_bearish_sweep(self):
        lookback = 20
        df, target_idx = _df_with_sweep("bearish", lookback=lookback)
        context_idx = df.index[df.index.get_loc(target_idx) - lookback:df.index.get_loc(target_idx)]
        df.loc[context_idx, "high"] = range(100_000, 100_000 + len(context_idx))

        sweeps = LiquiditySweepAnalyzer(df, lookback=lookback).detect_sweeps()
        assert not [sweep for sweep in sweeps if sweep["datetime"] == target_idx]


class TestBullishSweep:
    def test_bullish_sweep_detected(self):
        df, target_idx = _df_with_sweep("bullish")
        sweeps = LiquiditySweepAnalyzer(df).detect_sweeps()
        matching = [sweep for sweep in sweeps if sweep["datetime"] == target_idx]

        assert matching
        assert matching[0]["type"] == "BULLISH_LIQUIDITY_SWEEP"
        assert matching[0]["direction"] == "BULLISH"

    def test_swept_level_is_previous_low(self):
        lookback = 20
        df, target_idx = _df_with_sweep("bullish", lookback=lookback)
        analyzer = LiquiditySweepAnalyzer(df, lookback=lookback)
        sweep = [item for item in analyzer.detect_sweeps() if item["datetime"] == target_idx][0]

        context = df.iloc[df.index.get_loc(target_idx) - lookback:df.index.get_loc(target_idx)]
        assert sweep["swept_level"] == pytest.approx(context["low"].min(), abs=0.01)

    def test_sweep_distance_is_non_negative(self):
        df, _ = _df_with_sweep("bullish")
        sweeps = LiquiditySweepAnalyzer(df).detect_sweeps()

        assert all(sweep["sweep_distance_pct"] >= 0.0 for sweep in sweeps)

    def test_negative_delta_filters_bullish_sweep(self):
        df, target_idx = _df_with_sweep("bullish")
        df.loc[target_idx, "volume_delta"] = -abs(df.loc[target_idx, "volume_delta"])

        sweeps = LiquiditySweepAnalyzer(df).detect_sweeps()
        assert not [sweep for sweep in sweeps if sweep["datetime"] == target_idx]

    def test_no_swing_low_filters_bullish_sweep(self):
        lookback = 20
        df, target_idx = _df_with_sweep("bullish", lookback=lookback)
        context_idx = df.index[df.index.get_loc(target_idx) - lookback:df.index.get_loc(target_idx)]
        df.loc[context_idx, "low"] = range(99_000, 99_000 + len(context_idx))

        sweeps = LiquiditySweepAnalyzer(df, lookback=lookback).detect_sweeps()
        assert not [sweep for sweep in sweeps if sweep["datetime"] == target_idx]


class TestLiquiditySweepFilters:
    def test_low_volume_filters_target(self):
        df, target_idx = _df_with_sweep("bearish", volume_ratio=1.0)

        sweeps = LiquiditySweepAnalyzer(df).detect_sweeps()
        assert not [sweep for sweep in sweeps if sweep["datetime"] == target_idx]

    def test_max_distance_filters_target(self):
        df, target_idx = _df_with_sweep("bearish", volume_ratio=3.0)
        df.loc[target_idx, "high"] = 103_000.0

        sweeps = LiquiditySweepAnalyzer(df).detect_sweeps()
        assert not [sweep for sweep in sweeps if sweep["datetime"] == target_idx]


class TestLiquiditySweepSummary:
    def test_summary_structure(self):
        df, _ = _df_with_sweep("bearish")
        summary = LiquiditySweepAnalyzer(df).get_summary()

        required = {
            "total_sweeps",
            "total_bullish_sweeps",
            "total_bearish_sweeps",
            "bullish_sweeps",
            "bearish_sweeps",
            "recent_sweeps",
            "sweep_bias",
            "last_sweep",
        }
        assert required.issubset(summary)

    def test_totals_are_consistent(self):
        df, _ = _df_with_sweep("bullish")
        summary = LiquiditySweepAnalyzer(df).get_summary()

        assert summary["total_sweeps"] == (
            summary["total_bullish_sweeps"] + summary["total_bearish_sweeps"]
        )

    def test_recent_lists_are_capped(self):
        df, _ = _df_with_sweep("bearish")
        summary = LiquiditySweepAnalyzer(df).get_summary()

        assert len(summary["recent_sweeps"]) <= 5
        assert len(summary["bullish_sweeps"]) <= 5
        assert len(summary["bearish_sweeps"]) <= 5

    def test_empty_sweeps_are_neutral(self):
        df = _apply_processor(_make_candles(n=50))
        df["high"] = df["close"]
        df["low"] = df["close"]
        df["volume_delta"] = 0.0

        summary = LiquiditySweepAnalyzer(df, lookback=5).get_summary()

        assert summary["total_sweeps"] == 0
        assert summary["sweep_bias"] == "NEUTRAL"

    def test_print_side_effect_is_captured(self, capsys):
        df, _ = _df_with_sweep("bearish")
        LiquiditySweepAnalyzer(df).get_summary()

        captured = capsys.readouterr()
        assert isinstance(captured.out, str)
