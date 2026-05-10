from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from core.exceptions import BinanceAPIError
from data.binance_client import BinanceDataClient


class TestBinanceDataClient:
    def test_empty_klines_response_raises_clear_error(self):
        client = BinanceDataClient.__new__(BinanceDataClient)
        client.symbol = "BTCUSDT"
        client.client = MagicMock()
        client.client.get_klines.return_value = []

        with pytest.raises(BinanceAPIError, match="Empty klines response"):
            client.get_klines(interval="5m", limit=10)
