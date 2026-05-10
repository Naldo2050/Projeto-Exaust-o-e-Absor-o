from __future__ import annotations

import numpy as np
import pytest

from analysis.exhaustion import ExhaustionAnalyzer
from tests.conftest import _apply_processor, _make_candles


def _df_for_trend_exhaustion(direction: str = "upside", n: int = 80):
    df = _apply_processor(_make_candles(n=n))
    target_positions = list(range(n - 6, n))
    idx = df.index[target_positions]

    df["upper_wick_ratio"] = 0.05
    df["lower_wick_ratio"] = 0.05
    df["volume_delta"] = 0.0

    if direction == "upside":
        closes = np.linspace(100_000.0, 101_000.0, 6)
        cvd = [100.0, 130.0, 160.0, 150.0, 120.0, 90.0]
        df.loc[idx, "upper_wick_ratio"] = [0.10, 0.20, 0.30, 0.55, 0.60, 0.65]
        df.loc[idx, "is_bullish"] = True
        df.loc[df.index[target_positions[-2:]], "volume_delta"] = -20.0
    else:
        closes = np.linspace(101_000.0, 100_000.0, 6)
        cvd = [160.0, 130.0, 100.0, 120.0, 150.0, 180.0]
        df.loc[idx, "lower_wick_ratio"] = [0.10, 0.20, 0.30, 0.55, 0.60, 0.65]
        df.loc[idx, "is_bullish"] = False
        df.loc[df.index[target_positions[-2:]], "volume_delta"] = 20.0

    df.loc[idx, "close"] = closes
    df.loc[idx, "volume"] = [100.0, 100.0, 100.0, 40.0, 40.0, 40.0]
    df.loc[idx, "range"] = [1000.0, 1000.0, 1000.0, 300.0, 300.0, 300.0]
    df.loc[idx, "cvd"] = cvd
    df.loc[idx, "cvd_divergence"] = df.loc[idx, "cvd"] - np.mean(cvd)
    return df


def _df_for_cvd_climax(n: int = 80):
    df = _apply_processor(_make_candles(n=n))
    pos = 50
    idx = df.index[pos]
    recent_idx = df.index[pos - 30:pos]

    df.loc[recent_idx, "close"] = np.linspace(99_000.0, 100_000.0, 30)
    df.loc[recent_idx, "cvd"] = np.linspace(0.0, 1000.0, 30)
    df.loc[idx, "close"] = 101_000.0
    df.loc[idx, "cvd"] = 500.0
    df.loc[idx, "cvd_divergence"] = -500.0
    df.loc[idx, "vol_zscore"] = 3.0
    df.loc[idx, "body_ratio"] = 0.10
    return df, idx


class TestUpsideExhaustion:
    def test_upside_signal_detected_on_engineered_window(self):
        df = _df_for_trend_exhaustion("upside")
        target_idx = df.index[-1]

        signals = ExhaustionAnalyzer(df).detect_upside_exhaustion()
        matching = [signal for signal in signals if signal["datetime"] == target_idx]

        assert matching
        assert matching[0]["type"] == "UPSIDE_EXHAUSTION"
        assert matching[0]["signals_confirmed"] >= 3

    def test_neutral_data_returns_list(self):
        df = _apply_processor(_make_candles(n=80))
        assert isinstance(ExhaustionAnalyzer(df).detect_upside_exhaustion(), list)


class TestDownsideExhaustion:
    def test_downside_signal_detected_on_engineered_window(self):
        df = _df_for_trend_exhaustion("downside")
        target_idx = df.index[-1]

        signals = ExhaustionAnalyzer(df).detect_downside_exhaustion()
        matching = [signal for signal in signals if signal["datetime"] == target_idx]

        assert matching
        assert matching[0]["type"] == "DOWNSIDE_EXHAUSTION"
        assert matching[0]["signals_confirmed"] >= 3

    def test_upside_setup_does_not_trigger_downside_on_target(self):
        df = _df_for_trend_exhaustion("upside")
        target_idx = df.index[-1]

        signals = ExhaustionAnalyzer(df).detect_downside_exhaustion()
        assert not [signal for signal in signals if signal["datetime"] == target_idx]


class TestVolumeClimax:
    def test_cvd_exhaustion_detected(self):
        df, target_idx = _df_for_cvd_climax()

        signals = ExhaustionAnalyzer(df).detect_volume_climax()
        matching = [signal for signal in signals if signal["datetime"] == target_idx]

        assert matching
        assert matching[0]["type"] == "CVD_EXHAUSTION"
        assert matching[0]["divergence"] == "BEARISH"

    def test_confidence_labels_are_known_values(self):
        df, _ = _df_for_cvd_climax()
        signals = ExhaustionAnalyzer(df).detect_volume_climax()

        assert {signal["confidence"] for signal in signals}.issubset(
            {"HIGH", "MODERATE", "LOW"}
        )


class TestExhaustionSummary:
    def test_summary_structure(self):
        df = _apply_processor(_make_candles(n=80))
        summary = ExhaustionAnalyzer(df).get_summary()

        required = {
            "upside_exhaustion",
            "downside_exhaustion",
            "volume_climax",
            "exhaustion_bias",
            "total_signals",
        }
        assert required.issubset(summary)

    def test_bias_is_valid_value(self):
        df = _df_for_trend_exhaustion("upside")
        summary = ExhaustionAnalyzer(df).get_summary()

        assert summary["exhaustion_bias"] in {
            "UPSIDE_EXHAUSTED",
            "DOWNSIDE_EXHAUSTED",
            "BALANCED",
        }

    def test_lists_are_capped(self):
        df = _df_for_cvd_climax()[0]
        summary = ExhaustionAnalyzer(df).get_summary()

        assert len(summary["upside_exhaustion"]) <= 5
        assert len(summary["downside_exhaustion"]) <= 5
        assert len(summary["volume_climax"]) <= 3

    def test_print_side_effect_is_captured(self, capsys):
        df = _apply_processor(_make_candles(n=80))
        ExhaustionAnalyzer(df).get_summary()

        captured = capsys.readouterr()
        assert isinstance(captured.out, str)
