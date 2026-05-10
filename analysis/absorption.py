import pandas as pd

from config.settings import settings
from utils.logger import setup_logger

logger = setup_logger("absorption")


class AbsorptionAnalyzer:
    """
    Identifies absorption zones where large participants absorb aggressive flow
    without allowing price to travel meaningfully.
    """

    def __init__(self, df: pd.DataFrame):
        self.df = df.copy()
        self.absorptions = []
        self._buy_absorptions = None
        self._sell_absorptions = None

    def _build_absorption_signal(self, candle, index: int, direction: str, vol_vs_avg: float) -> dict:
        if direction == "buy":
            signal_type = "BUY_ABSORPTION"
            delta_desc = "negativo"
            side_desc = "Institucional ABSORVENDO venda"
            signal_bias = "BULLISH"
        else:
            signal_type = "SELL_ABSORPTION"
            delta_desc = "positivo"
            side_desc = "Institucional ABSORVENDO compra"
            signal_bias = "BEARISH"

        return {
            "type": signal_type,
            "datetime": self.df.index[index],
            "price": candle["close"],
            "price_low": candle["low"],
            "price_high": candle["high"],
            "volume": candle["volume"],
            "volume_ratio": round(vol_vs_avg, 2),
            "volume_delta": round(candle["volume_delta"], 2),
            "body_ratio": round(candle["body_ratio"], 4),
            "interpretation": (
                f"{side_desc} em ${candle['close']:,.2f}. "
                f"Volume {vol_vs_avg:.1f}x acima da media. "
                f"Delta {delta_desc} ({candle['volume_delta']:,.0f}) mas preco "
                f"{'sustentado' if direction == 'buy' else 'contido'}. "
                f"Sinal {signal_bias}."
            ),
            "strength": self._calculate_absorption_strength(candle, vol_vs_avg),
        }

    def _detect_absorption(self, direction: str) -> list:
        signals = []

        for i in range(20, len(self.df)):
            candle = self.df.iloc[i]
            context = self.df.iloc[i - 20:i]
            avg_volume = context["volume"].mean()

            if avg_volume <= 0 or pd.isna(avg_volume):
                continue

            small_body = candle["body_ratio"] <= settings.ABSORPTION_BODY_RATIO
            mid_range = candle["low"] + (candle["range"] * 0.5)
            vol_vs_avg = candle["volume"] / avg_volume
            high_volume = vol_vs_avg >= settings.ABSORPTION_VOLUME_MULTIPLIER

            if direction == "buy":
                delta_check = candle["volume_delta"] < 0
                close_check = candle["close"] >= mid_range
            else:
                delta_check = candle["volume_delta"] > 0
                close_check = candle["close"] <= mid_range

            if (
                high_volume
                and delta_check
                and small_body
                and close_check
            ):
                signals.append(self._build_absorption_signal(candle, i, direction, vol_vs_avg))

        return signals

    def detect_buy_absorption(self) -> list:
        """
        Sell-side absorption: institutional buying absorbs seller pressure.
        """
        if self._buy_absorptions is None:
            self._buy_absorptions = self._detect_absorption("buy")
        return self._buy_absorptions

    def detect_sell_absorption(self) -> list:
        """
        Buy-side absorption: institutional selling absorbs buyer pressure.
        """
        if self._sell_absorptions is None:
            self._sell_absorptions = self._detect_absorption("sell")
        return self._sell_absorptions

    def detect_price_absorption_zones(self, all_absorptions: list = None) -> list:
        """
        Identifies price zones where absorption happened more than once.
        """
        if all_absorptions is None:
            all_absorptions = self.detect_buy_absorption() + self.detect_sell_absorption()

        if not all_absorptions:
            return []

        df_abs = pd.DataFrame(all_absorptions)

        zones = []
        used = set()
        for i, row in df_abs.iterrows():
            if i in used:
                continue

            tolerance = row["price"] * 0.003
            nearby = df_abs[
                (abs(df_abs["price"] - row["price"]) <= tolerance)
                & (~df_abs.index.isin(used))
            ]

            if len(nearby) >= 2:
                zone = {
                    "zone_price": nearby["price"].mean(),
                    "zone_low": nearby["price_low"].min(),
                    "zone_high": nearby["price_high"].max(),
                    "count": len(nearby),
                    "types": nearby["type"].value_counts().to_dict(),
                    "avg_volume_ratio": nearby["volume_ratio"].mean(),
                    "strength": "STRONG" if len(nearby) >= 3 else "MODERATE",
                    "interpretation": (
                        f"ZONA DE ABSORCAO INSTITUCIONAL em ~${nearby['price'].mean():,.2f}. "
                        f"Tocada {len(nearby)}x com absorcao confirmada. "
                        f"Volume medio {nearby['volume_ratio'].mean():.1f}x acima da media."
                    ),
                }
                zones.append(zone)
                used.update(nearby.index.tolist())

        return sorted(zones, key=lambda x: x["avg_volume_ratio"], reverse=True)

    def _calculate_absorption_strength(self, candle, vol_ratio) -> str:
        """Classify absorption strength."""
        score = 0
        score += min(vol_ratio / 2, 3)
        score += (1 - candle["body_ratio"]) * 2

        if score >= 4.2:
            return "VERY_STRONG"
        if score >= 3.2:
            return "STRONG"
        if score >= 2.4:
            return "MODERATE"
        return "WEAK"

    def get_summary(self) -> dict:
        """Return a full absorption summary."""
        buy_abs = self.detect_buy_absorption()
        sell_abs = self.detect_sell_absorption()
        zones = self.detect_price_absorption_zones(buy_abs + sell_abs)

        all_absorptions = sorted(
            buy_abs + sell_abs,
            key=lambda item: item["datetime"],
        )

        recent_buy = [a for a in buy_abs[-5:]] if buy_abs else []
        recent_sell = [a for a in sell_abs[-5:]] if sell_abs else []

        if len(buy_abs) > len(sell_abs):
            dominant_side = "BUYERS"
        elif len(sell_abs) > len(buy_abs):
            dominant_side = "SELLERS"
        else:
            dominant_side = "NEUTRAL"

        logger.info(
            "Absorption - Buy: %s | Sell: %s | Zones: %s",
            len(buy_abs),
            len(sell_abs),
            len(zones),
        )

        return {
            "total_buy_absorptions": len(buy_abs),
            "total_sell_absorptions": len(sell_abs),
            "recent_buy_absorptions": recent_buy,
            "recent_sell_absorptions": recent_sell,
            "absorption_zones": zones,
            "dominant_side": dominant_side,
            "last_absorption": all_absorptions[-1] if all_absorptions else None,
        }
