import pandas as pd
import numpy as np
from config.settings import settings

class DataProcessor:
    """
    Processa dados brutos para cálculos
    de métricas institucionais.
    """
    
    @staticmethod
    def add_volume_metrics(df: pd.DataFrame) -> pd.DataFrame:
        """Adiciona métricas de volume avançadas."""
        df = df.copy()

        required = {'volume', 'volume_delta'}
        missing = required - set(df.columns)
        if missing:
            raise ValueError(f"DataFrame sem colunas obrigatórias: {sorted(missing)}")
        
        # Volume médio e desvio
        df['vol_ma'] = df['volume'].rolling(20, min_periods=5).mean()
        df['vol_std'] = df['volume'].rolling(20, min_periods=5).std(ddof=0)
        safe_vol_std = df['vol_std'].replace(0, np.nan)
        df['vol_zscore'] = (
            (df['volume'] - df['vol_ma']) / safe_vol_std
        ).replace([np.inf, -np.inf], np.nan).fillna(0.0)
        df['vol_percentile'] = df['volume'].rank(pct=True) * 100
        
        # Cumulative Volume Delta (CVD)
        df['cvd'] = df['volume_delta'].cumsum()
        df['cvd_ma'] = df['cvd'].rolling(settings.CVD_PERIOD, min_periods=5).mean()
        df['cvd_divergence'] = (df['cvd'] - df['cvd_ma']).fillna(0.0)
        
        # Volume por candle classification
        df['vol_category'] = pd.cut(
            df['vol_percentile'],
            bins=[-np.inf, 50, 75, 90, np.inf],
            labels=['normal', 'elevated', 'high', 'institutional']
        )
        
        return df
    
    @staticmethod
    def add_price_metrics(df: pd.DataFrame) -> pd.DataFrame:
        """Adiciona métricas de preço e estrutura de candles."""
        df = df.copy()

        required = {'open', 'high', 'low', 'close'}
        missing = required - set(df.columns)
        if missing:
            raise ValueError(f"DataFrame sem colunas obrigatórias: {sorted(missing)}")
        
        # Estrutura do candle
        df['range'] = df['high'] - df['low']
        df['body'] = abs(df['close'] - df['open'])
        safe_range = df['range'].replace(0, np.nan)
        df['body_ratio'] = (
            df['body'] / safe_range
        ).replace([np.inf, -np.inf], np.nan).fillna(0.0)
        df['upper_wick'] = df['high'] - df[['open', 'close']].max(axis=1)
        df['lower_wick'] = df[['open', 'close']].min(axis=1) - df['low']
        df['upper_wick_ratio'] = (
            df['upper_wick'] / safe_range
        ).replace([np.inf, -np.inf], np.nan).fillna(0.0)
        df['lower_wick_ratio'] = (
            df['lower_wick'] / safe_range
        ).replace([np.inf, -np.inf], np.nan).fillna(0.0)
        df['close_position'] = (
            (df['close'] - df['low']) / safe_range
        ).replace([np.inf, -np.inf], np.nan).fillna(0.5)
        
        # Direção
        df['is_bullish'] = df['close'] > df['open']
        
        # ATR para contexto de volatilidade
        tr = pd.concat([
            df['high'] - df['low'],
            abs(df['high'] - df['close'].shift(1)),
            abs(df['low'] - df['close'].shift(1))
        ], axis=1).max(axis=1)
        df['atr'] = tr.rolling(14, min_periods=5).mean()
        df['atr_percentile'] = df['atr'].rank(pct=True) * 100
        df['range_atr_ratio'] = (
            df['range'] / df['atr'].replace(0, np.nan)
        ).replace([np.inf, -np.inf], np.nan).fillna(0.0)
        
        # Médias móveis para contexto
        df['ema_21'] = df['close'].ewm(span=21).mean()
        df['ema_50'] = df['close'].ewm(span=50).mean()
        df['ema_200'] = df['close'].ewm(span=200).mean()
        
        return df
    
    @staticmethod
    def calculate_price_levels(df: pd.DataFrame) -> dict:
        """
        Calcula níveis de preço importantes
        baseado em volume e estrutura.
        """
        # Point of Control (POC) - preço com maior volume
        price_bins = pd.cut(df['close'], bins=50)
        volume_by_price = df.groupby(price_bins, observed=True)['volume'].sum()
        poc_interval = volume_by_price.idxmax()
        poc = poc_interval.mid if poc_interval else df['close'].mean()
        
        # Value Area (70% do volume)
        total_vol = volume_by_price.sum()
        target_vol = total_vol * 0.70
        sorted_vol = volume_by_price.sort_values(ascending=False)
        cumulative = 0
        value_area_prices = []
        
        for interval, vol in sorted_vol.items():
            cumulative += vol
            value_area_prices.append(interval.mid)
            if cumulative >= target_vol:
                break
        
        vah = max(value_area_prices) if value_area_prices else df['high'].max()
        val = min(value_area_prices) if value_area_prices else df['low'].min()
        
        return {
            'poc': poc,
            'value_area_high': vah,
            'value_area_low': val,
            'session_high': df['high'].max(),
            'session_low': df['low'].min(),
            'current_price': df['close'].iloc[-1]
        }
    
    @staticmethod
    def validate_temporal_consistency(df: pd.DataFrame, interval: str) -> dict:
        """Detect gaps in the candle time series."""
        expected_map = {
            '1m': '1min',
            '3m': '3min',
            '5m': '5min',
            '15m': '15min',
            '30m': '30min',
            '1h': '1h',
            '2h': '2h',
            '4h': '4h',
            '6h': '6h',
            '8h': '8h',
            '12h': '12h',
            '1d': '1D',
        }
        freq = expected_map.get(interval, '5min')

        if len(df) < 2:
            return {
                'valid': True,
                'gap_count': 0,
                'max_gap_candles': 0,
            }

        expected_diff = pd.Timedelta(freq)
        actual_diffs = df.index.to_series().diff().dropna()
        gaps = actual_diffs[actual_diffs > expected_diff * 1.5]

        return {
            'valid': len(gaps) == 0,
            'gap_count': int(len(gaps)),
            'max_gap_candles': int(gaps.max() / expected_diff) if len(gaps) else 0,
        }

    @staticmethod  
    def process_order_book_levels(order_book: dict) -> dict:
        """
        Identifica paredes de ordens e clusters
        de liquidez no order book.
        """
        bids = order_book['bids'].copy()
        asks = order_book['asks'].copy()

        if bids.empty or asks.empty:
            return {
                'available': False,
                'reason': 'empty_order_book'
            }

        required = {'price', 'quantity', 'usd_value'}
        for side_name, side_df in {'bids': bids, 'asks': asks}.items():
            missing = required - set(side_df.columns)
            if missing:
                raise ValueError(f"Order book {side_name} sem colunas: {sorted(missing)}")

        bids = bids.sort_values('price', ascending=False)
        asks = asks.sort_values('price', ascending=True)

        best_bid = float(bids['price'].iloc[0])
        best_ask = float(asks['price'].iloc[0])
        best_bid_qty = float(bids['quantity'].iloc[0])
        best_ask_qty = float(asks['quantity'].iloc[0])

        mid_price = (best_bid + best_ask) / 2
        spread = best_ask - best_bid
        spread_pct = (spread / mid_price) * 100 if mid_price > 0 else 0.0

        top_bid_value = float(bids.head(10)['usd_value'].sum())
        top_ask_value = float(asks.head(10)['usd_value'].sum())
        top_total = top_bid_value + top_ask_value
        book_pressure_10 = (
            (top_bid_value - top_ask_value) / top_total
            if top_total > 0 else 0.0
        )

        microprice_den = best_bid_qty + best_ask_qty
        microprice = (
            ((best_ask * best_bid_qty) + (best_bid * best_ask_qty)) / microprice_den
            if microprice_den > 0 else mid_price
        )
        
        # Threshold para considerar muro institucional
        bid_threshold = bids['usd_value'].quantile(0.90)
        ask_threshold = asks['usd_value'].quantile(0.90)
        
        # Muros de compra (suporte de order book)
        bid_walls = bids[bids['usd_value'] >= bid_threshold].copy()
        bid_walls = bid_walls.sort_values('usd_value', ascending=False)
        
        # Muros de venda (resistência de order book)
        ask_walls = asks[asks['usd_value'] >= ask_threshold].copy()
        ask_walls = ask_walls.sort_values('usd_value', ascending=False)
        
        # Clusters de liquidez (agrupamento de ordens próximas)
        bid_clusters = bids.groupby(
            pd.cut(bids['price'], bins=20),
            observed=False
        )['usd_value'].sum()
        
        ask_clusters = asks.groupby(
            pd.cut(asks['price'], bins=20),
            observed=False
        )['usd_value'].sum()

        def serialize_clusters(clusters: pd.Series) -> list:
            output = []
            for interval, value in clusters.sort_values(ascending=False).head(5).items():
                output.append({
                    'price_low': float(interval.left),
                    'price_high': float(interval.right),
                    'price_mid': float(interval.mid),
                    'usd_value': float(value),
                })
            return output

        total_bid_value = float(order_book.get('total_bid_usd', bids['usd_value'].sum()))
        total_ask_value = float(order_book.get('total_ask_usd', asks['usd_value'].sum()))
        bid_ask_imbalance_total = (
            float(order_book.get('bid_ask_ratio'))
            if order_book.get('bid_ask_ratio') is not None
            else (total_bid_value / total_ask_value if total_ask_value > 0 else 0.0)
        )
        bid_ask_imbalance_10 = top_bid_value / top_ask_value if top_ask_value > 0 else 0.0
        
        return {
            'available': True,
            'best_bid': best_bid,
            'best_ask': best_ask,
            'mid_price': mid_price,
            'spread': spread,
            'spread_pct': spread_pct,
            'microprice': microprice,
            'book_pressure_10': book_pressure_10,
            'bid_ask_imbalance_total': bid_ask_imbalance_total,
            'bid_ask_imbalance_10': bid_ask_imbalance_10,
            'bid_walls': bid_walls.head(5).to_dict('records'),
            'ask_walls': ask_walls.head(5).to_dict('records'),
            'strongest_support': bid_walls['price'].iloc[0] if len(bid_walls) > 0 else None,
            'strongest_resistance': ask_walls['price'].iloc[0] if len(ask_walls) > 0 else None,
            'bid_ask_imbalance': bid_ask_imbalance_10,
            'bid_clusters': serialize_clusters(bid_clusters),
            'ask_clusters': serialize_clusters(ask_clusters),
        }
