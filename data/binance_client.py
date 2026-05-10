import time

import pandas as pd
import requests
from binance.client import Client
from binance.exceptions import BinanceAPIException, BinanceRequestException
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from config.settings import settings
from core.exceptions import BinanceAPIError
from utils.logger import setup_logger

logger = setup_logger("binance")


PLACEHOLDER_VALUES = {
    "sua_chave_binance",
    "seu_secret_binance",
    "your_binance_api_key",
    "your_binance_secret_key",
    "cole_a_api_key_aqui",
    "cole_o_secret_aqui",
    "chave_aqui",
    "secret_aqui",
}


def _optional_credential(value: str) -> str | None:
    value = (value or "").strip()
    if not value or value.lower() in PLACEHOLDER_VALUES or value.lower().endswith("aqui"):
        return None
    return value


class BinanceDataClient:
    """
    Client for Binance REST data collection with retry, timeout and logging.
    """

    def __init__(self):
        session = requests.Session()
        retry_strategy = Retry(
            total=3,
            backoff_factor=1,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["HEAD", "GET", "OPTIONS"],
            respect_retry_after_header=True,
        )
        adapter = HTTPAdapter(max_retries=retry_strategy)
        session.mount("https://", adapter)
        session.mount("http://", adapter)

        api_key = _optional_credential(settings.BINANCE_API_KEY)
        api_secret = _optional_credential(settings.BINANCE_API_SECRET)

        self.client = Client(
            api_key=api_key,
            api_secret=api_secret,
            requests_params={"timeout": 10},
        )
        session.headers.update(self.client.session.headers)
        self.client.session = session
        self.symbol = settings.SYMBOL
        auth_mode = "with API key" if api_key and api_secret else "public endpoints"
        logger.info("Connected to Binance - %s (%s)", self.symbol, auth_mode)

    def _handle_binance_error(self, action: str, exc: Exception) -> BinanceAPIError:
        if isinstance(exc, BinanceAPIException):
            return BinanceAPIError(f"{action} failed: Binance API error {exc.status_code} - {exc.message}")
        if isinstance(exc, BinanceRequestException):
            return BinanceAPIError(f"{action} failed: Binance request error - {exc.message}")
        return BinanceAPIError(f"{action} failed: {exc}")

    def get_klines(self, interval: str = None, limit: int = None) -> pd.DataFrame:
        """
        Collect OHLCV candles with taker volume data.
        """
        interval = interval or settings.INTERVAL
        limit = limit or settings.LOOKBACK_CANDLES

        logger.info("Collecting %s candles - %s", limit, interval)

        try:
            raw = self.client.get_klines(
                symbol=self.symbol,
                interval=interval,
                limit=limit,
            )
        except Exception as exc:
            error = self._handle_binance_error("Kline collection", exc)
            logger.error(error)
            raise error from exc

        try:
            df = pd.DataFrame(
                raw,
                columns=[
                    "open_time",
                    "open",
                    "high",
                    "low",
                    "close",
                    "volume",
                    "close_time",
                    "quote_volume",
                    "trades",
                    "taker_buy_base",
                    "taker_buy_quote",
                    "ignore",
                ],
            )

            numeric_cols = [
                "open",
                "high",
                "low",
                "close",
                "volume",
                "quote_volume",
                "taker_buy_base",
                "taker_buy_quote",
            ]
            df[numeric_cols] = df[numeric_cols].astype(float)
            df["trades"] = df["trades"].astype(int)

            df["datetime"] = pd.to_datetime(df["open_time"], unit="ms")
            df = df.set_index("datetime")

            df["taker_sell_base"] = df["volume"] - df["taker_buy_base"]
            df["volume_delta"] = df["taker_buy_base"] - df["taker_sell_base"]
            df["buy_ratio"] = df["taker_buy_base"] / df["volume"].replace(0, pd.NA)
        except Exception as exc:
            error = BinanceAPIError(f"Kline processing failed: {exc}")
            logger.error(error)
            raise error from exc

        logger.info("%s candles collected successfully", len(df))
        return df

    def get_multiple_timeframes(self) -> dict:
        """
        Collect multiple timeframes for institutional confluence.
        """
        timeframes = {
            "1h": ("1h", 100),
            "15m": ("15m", 150),
            "5m": ("5m", 200),
        }

        data = {}
        for name, (interval, limit) in timeframes.items():
            data[name] = self.get_klines(interval, limit)
            time.sleep(0.5)

        logger.info("Multiple timeframes loaded")
        return data

    def get_order_book(self, depth: int = 50) -> dict:
        """
        Collect order book data for liquidity walls and defense zones.
        """
        logger.info("Collecting order book - depth=%s", depth)

        try:
            ob = self.client.get_order_book(symbol=self.symbol, limit=depth)
        except Exception as exc:
            error = self._handle_binance_error("Order book collection", exc)
            logger.error(error)
            raise error from exc

        try:
            if not ob.get("bids") or not ob.get("asks"):
                raise BinanceAPIError("Order book returned empty bids or asks")

            bids = pd.DataFrame(ob["bids"], columns=["price", "quantity"], dtype=float)
            asks = pd.DataFrame(ob["asks"], columns=["price", "quantity"], dtype=float)

            if bids.empty or asks.empty:
                raise BinanceAPIError("Order book processing resulted in empty DataFrames")

            bids["usd_value"] = bids["price"] * bids["quantity"]
            asks["usd_value"] = asks["price"] * asks["quantity"]

            total_bid_usd = bids["usd_value"].sum()
            total_ask_usd = asks["usd_value"].sum()
            bid_ask_ratio = total_bid_usd / total_ask_usd if total_ask_usd else 0

            result = {
                "bids": bids,
                "asks": asks,
                "best_bid": bids["price"].max(),
                "best_ask": asks["price"].min(),
                "spread": asks["price"].min() - bids["price"].max(),
                "total_bid_usd": total_bid_usd,
                "total_ask_usd": total_ask_usd,
                "bid_ask_ratio": bid_ask_ratio,
            }
        except Exception as exc:
            error = BinanceAPIError(f"Order book processing failed: {exc}")
            logger.error(error)
            raise error from exc

        logger.info(
            "Order book loaded - bid=$%.2f ask=$%.2f ratio=%.2f",
            result["best_bid"],
            result["best_ask"],
            result["bid_ask_ratio"],
        )
        return result

    def get_recent_trades(self, limit: int = 500) -> pd.DataFrame:
        """
        Collect recent trades for flow and aggression analysis.
        """
        try:
            trades = self.client.get_recent_trades(symbol=self.symbol, limit=limit)
        except Exception as exc:
            error = self._handle_binance_error("Recent trades collection", exc)
            logger.error(error)
            raise error from exc

        try:
            df = pd.DataFrame(trades)
            df["price"] = df["price"].astype(float)
            df["qty"] = df["qty"].astype(float)
            df["quoteQty"] = df["quoteQty"].astype(float)
            df["time"] = pd.to_datetime(df["time"], unit="ms")
            df["side"] = df["isBuyerMaker"].apply(lambda value: "SELL" if value else "BUY")
            df["usd_value"] = df["price"] * df["qty"]
        except Exception as exc:
            error = BinanceAPIError(f"Recent trades processing failed: {exc}")
            logger.error(error)
            raise error from exc

        return df

    def get_ticker_24h(self) -> dict:
        """Collect 24h market ticker data."""
        try:
            ticker = self.client.get_ticker(symbol=self.symbol)
        except Exception as exc:
            error = self._handle_binance_error("Ticker collection", exc)
            logger.error(error)
            raise error from exc

        return {
            "price": float(ticker["lastPrice"]),
            "change_pct": float(ticker["priceChangePercent"]),
            "high_24h": float(ticker["highPrice"]),
            "low_24h": float(ticker["lowPrice"]),
            "volume_24h": float(ticker["volume"]),
            "quote_volume_24h": float(ticker["quoteVolume"]),
            "trades_24h": int(ticker["count"]),
        }
