from typing import Optional

import pandas as pd

from config.settings import settings
from utils.logger import setup_logger

logger = setup_logger("liquidity_sweep")


class LiquiditySweepAnalyzer:
    """
    Detects liquidity sweeps above recent highs or below recent lows.

    Bullish sweep:
    - breaks below the previous low;
    - rejects with positive delta;
    - closes back above the swept low.

    Bearish sweep:
    - breaks above the previous high;
    - rejects with negative delta;
    - closes back below the swept high.
    """

    def __init__(self, df: pd.DataFrame, lookback: int = None):
        self.df = df.copy()
        self.lookback = lookback or settings.LIQUIDITY_SWEEP_LOOKBACK
        self.max_sweep_distance_pct = settings.LIQUIDITY_SWEEP_MAX_DISTANCE_PCT

        required = {"high", "low", "close", "volume", "volume_delta"}
        missing = required - set(self.df.columns)
        if missing:
            raise ValueError(f"DataFrame missing required columns: {sorted(missing)}")

    @staticmethod
    def _get_last_swing_high(context: pd.DataFrame, window: int = 2) -> Optional[float]:
        highs = context["high"]
        swing = pd.Series(True, index=highs.index)
        for offset in range(1, window + 1):
            swing &= highs.shift(offset) < highs
            swing &= highs.shift(-offset) < highs
        swings = highs[swing]
        return float(swings.iloc[-1]) if not swings.empty else None

    @staticmethod
    def _get_last_swing_low(context: pd.DataFrame, window: int = 2) -> Optional[float]:
        lows = context["low"]
        swing = pd.Series(True, index=lows.index)
        for offset in range(1, window + 1):
            swing &= lows.shift(offset) > lows
            swing &= lows.shift(-offset) > lows
        swings = lows[swing]
        return float(swings.iloc[-1]) if not swings.empty else None

    def detect_sweeps(self) -> list:
        """Detect false breakouts with directional delta and elevated volume."""
        signals = []

        for i in range(self.lookback, len(self.df)):
            candle = self.df.iloc[i]
            context = self.df.iloc[i - self.lookback:i]
            avg_volume = context["volume"].mean()

            previous_high = self._get_last_swing_high(context)
            previous_low = self._get_last_swing_low(context)
            volume_ratio = candle["volume"] / avg_volume if avg_volume > 0 else 0.0

            swept_high = previous_high is not None and candle["high"] > previous_high
            failed_above = previous_high is not None and candle["close"] < previous_high
            sell_aggression_on_rejection = candle["volume_delta"] < 0

            if (
                swept_high
                and failed_above
                and sell_aggression_on_rejection
                and volume_ratio >= settings.LIQUIDITY_SWEEP_VOLUME_RATIO
            ):
                sweep_distance_pct = (
                    (candle["high"] - previous_high) / previous_high * 100
                    if previous_high and previous_high > 0 else 0.0
                )
                if sweep_distance_pct > self.max_sweep_distance_pct:
                    continue
                signals.append({
                    "type": "BEARISH_LIQUIDITY_SWEEP",
                    "direction": "BEARISH",
                    "datetime": self.df.index[i],
                    "swept_level": round(previous_high, 2),
                    "high": round(candle["high"], 2),
                    "close": round(candle["close"], 2),
                    "volume_ratio": round(volume_ratio, 2),
                    "volume_delta": round(candle["volume_delta"], 2),
                    "sweep_distance_pct": round(sweep_distance_pct, 4),
                    "interpretation": (
                        f"Varredura acima de topo em ${previous_high:,.2f}. "
                        f"Delta vendedor entrou na rejeicao e o preco voltou abaixo. "
                        f"Sinal potencialmente BEARISH."
                    ),
                })

            swept_low = previous_low is not None and candle["low"] < previous_low
            failed_below = previous_low is not None and candle["close"] > previous_low
            buy_aggression_on_rejection = candle["volume_delta"] > 0

            if (
                swept_low
                and failed_below
                and buy_aggression_on_rejection
                and volume_ratio >= settings.LIQUIDITY_SWEEP_VOLUME_RATIO
            ):
                sweep_distance_pct = (
                    (previous_low - candle["low"]) / previous_low * 100
                    if previous_low and previous_low > 0 else 0.0
                )
                if sweep_distance_pct > self.max_sweep_distance_pct:
                    continue
                signals.append({
                    "type": "BULLISH_LIQUIDITY_SWEEP",
                    "direction": "BULLISH",
                    "datetime": self.df.index[i],
                    "swept_level": round(previous_low, 2),
                    "low": round(candle["low"], 2),
                    "close": round(candle["close"], 2),
                    "volume_ratio": round(volume_ratio, 2),
                    "volume_delta": round(candle["volume_delta"], 2),
                    "sweep_distance_pct": round(sweep_distance_pct, 4),
                    "interpretation": (
                        f"Varredura abaixo de fundo em ${previous_low:,.2f}. "
                        f"Delta comprador entrou na rejeicao e o preco voltou acima. "
                        f"Sinal potencialmente BULLISH."
                    ),
                })

        return signals

    def get_summary(self) -> dict:
        """Return a compact summary of detected liquidity sweeps."""
        sweeps = self.detect_sweeps()
        bullish = [sweep for sweep in sweeps if sweep["direction"] == "BULLISH"]
        bearish = [sweep for sweep in sweeps if sweep["direction"] == "BEARISH"]
        sorted_sweeps = sorted(sweeps, key=lambda item: item["datetime"])

        if len(bullish) > len(bearish):
            sweep_bias = "BULLISH"
        elif len(bearish) > len(bullish):
            sweep_bias = "BEARISH"
        else:
            sweep_bias = "NEUTRAL"

        logger.info(
            "Liquidity sweep - Bullish: %s | Bearish: %s | Bias: %s",
            len(bullish),
            len(bearish),
            sweep_bias,
        )

        return {
            "total_sweeps": len(sweeps),
            "total_bullish_sweeps": len(bullish),
            "total_bearish_sweeps": len(bearish),
            "bullish_sweeps": bullish[-5:] if bullish else [],
            "bearish_sweeps": bearish[-5:] if bearish else [],
            "recent_sweeps": sorted_sweeps[-5:] if sorted_sweeps else [],
            "sweep_bias": sweep_bias,
            "last_sweep": sorted_sweeps[-1] if sorted_sweeps else None,
        }
