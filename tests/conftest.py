from __future__ import annotations

from datetime import datetime, timezone

import numpy as np
import pandas as pd
import pytest


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for key in (
        "OPENAI_API_KEY",
        "GROQ_API_KEY",
        "BINANCE_API_KEY",
        "BINANCE_API_SECRET",
    ):
        monkeypatch.setenv(key, "")


def make_settings_stub(**overrides) -> object:
    class _Stub:
        BINANCE_API_KEY = ""
        BINANCE_API_SECRET = ""

        AI_PROVIDER = "openai"
        OPENAI_API_KEY = "sk-test"
        GROQ_API_KEY = ""
        AI_MODEL = "gpt-4o"
        AI_MAX_TOKENS = 4000
        AI_ENABLED = True

        SYMBOL = "BTCUSDT"
        INTERVAL = "5m"
        LOOKBACK_CANDLES = 200
        LOOP_INTERVAL_MINUTES = 15
        CACHE_REFRESH_THRESHOLD = 50
        MIN_ANALYSIS_CANDLES = 50

        ABSORPTION_VOLUME_MULTIPLIER = 2.5
        ABSORPTION_VOLUME_ZSCORE_THRESHOLD = 2.5
        ABSORPTION_BODY_RATIO = 0.25
        EXHAUSTION_CANDLE_RATIO = 0.25
        DEFENSE_ZONE_TOUCHES = 3
        INSTITUTIONAL_VOLUME_PERCENTILE = 85
        CVD_PERIOD = 20
        IMBALANCE_THRESHOLD = 0.65
        NET_DELTA_CONTROL_THRESHOLD = 0.08
        DELTA_DIVERGENCE_PRICE_THRESHOLD = 0.05
        DELTA_DIVERGENCE_RATIO_THRESHOLD = 0.05
        LIQUIDITY_SWEEP_LOOKBACK = 20
        LIQUIDITY_SWEEP_VOLUME_RATIO = 1.5
        LIQUIDITY_SWEEP_MAX_DISTANCE_PCT = 1.0
        OFI_BIAS_THRESHOLD = 0.20
        ZONE_MATCH_TOLERANCE_PCT = 0.002
        ZONE_MATCH_MIN_TOLERANCE_PCT = 0.0005
        ZONE_MEMORY_MAX_AGE_DAYS = 30

        OUTPUT_DIR = "output"
        REPORT_FILE = "institutional_report.json"
        ANALYSIS_FILE = "ai_analysis.txt"

    stub = _Stub()
    for key, value in overrides.items():
        setattr(stub, key, value)
    return stub


@pytest.fixture()
def settings_stub(tmp_path) -> object:
    return make_settings_stub(OUTPUT_DIR=str(tmp_path))


def _make_candles(
    n: int = 200,
    base_price: float = 100_000.0,
    seed: int = 42,
) -> pd.DataFrame:
    rng = np.random.default_rng(seed)

    closes = base_price + np.cumsum(rng.normal(0, 200, n))
    opens = np.roll(closes, 1)
    opens[0] = closes[0]

    highs = np.maximum(opens, closes) + rng.uniform(50, 300, n)
    lows = np.minimum(opens, closes) - rng.uniform(50, 300, n)

    volume = rng.uniform(5, 50, n)
    taker_buy = volume * rng.uniform(0.3, 0.7, n)
    taker_sell = volume - taker_buy

    idx = pd.date_range(
        start=datetime(2024, 1, 1, tzinfo=timezone.utc),
        periods=n,
        freq="5min",
    )

    return pd.DataFrame(
        {
            "open": opens,
            "high": highs,
            "low": lows,
            "close": closes,
            "volume": volume,
            "quote_volume": volume * closes,
            "taker_buy_base": taker_buy,
            "taker_buy_quote": taker_buy * closes,
            "taker_sell_base": taker_sell,
            "volume_delta": taker_buy - taker_sell,
            "buy_ratio": taker_buy / volume,
            "trades": rng.integers(100, 2000, n),
        },
        index=idx,
    )


def _apply_processor(df: pd.DataFrame) -> pd.DataFrame:
    from data.data_processor import DataProcessor

    df = DataProcessor.add_volume_metrics(df)
    df = DataProcessor.add_price_metrics(df)
    return df


@pytest.fixture(scope="session")
def base_candles() -> pd.DataFrame:
    return _make_candles(n=200)


@pytest.fixture(scope="session")
def processed_candles(base_candles: pd.DataFrame) -> pd.DataFrame:
    return _apply_processor(base_candles.copy())


@pytest.fixture()
def small_candles() -> pd.DataFrame:
    return _make_candles(n=10)


@pytest.fixture()
def processed_small(small_candles: pd.DataFrame) -> pd.DataFrame:
    return _apply_processor(small_candles.copy())


