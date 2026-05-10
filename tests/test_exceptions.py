from __future__ import annotations

import pytest

from core.exceptions import (
    AIAnalysisError,
    BinanceAPIError,
    ConfigValidationError,
    DataProcessingError,
    InstitutionalAnalysisError,
)


class TestExceptionHierarchy:
    def test_custom_errors_share_base_class(self):
        for exc_type in (
            ConfigValidationError,
            BinanceAPIError,
            DataProcessingError,
            AIAnalysisError,
        ):
            assert issubclass(exc_type, InstitutionalAnalysisError)

    def test_base_error_is_exception(self):
        assert issubclass(InstitutionalAnalysisError, Exception)


class TestExceptionMessages:
    def test_message_is_preserved(self):
        exc = ConfigValidationError("bad config")
        assert str(exc) == "bad config"

    def test_specific_error_can_be_caught_as_base(self):
        with pytest.raises(InstitutionalAnalysisError):
            raise BinanceAPIError("rate limited")

    def test_specific_error_can_be_caught_directly(self):
        with pytest.raises(DataProcessingError, match="bad candles"):
            raise DataProcessingError("bad candles")
