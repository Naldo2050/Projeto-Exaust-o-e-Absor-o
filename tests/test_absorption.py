from __future__ import annotations

import pytest

from analysis.absorption import AbsorptionAnalyzer
from tests.conftest import _apply_processor, _make_candles


def _df_for_absorption(direction: str = "buy", n: int = 100, positions=None):
    df = _apply_processor(_make_candles(n=n))

    df["volume"] = 10.0
    df["volume_delta"] = 0.0
    df["vol_zscore"] = 0.0
    df["body_ratio"] = 0.80

    target_positions = positions or [n - 1]
    for pos in target_positions:
        idx = df.index[pos]
        low = 99_900.0
        high = 100_100.0
        candle_range = high - low
        close = low + candle_range * (0.70 if direction == "buy" else 0.30)

        df.loc[idx, "low"] = low
        df.loc[idx, "high"] = high
        df.loc[idx, "range"] = candle_range
        df.loc[idx, "close"] = close
        df.loc[idx, "volume"] = 40.0
        df.loc[idx, "vol_zscore"] = 3.0
        df.loc[idx, "body_ratio"] = 0.10
        df.loc[idx, "volume_delta"] = -20.0 if direction == "buy" else 20.0

    return df


class TestBuyAbsorption:
    def test_detected_when_conditions_match(self):
        df = _df_for_absorption("buy")
        signals = AbsorptionAnalyzer(df).detect_buy_absorption()

        assert signals
        assert signals[-1]["datetime"] == df.index[-1]
        assert signals[-1]["type"] == "BUY_ABSORPTION"

    def test_signal_has_required_fields(self):
        df = _df_for_absorption("buy")
        signal = AbsorptionAnalyzer(df).detect_buy_absorption()[-1]

        required = {
            "type",
            "datetime",
            "price",
            "price_low",
            "price_high",
            "volume",
            "volume_ratio",
            "volume_delta",
            "body_ratio",
            "interpretation",
            "strength",
        }
        assert required.issubset(signal)

    def test_low_volume_is_filtered(self):
        df = _df_for_absorption("buy")
        idx = df.index[-1]
        df.loc[idx, "volume"] = 10.0
        df.loc[idx, "vol_zscore"] = 0.5

        signals = AbsorptionAnalyzer(df).detect_buy_absorption()
        assert not [signal for signal in signals if signal["datetime"] == idx]

    def test_volume_ratio_drives_detection_even_with_low_zscore(self):
        df = _df_for_absorption("buy")
        idx = df.index[-1]
        df.loc[idx, "vol_zscore"] = 0.0

        signals = AbsorptionAnalyzer(df).detect_buy_absorption()
        assert [signal for signal in signals if signal["datetime"] == idx]

    def test_large_body_is_filtered(self):
        df = _df_for_absorption("buy")
        idx = df.index[-1]
        df.loc[idx, "body_ratio"] = 0.80

        signals = AbsorptionAnalyzer(df).detect_buy_absorption()
        assert not [signal for signal in signals if signal["datetime"] == idx]

    def test_close_below_mid_is_filtered_for_buy_absorption(self):
        df = _df_for_absorption("buy")
        idx = df.index[-1]
        df.loc[idx, "close"] = df.loc[idx, "low"] + df.loc[idx, "range"] * 0.30

        signals = AbsorptionAnalyzer(df).detect_buy_absorption()
        assert not [signal for signal in signals if signal["datetime"] == idx]

    def test_zero_context_volume_does_not_raise(self):
        df = _df_for_absorption("buy")
        df.loc[df.index[-21:-1], "volume"] = 0.0

        signals = AbsorptionAnalyzer(df).detect_buy_absorption()
        assert isinstance(signals, list)


