import pandas as pd
import numpy as np
from config.settings import settings
from utils.logger import setup_logger

logger = setup_logger("exhaustion")

class ExhaustionAnalyzer:
    """
    Identifica sinais de EXAUSTÃO - quando o movimento
    atual está perdendo força e grandes players estão
    encerrando posições.
    
    Tipos de Exaustão:
    1. Exaustão de Alta - compradores sem força
    2. Exaustão de Baixa - vendedores sem força
    3. Exaustão de Volume - CVD divergindo do preço
    4. Climax de Volume - spike final antes da reversão
    """
    
    def __init__(self, df: pd.DataFrame):
        self.df = df.copy()
    
    def detect_upside_exhaustion(self) -> list:
        """
        Exaustão de ALTA - movimento de subida perdendo força.
        
        Sinais Clássicos:
        - Candles com wicks superiores crescentes
        - Volume declinando em novos topos
        - CVD divergindo negativamente do preço
        - Delta crescentemente negativo em topos
        - Range dos candles diminuindo progressivamente
        """
        signals = []
        lookback = 5
        
        for i in range(lookback + 14, len(self.df)):
            window = self.df.iloc[i-lookback:i+1]
            candle = self.df.iloc[i]
            
            # Preço subindo mas...
            price_rising = window['close'].iloc[-1] > window['close'].iloc[0]
            
            # 1. Volume declinando (institucional parando de comprar)
            volume_declining = (
                window['volume'].iloc[-3:].mean() < 
                window['volume'].iloc[:3].mean() * 0.75
            )
            
            # 2. Wicks superiores dominando (rejeição nos topos)
            recent_upper_wicks = window['upper_wick_ratio'].iloc[-3:].mean()
            upper_wick_dominant = recent_upper_wicks > 0.35
            
            # 3. CVD divergindo (preço sobe, CVD cai ou estagna)
            if 'cvd' in self.df.columns:
                cvd_diverging = (
                    window['cvd'].iloc[-1] < window['cvd'].iloc[-3] and 
                    price_rising
                )
            else:
                cvd_diverging = False
            
            # 4. Delta negativo nos últimos candles de alta
            bearish_delta_on_highs = (
                window[window['is_bullish']]['volume_delta'].iloc[-2:].mean() < 0
                if len(window[window['is_bullish']]) >= 2 else False
            )
            
            # 5. Range dos candles diminuindo (perda de momentum)
            range_declining = (
                window['range'].iloc[-3:].mean() < 
                window['range'].iloc[:3].mean() * 0.7
            )
            
            # Conta sinais confirmados
            signals_count = sum([
                volume_declining,
                upper_wick_dominant,
                cvd_diverging,
                bearish_delta_on_highs,
                range_declining
            ])
            
            if price_rising and signals_count >= 3:
                strength = (
                    'CRITICAL' if signals_count == 5 else
                    'STRONG' if signals_count == 4 else
                    'MODERATE'
                )
                
                signal = {
                    'type': 'UPSIDE_EXHAUSTION',
                    'datetime': self.df.index[i],
                    'price': candle['close'],
                    'signals_confirmed': signals_count,
                    'strength': strength,
                    'volume_declining': volume_declining,
                    'upper_wick_dominant': upper_wick_dominant,
                    'cvd_diverging': cvd_diverging,
                    'bearish_delta': bearish_delta_on_highs,
                    'range_declining': range_declining,
                    'interpretation': (
                        f"EXAUSTÃO DE ALTA em ${candle['close']:,.2f}. "
                        f"{signals_count}/5 sinais confirmados. "
                        f"Compradores perdendo força. Atenção para reversão."
                    )
                }
                signals.append(signal)
        
        return signals
    
    def detect_downside_exhaustion(self) -> list:
        """
        Exaustão de BAIXA - movimento de queda perdendo força.
        
        Sinais Clássicos:
        - Candles com wicks inferiores crescentes
        - Volume declinando em novos fundos
        - CVD divergindo positivamente do preço
        - Delta crescentemente positivo em fundos
        """
        signals = []
        lookback = 5
        
        for i in range(lookback + 14, len(self.df)):
            window = self.df.iloc[i-lookback:i+1]
            candle = self.df.iloc[i]
            
            price_falling = window['close'].iloc[-1] < window['close'].iloc[0]
            
            volume_declining = (
                window['volume'].iloc[-3:].mean() < 
                window['volume'].iloc[:3].mean() * 0.75
            )
            
            recent_lower_wicks = window['lower_wick_ratio'].iloc[-3:].mean()
            lower_wick_dominant = recent_lower_wicks > 0.35
            
            if 'cvd' in self.df.columns:
                cvd_diverging = (
                    window['cvd'].iloc[-1] > window['cvd'].iloc[-3] and
                    price_falling
                )
            else:
                cvd_diverging = False
            
            bullish_delta_on_lows = (
                window[~window['is_bullish']]['volume_delta'].iloc[-2:].mean() > 0
                if len(window[~window['is_bullish']]) >= 2 else False
            )
            
            range_declining = (
                window['range'].iloc[-3:].mean() < 
                window['range'].iloc[:3].mean() * 0.7
            )
            
            signals_count = sum([
                volume_declining,
                lower_wick_dominant,
                cvd_diverging,
                bullish_delta_on_lows,
                range_declining
            ])
            
            if price_falling and signals_count >= 3:
                strength = (
                    'CRITICAL' if signals_count == 5 else
                    'STRONG' if signals_count == 4 else
                    'MODERATE'
                )
                
                signal = {
                    'type': 'DOWNSIDE_EXHAUSTION',
                    'datetime': self.df.index[i],
                    'price': candle['close'],
                    'signals_confirmed': signals_count,
                    'strength': strength,
                    'volume_declining': volume_declining,
                    'lower_wick_dominant': lower_wick_dominant,
                    'cvd_diverging': cvd_diverging,
                    'bullish_delta': bullish_delta_on_lows,
                    'range_declining': range_declining,
                    'interpretation': (
                        f"EXAUSTÃO DE BAIXA em ${candle['close']:,.2f}. "
                        f"{signals_count}/5 sinais confirmados. "
                        f"Vendedores perdendo força. Atenção para recuperação."
                    )
                }
                signals.append(signal)
        
        return signals
    
    def detect_volume_climax(self) -> list:
        """
        Detecta exaustão usando CVD (Cumulative Volume Delta).
        Quando CVD diverge do preço.
        """
        signals = []
        
        for i in range(30, len(self.df)):
            candle = self.df.iloc[i]
            recent = self.df.iloc[i-30:i]
            
            # Preço fazendo nova alta mas CVD não
            price_high = candle['close'] > recent['close'].max()
            cvd_lower = candle['cvd'] < recent['cvd'].max()
            
            # Ou preço fazendo nova baixa mas CVD não
            price_low = candle['close'] < recent['close'].min()
            cvd_higher = candle['cvd'] > recent['cvd'].min()
            
            if (price_high and cvd_lower) or (price_low and cvd_higher):
                signal = {
                    'type': 'CVD_EXHAUSTION',
                    'divergence': 'BEARISH' if price_high and cvd_lower else 'BULLISH',
                    'datetime': self.df.index[i],
                    'price': candle['close'],
                    'cvd': round(candle['cvd'], 2),
                    'cvd_divergence': round(candle['cvd_divergence'], 2),
                    'interpretation': (
                        f"EXAUSTÃO CVD - Divergência {'BEARISH' if price_high and cvd_lower else 'BULLISH'}. "
                        f"Preço em novo extremo mas volume não confirma. "
                        f"Reversão provável."
                    ),
                    'confidence': self._calculate_cvd_exhaustion_confidence(recent, candle)
                }
                signals.append(signal)
        
        return signals

    @staticmethod
    def _calculate_cvd_exhaustion_confidence(recent: pd.DataFrame, candle: pd.Series) -> str:
        """Classifica a confianca da divergencia entre preco e CVD."""
        price_range = recent['close'].max() - recent['close'].min()
        cvd_range = recent['cvd'].max() - recent['cvd'].min()

        price_range = price_range if price_range else np.nan
        cvd_range = cvd_range if cvd_range else np.nan

        price_extension = max(
            abs(candle['close'] - recent['close'].max()),
            abs(candle['close'] - recent['close'].min())
        ) / price_range
        cvd_extension = max(
            abs(candle['cvd'] - recent['cvd'].max()),
            abs(candle['cvd'] - recent['cvd'].min())
        ) / cvd_range

        score = 0
        if candle.get('vol_zscore', 0) >= 2:
            score += 1
        if price_extension >= 0.15:
            score += 1
        if cvd_extension <= 0.35:
            score += 1
        if candle.get('body_ratio', 1) <= settings.EXHAUSTION_CANDLE_RATIO:
            score += 1

        if score >= 3:
            return 'HIGH'
        if score == 2:
            return 'MODERATE'
        return 'LOW'
    
    def get_summary(self) -> dict:
        """Resumo completo de exaustões detectadas."""
        upside = self.detect_upside_exhaustion()
        downside = self.detect_downside_exhaustion()
        climax = self.detect_volume_climax()
        
        # Determina viés de exaustão
        if len(upside) > len(downside):
            exhaustion_bias = 'UPSIDE_EXHAUSTED'
        elif len(downside) > len(upside):
            exhaustion_bias = 'DOWNSIDE_EXHAUSTED'
        else:
            exhaustion_bias = 'BALANCED'
        
        logger.info(
            "Exhaustion - Upside: %s | Downside: %s | Climax: %s | Bias: %s",
            len(upside),
            len(downside),
            len(climax),
            exhaustion_bias,
        )
        
        return {
            'upside_exhaustion': upside[-5:] if upside else [],
            'downside_exhaustion': downside[-5:] if downside else [],
            'volume_climax': climax[-3:] if climax else [],
            'exhaustion_bias': exhaustion_bias,
            'total_signals': len(upside) + len(downside) + len(climax)
        }

