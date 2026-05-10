import pandas as pd
import numpy as np
from config.settings import settings
from utils.logger import setup_logger

logger = setup_logger("defense_zones")

class DefenseZoneAnalyzer:
    """
    Identifica ÁREAS DE DEFESA e SUPORTE INSTITUCIONAL.
    
    Zonas de Defesa são regiões onde grandes players
    colocam ordens para defender suas posições.
    
    Tipos:
    - Suporte Institucional: Compras defensivas de longo prazo
    - Resistência Institucional: Vendas defensivas / distribuição
    - Muros de Ordem (Book): Ordens massivas no book
    - Zonas de Acumulação: Preço lateral com volume elevado
    """
    
    def __init__(self, df: pd.DataFrame, order_book: dict = None):
        self.df = df.copy()
        self.order_book = order_book
    
    def detect_support_zones(self) -> list:
        """
        Identifica zonas de suporte institucional.
        
        Critérios:
        - Mínimos com múltiplos toques + rejeição
        - Volume elevado nas rejeições
        - Delta positivo nos toques (compra defensiva)
        - Wicks inferiores dominantes
        """
        zones = []
        
        # Encontra pivôs de mínimo (fundos locais)
        lows = []
        for i in range(5, len(self.df) - 5):
            candle = self.df.iloc[i]
            local_lows = self.df.iloc[i-5:i+5]['low']
            
            if candle['low'] == local_lows.min():
                lows.append({
                    'index': i,
                    'price': candle['low'],
                    'datetime': self.df.index[i],
                    'volume': candle['volume'],
                    'volume_delta': candle['volume_delta'],
                    'lower_wick_ratio': candle['lower_wick_ratio']
                })
        
        if not lows:
            return []
        
        # Agrupa mínimos próximos (dentro de 0.5%)
        df_lows = pd.DataFrame(lows)
        price_range = self.df['close'].mean() * 0.005
        
        support_zones = []
        used = set()
        
        for i, row in df_lows.iterrows():
            if i in used:
                continue
            
            nearby = df_lows[
                (abs(df_lows['price'] - row['price']) <= price_range) &
                (~df_lows.index.isin(used))
            ]
            
            if len(nearby) >= settings.DEFENSE_ZONE_TOUCHES:
                # Verifica qualidade dos toques
                good_rejections = nearby[
                    (nearby['lower_wick_ratio'] > 0.3) |
                    (nearby['volume_delta'] > 0)
                ]
                
                quality_score = len(good_rejections) / len(nearby)
                
                zone = {
                    'type': 'INSTITUTIONAL_SUPPORT',
                    'price_low': nearby['price'].min(),
                    'price_high': nearby['price'].min() + price_range,
                    'price_center': nearby['price'].mean(),
                    'touches': len(nearby),
                    'quality_score': round(quality_score, 2),
                    'avg_volume': nearby['volume'].mean(),
                    'avg_delta': nearby['volume_delta'].mean(),
                    'last_touch': nearby['datetime'].max(),
                    'strength': (
                        'STRONG' if len(nearby) >= 5 and quality_score >= 0.7
                        else 'MODERATE' if len(nearby) >= 3 and quality_score >= 0.5
                        else 'WEAK'
                    ),
                    'interpretation': (
                        f"SUPORTE INSTITUCIONAL em ${nearby['price'].mean():,.2f}. "
                        f"{len(nearby)} toques com {quality_score*100:.0f}% de qualidade. "
                        f"Delta médio: {nearby['volume_delta'].mean():,.0f}. "
                        f"Defensores ativos nesta região."
                    )
                }
                support_zones.append(zone)
                used.update(nearby.index.tolist())
        
        return sorted(support_zones, key=lambda x: x['touches'], reverse=True)
    
    def detect_resistance_zones(self) -> list:
        """
        Identifica zonas de resistência institucional.
        
        Critérios:
        - Máximos com múltiplos toques + rejeição
        - Volume elevado nas rejeições
        - Delta negativo nos toques (venda defensiva)
        - Wicks superiores dominantes
        """
        zones = []
        
        highs = []
        for i in range(5, len(self.df) - 5):
            candle = self.df.iloc[i]
            local_highs = self.df.iloc[i-5:i+5]['high']
            
            if candle['high'] == local_highs.max():
                highs.append({
                    'index': i,
                    'price': candle['high'],
                    'datetime': self.df.index[i],
                    'volume': candle['volume'],
                    'volume_delta': candle['volume_delta'],
                    'upper_wick_ratio': candle['upper_wick_ratio']
                })
        
        if not highs:
            return []
        
        df_highs = pd.DataFrame(highs)
        price_range = self.df['close'].mean() * 0.005
        
        resistance_zones = []
        used = set()
        
        for i, row in df_highs.iterrows():
            if i in used:
                continue
            
            nearby = df_highs[
                (abs(df_highs['price'] - row['price']) <= price_range) &
                (~df_highs.index.isin(used))
            ]
            
            if len(nearby) >= settings.DEFENSE_ZONE_TOUCHES:
                good_rejections = nearby[
                    (nearby['upper_wick_ratio'] > 0.3) |
                    (nearby['volume_delta'] < 0)
                ]
                
                quality_score = len(good_rejections) / len(nearby)
                
                zone = {
                    'type': 'INSTITUTIONAL_RESISTANCE',
                    'price_low': nearby['price'].max() - price_range,
                    'price_high': nearby['price'].max(),
                    'price_center': nearby['price'].mean(),
                    'touches': len(nearby),
                    'quality_score': round(quality_score, 2),
                    'avg_volume': nearby['volume'].mean(),
                    'avg_delta': nearby['volume_delta'].mean(),
                    'last_touch': nearby['datetime'].max(),
                    'strength': (
                        'STRONG' if len(nearby) >= 5 and quality_score >= 0.7
                        else 'MODERATE' if len(nearby) >= 3 and quality_score >= 0.5
                        else 'WEAK'
                    ),
                    'interpretation': (
                        f"RESISTÊNCIA INSTITUCIONAL em ${nearby['price'].mean():,.2f}. "
                        f"{len(nearby)} toques com {quality_score*100:.0f}% de qualidade. "
                        f"Delta médio: {nearby['volume_delta'].mean():,.0f}. "
                        f"Distribuidores ativos nesta região."
                    )
                }
                resistance_zones.append(zone)
                used.update(nearby.index.tolist())
        
        return sorted(resistance_zones, key=lambda x: x['touches'], reverse=True)
    
    def detect_accumulation_zones(self) -> list:
        """
        Identifica zonas de ACUMULAÇÃO INSTITUCIONAL.
        Preço lateral + volume elevado = grandes players acumulando.
        """
        zones = []
        window_size = 20
        
        for i in range(window_size, len(self.df)):
            window = self.df.iloc[i-window_size:i]
            
            price_range_pct = (
                (window['high'].max() - window['low'].min()) / 
                window['close'].mean() * 100
            )
            
            # Preço lateral (range < 3% do preço)
            is_ranging = price_range_pct < 3.0
            
            # Volume acima da média
            vol_above_avg = (
                window['volume'].mean() > 
                self.df['volume'].mean() * 1.2
            )
            
            # CVD relativamente plano (absorção bilateral)
            if 'cvd' in self.df.columns:
                cvd_range = abs(window['cvd'].max() - window['cvd'].min())
                cvd_flat = cvd_range < window['volume'].mean() * 5
            else:
                cvd_flat = True
            
            if is_ranging and vol_above_avg and cvd_flat:
                zone_high = window['high'].max()
                zone_low = window['low'].min()
                
                # Verifica se já não catalogamos zona similar
                already_exists = any(
                    abs(z['price_center'] - (zone_high + zone_low) / 2) < 
                    self.df['close'].mean() * 0.01
                    for z in zones
                )
                
                if not already_exists:
                    zone = {
                        'type': 'ACCUMULATION_ZONE',
                        'price_high': zone_high,
                        'price_low': zone_low,
                        'price_center': (zone_high + zone_low) / 2,
                        'price_range_pct': round(price_range_pct, 2),
                        'period_start': window.index[0],
                        'period_end': window.index[-1],
                        'avg_volume': window['volume'].mean(),
                        'avg_delta': window['volume_delta'].mean(),
                        'interpretation': (
                            f"ZONA DE ACUMULAÇÃO entre "
                            f"${zone_low:,.2f} - ${zone_high:,.2f}. "
                            f"Range de {price_range_pct:.1f}% com volume elevado. "
                            f"Institucional operando nesta faixa."
                        )
                    }
                    zones.append(zone)
        
        return zones

    def get_current_price_context(self) -> dict:
        """Contextualiza o preco atual contra suportes, resistencias e book."""
        current_price = float(self.df['close'].iloc[-1])
        supports = self.detect_support_zones()
        resistances = self.detect_resistance_zones()

        supports_below = [
            zone for zone in supports
            if float(zone['price_center']) <= current_price
        ]
        resistances_above = [
            zone for zone in resistances
            if float(zone['price_center']) >= current_price
        ]

        nearest_support = (
            max(supports_below, key=lambda zone: zone['price_center'])
            if supports_below else None
        )
        nearest_resistance = (
            min(resistances_above, key=lambda zone: zone['price_center'])
            if resistances_above else None
        )

        distance_to_support_pct = None
        distance_to_resistance_pct = None
        risk_reward = None

        if nearest_support:
            distance_to_support_pct = round(
                (current_price - nearest_support['price_center']) / current_price * 100,
                2
            )
        if nearest_resistance:
            distance_to_resistance_pct = round(
                (nearest_resistance['price_center'] - current_price) / current_price * 100,
                2
            )

        if distance_to_support_pct is not None and distance_to_resistance_pct is not None:
            risk = max(distance_to_support_pct, 0.01)
            reward = max(distance_to_resistance_pct, 0)
            risk_reward = round(reward / risk, 2)

        if nearest_support and nearest_resistance:
            position_context = 'BETWEEN_DEFENSE_ZONES'
        elif nearest_support:
            position_context = 'ABOVE_SUPPORT'
        elif nearest_resistance:
            position_context = 'BELOW_RESISTANCE'
        else:
            position_context = 'NO_NEARBY_DEFENSE_ZONE'

        book_context = {}
        if self.order_book:
            book_context = {
                'best_bid': self.order_book.get('best_bid'),
                'best_ask': self.order_book.get('best_ask'),
                'spread': self.order_book.get('spread'),
                'bid_ask_ratio': self.order_book.get('bid_ask_ratio')
            }

        return {
            'current_price': current_price,
            'position_context': position_context,
            'nearest_support': nearest_support,
            'nearest_resistance': nearest_resistance,
            'distance_to_support_pct': distance_to_support_pct,
            'distance_to_resistance_pct': distance_to_resistance_pct,
            'risk_reward': risk_reward,
            'book_context': book_context
        }
    
    def get_summary(self) -> dict:
        """Resumo completo das zonas de defesa."""
        supports = self.detect_support_zones()
        resistances = self.detect_resistance_zones()
        accumulations = self.detect_accumulation_zones()
        context = self.get_current_price_context()
        
        logger.info(
            "Defense zones - Supports: %s | Resistances: %s | Accumulations: %s | Position: %s",
            len(supports),
            len(resistances),
            len(accumulations),
            context["position_context"],
        )
        
        return {
            'support_zones': supports[:5],
            'resistance_zones': resistances[:5],
            'accumulation_zones': accumulations[-3:],
            'current_context': context,
            'total_supports': len(supports),
            'total_resistances': len(resistances)
        }
