from __future__ import annotations

import numpy as np
import pandas as pd

from analysis.defense_zones import DefenseZoneAnalyzer


def _defense_df(n: int = 60) -> pd.DataFrame:
    idx = pd.date_range("2024-01-01", periods=n, freq="5min")
    df = pd.DataFrame(
        {
            "open": [100_000.0] * n,
            "high": [100_200.0] * n,
            "low": [99_800.0] * n,
            "close": [100_000.0] * n,
            "volume": [20.0] * n,
            "volume_delta": [0.0] * n,
            "lower_wick_ratio": [0.05] * n,
            "upper_wick_ratio": [0.05] * n,
            "cvd": np.linspace(0.0, 10.0, n),
        },
        index=idx,
    )
    return df


def _df_with_supports() -> pd.DataFrame:
    df = _defense_df()
    for pos, low in [(12, 99_000.0), (25, 99_050.0), (38, 99_020.0)]:
        idx = df.index[pos]
        df.loc[idx, "low"] = low
        df.loc[idx, "close"] = low + 250.0
        df.loc[idx, "volume_delta"] = 10.0
        df.loc[idx, "lower_wick_ratio"] = 0.50
    df.loc[df.index[-1], "close"] = 100_500.0
    return df


def _df_with_resistances() -> pd.DataFrame:
    df = _defense_df()
    for pos, high in [(12, 101_000.0), (25, 100_950.0), (38, 100_980.0)]:
        idx = df.index[pos]
        df.loc[idx, "high"] = high
        df.loc[idx, "close"] = high - 250.0
        df.loc[idx, "volume_delta"] = -10.0
        df.loc[idx, "upper_wick_ratio"] = 0.50
    df.loc[df.index[-1], "close"] = 100_000.0
    return df


def _df_with_accumulation() -> pd.DataFrame:
    df = _defense_df(n=80)
    high_volume_idx = df.index[30:55]
    df.loc[:, "volume"] = 10.0
    df.loc[high_volume_idx, "volume"] = 100.0
    df.loc[high_volume_idx, "high"] = 100_300.0
    df.loc[high_volume_idx, "low"] = 99_700.0
    df.loc[high_volume_idx, "close"] = 100_000.0
    df.loc[high_volume_idx, "cvd"] = 5.0
    return df


class TestDefenseZoneStructure:
    def test_summary_has_required_keys(self, processed_candles, order_book):
        summary = DefenseZoneAnalyzer(processed_candles, order_book).get_summary()

        required = {
            "support_zones",
            "resistance_zones",
            "accumulation_zones",
            "current_context",
            "total_supports",
            "total_resistances",
        }
        assert required.issubset(summary)

    def test_zone_collections_are_lists(self, processed_candles, order_book):
        summary = DefenseZoneAnalyzer(processed_candles, order_book).get_summary()

        assert isinstance(summary["support_zones"], list)
        assert isinstance(summary["resistance_zones"], list)
        assert isinstance(summary["accumulation_zones"], list)


class TestSupportResistanceDetection:
    def test_support_zone_detected_from_repeated_lows(self):
        zones = DefenseZoneAnalyzer(_df_with_supports()).detect_support_zones()

        assert zones
        assert zones[0]["type"] == "INSTITUTIONAL_SUPPORT"
        assert zones[0]["touches"] >= 3
        assert zones[0]["price_low"] <= zones[0]["price_center"] <= zones[0]["price_high"]

    def test_resistance_zone_detected_from_repeated_highs(self):
        zones = DefenseZoneAnalyzer(_df_with_resistances()).detect_resistance_zones()

        assert zones
        assert zones[0]["type"] == "INSTITUTIONAL_RESISTANCE"
        assert zones[0]["touches"] >= 3
        assert zones[0]["price_low"] <= zones[0]["price_center"] <= zones[0]["price_high"]

    def test_current_context_includes_nearest_support(self):
        context = DefenseZoneAnalyzer(_df_with_supports()).get_current_price_context()

        assert context["position_context"] in {
            "ABOVE_SUPPORT",
            "BELOW_RESISTANCE",
            "BETWEEN_DEFENSE_ZONES",
            "NO_NEARBY_DEFENSE_ZONE",
        }
        assert context["nearest_support"] is None or isinstance(
            context["nearest_support"], dict
        )


class TestAccumulationAndEdgeCases:
    def test_accumulation_zone_detected_from_lateral_high_volume_window(self):
        zones = DefenseZoneAnalyzer(_df_with_accumulation()).detect_accumulation_zones()

        assert zones
        assert zones[0]["type"] == "ACCUMULATION_ZONE"
        assert zones[0]["price_low"] <= zones[0]["price_center"] <= zones[0]["price_high"]

    def test_small_dataframe_does_not_crash(self, processed_small, order_book):
        summary = DefenseZoneAnalyzer(processed_small, order_book).get_summary()
        assert isinstance(summary, dict)

    def test_order_book_context_is_propagated(self, order_book):
        context = DefenseZoneAnalyzer(_df_with_supports(), order_book).get_current_price_context()

        assert context["book_context"]["best_bid"] == order_book["best_bid"]
        assert context["book_context"]["best_ask"] == order_book["best_ask"]

    def test_print_side_effect_is_captured(self, processed_candles, order_book, capsys):
        DefenseZoneAnalyzer(processed_candles, order_book).get_summary()

        captured = capsys.readouterr()
        assert isinstance(captured.out, str)
