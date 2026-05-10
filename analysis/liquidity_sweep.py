import pandas as pd
from colorama import Fore, Style

from config.settings import settings


class LiquiditySweepAnalyzer:
    """
    Detecta varridas de liquidez acima de topos ou abaixo de fundos recentes.

    Bullish sweep:
    - rompe fundo anterior;
    - atrai venda agressiva;
    - fecha novamente acima do fundo rompido.

    Bearish sweep:
    - rompe topo anterior;
    - atrai compra agressiva;
    - fecha novamente abaixo do topo rompido.
    """

    def __init__(self, df: pd.DataFrame, lookback: int = None):
        self.df = df.copy()
        self.lookback = lookback or settings.LIQUIDITY_SWEEP_LOOKBACK
        self.max_sweep_distance_pct = settings.LIQUIDITY_SWEEP_MAX_DISTANCE_PCT

        required = {'high', 'low', 'close', 'volume', 'volume_delta'}
        missing = required - set(self.df.columns)
        if missing:
            raise ValueError(f"DataFrame sem colunas obrigatórias: {sorted(missing)}")

    def detect_sweeps(self) -> list:
        """Detecta falsos rompimentos com delta agressivo e volume elevado."""
        signals = []

        for i in range(self.lookback, len(self.df)):
            candle = self.df.iloc[i]
            context = self.df.iloc[i - self.lookback:i]
            avg_volume = context['volume'].mean()

            previous_high = context['high'].max()
            previous_low = context['low'].min()
            volume_ratio = candle['volume'] / avg_volume if avg_volume > 0 else 0.0

            swept_high = candle['high'] > previous_high
            failed_above = candle['close'] < previous_high
            buy_aggression = candle['volume_delta'] > 0

            if (
                swept_high and
                failed_above and
                buy_aggression and
                volume_ratio >= settings.LIQUIDITY_SWEEP_VOLUME_RATIO
            ):
                sweep_distance_pct = (
                    (candle['high'] - previous_high) / previous_high * 100
                    if previous_high > 0 else 0.0
                )
                if sweep_distance_pct > self.max_sweep_distance_pct:
                    continue
                signals.append({
                    'type': 'BEARISH_LIQUIDITY_SWEEP',
                    'direction': 'BEARISH',
                    'datetime': self.df.index[i],
                    'swept_level': round(previous_high, 2),
                    'high': round(candle['high'], 2),
                    'close': round(candle['close'], 2),
                    'volume_ratio': round(volume_ratio, 2),
                    'volume_delta': round(candle['volume_delta'], 2),
                    'sweep_distance_pct': round(sweep_distance_pct, 4),
                    'interpretation': (
                        f"Varredura acima de topo em ${previous_high:,.2f}. "
                        f"Compra agressiva entrou, mas preço voltou abaixo. "
                        f"Sinal potencialmente BEARISH."
                    )
                })

            swept_low = candle['low'] < previous_low
            failed_below = candle['close'] > previous_low
            sell_aggression = candle['volume_delta'] < 0

            if (
                swept_low and
                failed_below and
                sell_aggression and
                volume_ratio >= settings.LIQUIDITY_SWEEP_VOLUME_RATIO
            ):
                sweep_distance_pct = (
                    (previous_low - candle['low']) / previous_low * 100
                    if previous_low > 0 else 0.0
                )
                if sweep_distance_pct > self.max_sweep_distance_pct:
                    continue
                signals.append({
                    'type': 'BULLISH_LIQUIDITY_SWEEP',
                    'direction': 'BULLISH',
                    'datetime': self.df.index[i],
                    'swept_level': round(previous_low, 2),
                    'low': round(candle['low'], 2),
                    'close': round(candle['close'], 2),
                    'volume_ratio': round(volume_ratio, 2),
                    'volume_delta': round(candle['volume_delta'], 2),
                    'sweep_distance_pct': round(sweep_distance_pct, 4),
                    'interpretation': (
                        f"Varredura abaixo de fundo em ${previous_low:,.2f}. "
                        f"Venda agressiva entrou, mas preço voltou acima. "
                        f"Sinal potencialmente BULLISH."
                    )
                })

        return signals

    def get_summary(self) -> dict:
        """Resumo das varridas de liquidez detectadas."""
        sweeps = self.detect_sweeps()
        bullish = [sweep for sweep in sweeps if sweep['direction'] == 'BULLISH']
        bearish = [sweep for sweep in sweeps if sweep['direction'] == 'BEARISH']
        sorted_sweeps = sorted(sweeps, key=lambda item: item['datetime'])

        if len(bullish) > len(bearish):
            sweep_bias = 'BULLISH'
        elif len(bearish) > len(bullish):
            sweep_bias = 'BEARISH'
        else:
            sweep_bias = 'NEUTRAL'

        print(f"{Fore.CYAN}[LIQUIDITY SWEEP] "
              f"Bullish: {len(bullish)} | "
              f"Bearish: {len(bearish)} | "
              f"Bias: {sweep_bias}{Style.RESET_ALL}")

        return {
            'total_sweeps': len(sweeps),
            'total_bullish_sweeps': len(bullish),
            'total_bearish_sweeps': len(bearish),
            'bullish_sweeps': bullish[-5:] if bullish else [],
            'bearish_sweeps': bearish[-5:] if bearish else [],
            'recent_sweeps': sorted_sweeps[-5:] if sorted_sweeps else [],
            'sweep_bias': sweep_bias,
            'last_sweep': sorted_sweeps[-1] if sorted_sweeps else None,
        }