class TestSellAbsorption:
    def test_detected_when_conditions_match(self):
        df = _df_for_absorption("sell")
        signals = AbsorptionAnalyzer(df).detect_sell_absorption()

        assert signals
        assert signals[-1]["datetime"] == df.index[-1]
        assert signals[-1]["type"] == "SELL_ABSORPTION"

    def test_close_above_mid_is_filtered_for_sell_absorption(self):
        df = _df_for_absorption("sell")
        idx = df.index[-1]
        df.loc[idx, "close"] = df.loc[idx, "low"] + df.loc[idx, "range"] * 0.70

        signals = AbsorptionAnalyzer(df).detect_sell_absorption()
        assert not [signal for signal in signals if signal["datetime"] == idx]

    def test_buy_setup_does_not_trigger_sell_on_same_candle(self):
        df = _df_for_absorption("buy")
        idx = df.index[-1]

        signals = AbsorptionAnalyzer(df).detect_sell_absorption()
        assert not [signal for signal in signals if signal["datetime"] == idx]


class TestAbsorptionStrength:
    def test_strength_values_are_known_labels(self):
        df = _df_for_absorption("buy")
        signals = AbsorptionAnalyzer(df).detect_buy_absorption()
        valid = {"VERY_STRONG", "STRONG", "MODERATE", "WEAK"}

        assert {signal["strength"] for signal in signals}.issubset(valid)

    def test_very_strong_score(self):
        df = _df_for_absorption("buy")
        candle = df.iloc[-1].copy()
        candle["body_ratio"] = 0.05

        strength = AbsorptionAnalyzer(df)._calculate_absorption_strength(candle, 8.0)
        assert strength == "VERY_STRONG"

    def test_minimum_detectable_signal_is_not_weak(self):
        df = _df_for_absorption("buy")
        candle = df.iloc[-1].copy()
        candle["body_ratio"] = 0.25

        strength = AbsorptionAnalyzer(df)._calculate_absorption_strength(candle, 2.0)
        assert strength != "WEAK"


class TestAbsorptionZones:
    def test_single_absorption_does_not_create_zone(self):
        df = _df_for_absorption("buy", positions=[70])
        zones = AbsorptionAnalyzer(df).detect_price_absorption_zones()

        assert zones == []

    def test_clustered_absorptions_create_zone(self):
        df = _df_for_absorption("buy", positions=[70, 72, 74])
        zones = AbsorptionAnalyzer(df).detect_price_absorption_zones()

        assert zones
        assert zones[0]["count"] >= 2
        assert zones[0]["zone_low"] <= zones[0]["zone_high"]

    def test_zones_are_sorted_by_volume_ratio_desc(self):
        df = _df_for_absorption("buy", positions=[70, 72, 74, 82, 84])
        df.loc[df.index[[82, 84]], "volume"] = 80.0
        zones = AbsorptionAnalyzer(df).detect_price_absorption_zones()

        ratios = [zone["avg_volume_ratio"] for zone in zones]
        assert ratios == sorted(ratios, reverse=True)


class TestAbsorptionSummary:
    def test_summary_structure(self):
        df = _df_for_absorption("buy")
        summary = AbsorptionAnalyzer(df).get_summary()

        required = {
            "total_buy_absorptions",
            "total_sell_absorptions",
            "recent_buy_absorptions",
            "recent_sell_absorptions",
            "absorption_zones",
            "dominant_side",
            "last_absorption",
        }
        assert required.issubset(summary)

    def test_summary_with_no_signals_is_neutral(self):
        df = _apply_processor(_make_candles(n=80))
        df["vol_zscore"] = 0.0
        df["body_ratio"] = 0.90
        df["volume_delta"] = 0.0

        summary = AbsorptionAnalyzer(df).get_summary()

        assert summary["total_buy_absorptions"] == 0
        assert summary["total_sell_absorptions"] == 0
        assert summary["dominant_side"] == "NEUTRAL"

    def test_recent_lists_are_capped_at_five(self):
        df = _df_for_absorption("buy", positions=list(range(30, 40)))
        summary = AbsorptionAnalyzer(df).get_summary()

        assert len(summary["recent_buy_absorptions"]) <= 5
        assert len(summary["recent_sell_absorptions"]) <= 5

    def test_print_side_effect_is_captured(self, capsys):
        df = _df_for_absorption("buy")
        AbsorptionAnalyzer(df).get_summary()

        captured = capsys.readouterr()
        assert isinstance(captured.out, str)
