import os
from datetime import datetime, timedelta
from typing import Optional

import pandas as pd

from config.settings import settings
from utils.logger import setup_logger

logger = setup_logger("cache")

CACHE_DIR = os.path.join(settings.OUTPUT_DIR, "cache")
os.makedirs(CACHE_DIR, exist_ok=True)


class DataCache:
    """Local candle cache to avoid downloading the full lookback every cycle."""

    def __init__(self, symbol: str, interval: str):
        self.symbol = symbol
        self.interval = interval
        self.filepath = os.path.join(CACHE_DIR, f"{symbol}_{interval}_cache.parquet")

    def load(self) -> Optional[pd.DataFrame]:
        if not os.path.exists(self.filepath):
            return None

        try:
            df = pd.read_parquet(self.filepath)
            if df.empty:
                return None

            last_time = pd.to_datetime(df.index[-1]).to_pydatetime()
            if datetime.now() - last_time > timedelta(hours=2):
                logger.warning("Cache expired for %s %s", self.symbol, self.interval)
                return None

            logger.info("Cache loaded with %s candles", len(df))
            return df
        except Exception as exc:
            logger.warning("Could not load cache: %s", exc)
            return None

    def save(self, df: pd.DataFrame) -> None:
        df.to_parquet(self.filepath)
        logger.info("Cache saved with %s candles", len(df))

    def get_missing_count(self, desired_count: int = 200) -> int:
        cached = self.load()
        if cached is None:
            return desired_count

        have = len(cached)
        if have >= desired_count - 10:
            return 25

        return desired_count - have + 10

    def merge(self, new_data: pd.DataFrame) -> pd.DataFrame:
        cached = self.load()
        if cached is None:
            self.save(new_data)
            return new_data

        combined = pd.concat([cached, new_data])
        combined = combined[~combined.index.duplicated(keep="last")]
        combined = combined.sort_index()

        if len(combined) > 500:
            combined = combined.iloc[-500:]

        self.save(combined)
        return combined
