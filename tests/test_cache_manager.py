from __future__ import annotations

from datetime import datetime

import pandas as pd

from tests.conftest import _make_candles


def _fresh_candles(n: int = 200) -> pd.DataFrame:
    df = _make_candles(n=n)
    df.index = pd.date_range(
        end=datetime.now().replace(microsecond=0),
        periods=n,
        freq="5min",
    )
    return df


def _make_cache(tmp_path, monkeypatch):
    import data.cache_manager as module

    cache_dir = tmp_path / "cache"
    cache_dir.mkdir(exist_ok=True)
    monkeypatch.setattr(module, "CACHE_DIR", str(cache_dir))
    return module.DataCache("BTCUSDT", "5m")


class TestDataCache:
    def test_get_missing_count_without_cache_returns_desired_count(self, tmp_path, monkeypatch):
        cache = _make_cache(tmp_path, monkeypatch)
        assert cache.get_missing_count(200) == 200

    def test_save_then_load_round_trip(self, tmp_path, monkeypatch):
        cache = _make_cache(tmp_path, monkeypatch)
        candles = _fresh_candles(80)

        cache.save(candles)
        loaded = cache.load()

        assert loaded is not None
        assert len(loaded) == 80
        assert loaded.index.is_monotonic_increasing

    def test_get_missing_count_with_sufficient_cache_returns_refresh_size(
        self, tmp_path, monkeypatch
    ):
        cache = _make_cache(tmp_path, monkeypatch)
        cache.save(_fresh_candles(200))

        assert cache.get_missing_count(200) == 25

    def test_merge_removes_duplicate_timestamps(self, tmp_path, monkeypatch):
        cache = _make_cache(tmp_path, monkeypatch)
        candles = _fresh_candles(160)
        cache.save(candles.iloc[:150])

        merged = cache.merge(candles.iloc[100:])

        assert merged.index.is_unique
        assert len(merged) == 160

    def test_merge_preserves_time_order(self, tmp_path, monkeypatch):
        cache = _make_cache(tmp_path, monkeypatch)
        candles = _fresh_candles(160)
        cache.save(candles.iloc[:100])

        merged = cache.merge(candles.iloc[80:])

        assert merged.index.is_monotonic_increasing

    def test_expired_cache_is_ignored(self, tmp_path, monkeypatch):
        cache = _make_cache(tmp_path, monkeypatch)
        old = _make_candles(n=30)
        old.index = pd.date_range("2024-01-01", periods=30, freq="5min")
        cache.save(old)

        assert cache.load() is None