def _make_order_book(
    mid: float = 100_000.0,
    depth: int = 50,
    seed: int = 7,
) -> dict:
    rng = np.random.default_rng(seed)

    bid_prices = mid - rng.uniform(10, 500, depth)
    ask_prices = mid + rng.uniform(10, 500, depth)
    bid_qty = rng.uniform(0.01, 2.0, depth)
    ask_qty = rng.uniform(0.01, 2.0, depth)

    bids = pd.DataFrame({"price": bid_prices, "quantity": bid_qty})
    asks = pd.DataFrame({"price": ask_prices, "quantity": ask_qty})
    bids["usd_value"] = bids["price"] * bids["quantity"]
    asks["usd_value"] = asks["price"] * asks["quantity"]

    total_bid_usd = float(bids["usd_value"].sum())
    total_ask_usd = float(asks["usd_value"].sum())

    return {
        "bids": bids,
        "asks": asks,
        "best_bid": float(bids["price"].max()),
        "best_ask": float(asks["price"].min()),
        "spread": float(asks["price"].min() - bids["price"].max()),
        "total_bid_usd": total_bid_usd,
        "total_ask_usd": total_ask_usd,
        "bid_ask_ratio": total_bid_usd / total_ask_usd if total_ask_usd else 0.0,
    }


@pytest.fixture()
def order_book() -> dict:
    return _make_order_book()


@pytest.fixture()
def empty_order_book() -> dict:
    empty = pd.DataFrame(columns=["price", "quantity", "usd_value"])
    return {
        "bids": empty,
        "asks": empty,
        "best_bid": float("nan"),
        "best_ask": float("nan"),
        "spread": float("nan"),
        "total_bid_usd": 0.0,
        "total_ask_usd": 0.0,
        "bid_ask_ratio": 0.0,
    }


@pytest.fixture()
def zone_memory(tmp_path, monkeypatch: pytest.MonkeyPatch):
    stub = make_settings_stub(
        OUTPUT_DIR=str(tmp_path),
        ZONE_MATCH_TOLERANCE_PCT=0.002,
        ZONE_MATCH_MIN_TOLERANCE_PCT=0.0005,
        ZONE_MEMORY_MAX_AGE_DAYS=30,
        SYMBOL="BTCUSDT",
    )
    monkeypatch.setattr("data.zone_memory.settings", stub)

    from data.zone_memory import ZoneMemory

    return ZoneMemory("BTCUSDT")


@pytest.fixture()
def minimal_report(base_candles: pd.DataFrame) -> dict:
    price = float(base_candles["close"].iloc[-1])
    return {
        "metadata": {
            "symbol": "BTCUSDT",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "timeframe": "5m",
        },
        "market_overview": {
            "price": price,
            "change_pct": 1.5,
            "high_24h": price + 500,
            "low_24h": price - 500,
            "volume_24h": 12_000.0,
            "quote_volume_24h": price * 12_000,
            "trades_24h": 500_000,
        },
        "price_levels": {
            "poc": price,
            "value_area_high": price + 300,
            "value_area_low": price - 300,
            "session_high": price + 600,
            "session_low": price - 600,
            "current_price": price,
        },
        "absorption_analysis": {
            "total_buy_absorptions": 2,
            "total_sell_absorptions": 1,
            "recent_buy_absorptions": [],
            "recent_sell_absorptions": [],
            "absorption_zones": [],
            "dominant_side": "BUYERS",
            "last_absorption": None,
        },
        "exhaustion_analysis": {
            "upside_exhaustion": [],
            "downside_exhaustion": [],
            "volume_climax": [],
            "exhaustion_bias": "NEUTRAL",
            "last_exhaustion_signal": None,
        },
        "defense_zones": {
            "support_zones": [],
            "resistance_zones": [],
            "accumulation_zones": [],
            "total_supports": 0,
            "total_resistances": 0,
            "current_context": {},
        },
        "institutional_flow": {
            "delta_profile": {
                "cumulative_delta_20": 10.0,
                "net_delta_ratio": 0.12,
                "control": "BUYERS_IN_CONTROL",
                "buy_dominance_pct": 58.0,
                "delta_price_divergence": False,
            },
            "recent_aggressions": [],
            "institutional_sequences": [],
            "book_defense": {},
            "overall_bias": "BUYERS_IN_CONTROL",
            "last_aggression": None,
        },
        "liquidity_sweeps": {
            "total_sweeps": 0,
            "total_bullish_sweeps": 0,
            "total_bearish_sweeps": 0,
            "bullish_sweeps": [],
            "bearish_sweeps": [],
            "recent_sweeps": [],
            "sweep_bias": "NEUTRAL",
            "last_sweep": None,
        },
        "microstructure_analysis": {
            "available": False,
            "reason": "no_previous_snapshot",
        },
        "historical_zones": {
            "total_zones": 0,
            "active_retests": [],
            "nearby_zones": [],
            "memory_file": "output/zone_memory.json",
        },
    }
