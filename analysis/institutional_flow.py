import pandas as pd
import numpy as np
from config.settings import settings
from utils.logger import setup_logger

logger = setup_logger("institutional_flow")

class InstitutionalFlowAnalyzer:
    """
    Analisa FLUXO e AÇÃO INSTITUCIONAL.
    
    Foca em:
    - Agressão de grandes players
    - Déficit/surplus de volume em níveis chave
    - Impressão de ordens institucionais
    - Desequilíbrio comprador/vendedor
    - Sequências de delta que indicam acumulação/distribuição
    """
    
    def __init__(self, df: pd.DataFrame, trades_df: pd.DataFrame = None):
        self.df = df.copy()
        self.trades = trades_df
    
    def analyze_delta_profile(self) -> dict:
        """
        Analisa perfil do Delta para identificar
        quem está no controle: compradores ou vendedores agressivos.
        """
        recent = self.df.iloc[-20:]

        if recent.empty:
            return {
                'available': False,
                'control': 'UNKNOWN',
                'interpretation': 'Sem candles suficientes para análise de delta.'
            }

        required = {'close', 'volume', 'volume_delta'}
        missing = required - set(recent.columns)
        if missing:
            raise ValueError(f"DataFrame sem colunas obrigatórias: {sorted(missing)}")
        
        # Delta cumulativo recente
        cumulative_delta = recent['volume_delta'].sum()
        total_volume = recent['volume'].sum()
        net_delta_ratio = cumulative_delta / total_volume if total_volume > 0 else 0.0
        
        # Consistência do delta
        positive_deltas = (recent['volume_delta'] > 0).sum()
        negative_deltas = (recent['volume_delta'] < 0).sum()
        
        # Delta máximo/mínimo (impulsos)
        max_buy_delta = recent['volume_delta'].max()
        max_sell_delta = recent['volume_delta'].min()
        
        # Divergência delta/preço
        price_direction = recent['close'].iloc[-1] - recent['close'].iloc[0]
        price_move_pct = (
            price_direction / recent['close'].iloc[0] * 100
            if recent['close'].iloc[0] != 0 else 0.0
        )
        
        divergence = (
            (
                price_move_pct > settings.DELTA_DIVERGENCE_PRICE_THRESHOLD and
                net_delta_ratio < -settings.DELTA_DIVERGENCE_RATIO_THRESHOLD
            ) or
            (
                price_move_pct < -settings.DELTA_DIVERGENCE_PRICE_THRESHOLD and
                net_delta_ratio > settings.DELTA_DIVERGENCE_RATIO_THRESHOLD
            )
        )
        
        # Mantém a contagem de candles como consistência, mas não como controle.
        candle_buy_ratio = positive_deltas / len(recent)
        
        if net_delta_ratio > settings.NET_DELTA_CONTROL_THRESHOLD:
            control = 'BUYERS_IN_CONTROL'
        elif net_delta_ratio < -settings.NET_DELTA_CONTROL_THRESHOLD:
            control = 'SELLERS_IN_CONTROL'
        else:
            control = 'BALANCED'
        
        return {
            'cumulative_delta_20': round(cumulative_delta, 2),
            'total_volume_20': round(total_volume, 2),
            'net_delta_ratio': round(net_delta_ratio, 4),
            'positive_candles': int(positive_deltas),
            'negative_candles': int(negative_deltas),
            'buy_dominance_pct': round(candle_buy_ratio * 100, 1),
            'max_buy_impulse': round(max_buy_delta, 2),
            'max_sell_impulse': round(max_sell_delta, 2),
            'price_move_pct_20': round(price_move_pct, 4),
            'delta_price_divergence': divergence,
            'control': control,
            'interpretation': (
                f"Delta acumulado 20 candles: {cumulative_delta:+,.0f}. "
                f"Delta/volume: {net_delta_ratio:+.2%}. "
                f"Movimento preço: {price_move_pct:+.2f}%. "
                f"Controle: {control}. "
                f"{'DIVERGÊNCIA detectada - possível reversão.' if divergence else 'Sem divergência.'}"
            )
        }
    
    def detect_large_player_aggression(self) -> list:
        """
        Detecta momentos de AGRESSÃO de grandes players.
        
        Sinais de agressão institucional:
        - Candle com volume muito alto E delta dominante em uma direção
        - Buy/Sell ratio > 75% do volume em um candle
        - Sequência de deltas na mesma direção com volume elevado
        """
        signals = []
        threshold = settings.INSTITUTIONAL_VOLUME_PERCENTILE / 100
        vol_threshold = self.df['volume'].quantile(threshold)
        
        for i in range(10, len(self.df)):
            candle = self.df.iloc[i]
            context = self.df.iloc[i-10:i]
            
            # Volume institucional
            is_institutional_volume = candle['volume'] >= vol_threshold
            
            if not is_institutional_volume:
                continue
            
            # Dominância direcional do volume
            buy_dominance = candle['buy_ratio'] >= 0.72  # 72% compra agressiva
            sell_dominance = candle['buy_ratio'] <= 0.28  # 72% venda agressiva
            
            if buy_dominance:
                aggression_type = 'INSTITUTIONAL_BUY_AGGRESSION'
                direction = 'BULLISH'
                desc = f"AGRESSÃO COMPRADORA INSTITUCIONAL"
                dominance_pct = candle['buy_ratio'] * 100
            elif sell_dominance:
                aggression_type = 'INSTITUTIONAL_SELL_AGGRESSION'
                direction = 'BEARISH'
                desc = f"AGRESSÃO VENDEDORA INSTITUCIONAL"
                dominance_pct = (1 - candle['buy_ratio']) * 100
            else:
                continue
            
            vol_ratio = candle['volume'] / context['volume'].mean()
            
            signal = {
                'type': aggression_type,
                'direction': direction,
                'datetime': self.df.index[i],
                'price': candle['close'],
                'volume': round(candle['volume'], 4),
                'volume_ratio': round(vol_ratio, 2),
                'dominance_pct': round(dominance_pct, 1),
                'volume_delta': round(candle['volume_delta'], 4),
                'interpretation': (
                    f"{desc} em ${candle['close']:,.2f}. "
                    f"Dominância: {dominance_pct:.1f}% na direção {direction}. "
                    f"Volume {vol_ratio:.1f}x acima da média."
                )
            }
            signals.append(signal)
        
        return signals
    
    def detect_institutional_sequences(self) -> list:
        """
        Detecta SEQUÊNCIAS de ação institucional.
        
        Uma sequência é quando grandes players
        operam consistentemente na mesma direção
        por vários candles consecutivos.
        """
        sequences = []
        min_sequence = 3  # Mínimo 3 candles na mesma direção
        
        i = 10
        while i < len(self.df):
            candle = self.df.iloc[i]
            
            # Verifica se é candle de volume elevado
            if candle['vol_percentile'] < 70:
                i += 1
                continue
            
            # Tenta estender sequência
            direction = 'BUY' if candle['volume_delta'] > 0 else 'SELL'
            sequence_candles = [i]
            
            j = i + 1
            while j < len(self.df) and j < i + 10:
                next_candle = self.df.iloc[j]
                next_direction = 'BUY' if next_candle['volume_delta'] > 0 else 'SELL'
                
                if (next_direction == direction and 
                    next_candle['vol_percentile'] >= 60):
                    sequence_candles.append(j)
                    j += 1
                else:
                    break
            
            if len(sequence_candles) >= min_sequence:
                seq_data = self.df.iloc[sequence_candles]
                
                sequence = {
                    'type': f'INSTITUTIONAL_{direction}_SEQUENCE',
                    'direction': direction,
                    'start_datetime': self.df.index[sequence_candles[0]],
                    'end_datetime': self.df.index[sequence_candles[-1]],
                    'candle_count': len(sequence_candles),
                    'price_start': seq_data['open'].iloc[0],
                    'price_end': seq_data['close'].iloc[-1],
                    'price_move_pct': round(
                        (seq_data['close'].iloc[-1] - seq_data['open'].iloc[0]) / 
                        seq_data['open'].iloc[0] * 100, 2
                    ),
                    'total_volume': round(seq_data['volume'].sum(), 4),
                    'total_delta': round(seq_data['volume_delta'].sum(), 4),
                    'avg_dominance': round(seq_data['buy_ratio'].mean() * 100, 1),
                    'interpretation': (
                        f"SEQUÊNCIA INSTITUCIONAL {direction} "
                        f"de {len(sequence_candles)} candles. "
                        f"Movimento: {((seq_data['close'].iloc[-1] - seq_data['open'].iloc[0]) / seq_data['open'].iloc[0] * 100):+.2f}%. "
                        f"Grandes players operando com consistência."
                    )
                }
                sequences.append(sequence)
                i = sequence_candles[-1] + 1
            else:
                i += 1
        
        return sequences
    
    def analyze_order_book_defense(self, order_book_levels: dict) -> dict:
        """
        Analisa defesa no order book.
        Identifica onde grandes players colocaram
        ordens para defender posições.
        """
        if not order_book_levels:
            return {'available': False}

        if order_book_levels.get('available') is False:
            return order_book_levels
        
        current_price = self.df['close'].iloc[-1]
        
        # Analisa muros de compra (defesa de posição long)
        bid_walls = order_book_levels.get('bid_walls', [])
        ask_walls = order_book_levels.get('ask_walls', [])
        
        # Classifica intenção dos muros
        analysis = {
            'available': True,
            'current_price': current_price,
            'bid_walls': bid_walls,
            'ask_walls': ask_walls,
            'bid_ask_imbalance': order_book_levels.get('bid_ask_imbalance', 1.0),
            'bid_ask_imbalance_total': order_book_levels.get('bid_ask_imbalance_total'),
            'bid_ask_imbalance_10': order_book_levels.get('bid_ask_imbalance_10'),
            'book_pressure_10': order_book_levels.get('book_pressure_10'),
            'best_bid': order_book_levels.get('best_bid'),
            'best_ask': order_book_levels.get('best_ask'),
            'mid_price': order_book_levels.get('mid_price'),
            'spread': order_book_levels.get('spread'),
            'spread_pct': order_book_levels.get('spread_pct'),
            'microprice': order_book_levels.get('microprice'),
            'strongest_support': order_book_levels.get('strongest_support'),
            'strongest_resistance': order_book_levels.get('strongest_resistance'),
            'bid_clusters': order_book_levels.get('bid_clusters', []),
            'ask_clusters': order_book_levels.get('ask_clusters', []),
        }
        
        # Classifica desequilíbrio do book
        imbalance = order_book_levels.get('bid_ask_imbalance', 1.0)
        
        if imbalance > 1.5:
            analysis['book_bias'] = 'STRONG_BUY_WALL'
            analysis['book_interpretation'] = (
                f"Order book com FORTE DEFESA COMPRADORA. "
                f"Ratio bid/ask: {imbalance:.2f}. "
                f"Institucional defendendo lados longos."
            )
        elif imbalance < 0.67:
            analysis['book_bias'] = 'STRONG_SELL_WALL'
            analysis['book_interpretation'] = (
                f"Order book com FORTE DEFESA VENDEDORA. "
                f"Ratio bid/ask: {imbalance:.2f}. "
                f"Institucional contendo pressão compradora."
            )
        else:
            analysis['book_bias'] = 'BALANCED'
            analysis['book_interpretation'] = (
                f"Order book EQUILIBRADO. Ratio: {imbalance:.2f}. "
                f"Sem defesa dominante visível."
            )
        
        return analysis
    
    def get_summary(self, order_book_levels: dict = None) -> dict:
        """Resumo completo do fluxo institucional."""
        delta_profile = self.analyze_delta_profile()
        aggressions = self.detect_large_player_aggression()
        sequences = self.detect_institutional_sequences()
        book_defense = self.analyze_order_book_defense(order_book_levels or {})
        
        logger.info(
            "Institutional flow - Control: %s | Aggressions: %s | Sequences: %s",
            delta_profile["control"],
            len(aggressions),
            len(sequences),
        )
        
        return {
            'delta_profile': delta_profile,
            'recent_aggressions': aggressions[-5:] if aggressions else [],
            'institutional_sequences': sequences[-3:] if sequences else [],
            'book_defense': book_defense,
            'overall_bias': delta_profile['control'],
            'last_aggression': aggressions[-1] if aggressions else None
        }
