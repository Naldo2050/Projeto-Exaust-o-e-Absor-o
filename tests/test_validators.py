from __future__ import annotations

import pytest

from core.exceptions import ConfigValidationError
from tests.conftest import make_settings_stub


def _patch(monkeypatch: pytest.MonkeyPatch, **overrides) -> object:
    stub = make_settings_stub(**overrides)
    monkeypatch.setattr("config.validators.settings", stub)
    return stub


class TestValidateConfigHappyPath:
    def test_openai_with_key_passes(self, monkeypatch, tmp_path):
        _patch(
            monkeypatch,
            AI_PROVIDER="openai",
            OPENAI_API_KEY="sk-real",
            OUTPUT_DIR=str(tmp_path),
        )
        from config.validators import validate_config

        validate_config(use_ai=True)

    def test_groq_with_key_passes(self, monkeypatch, tmp_path):
        _patch(
            monkeypatch,
            AI_PROVIDER="groq",
            GROQ_API_KEY="gsk-real",
            OUTPUT_DIR=str(tmp_path),
        )
        from config.validators import validate_config

        validate_config(use_ai=True)

    def test_noai_mode_passes_without_any_key(self, monkeypatch, tmp_path):
        _patch(
            monkeypatch,
            AI_PROVIDER="openai",
            OPENAI_API_KEY="",
            GROQ_API_KEY="",
            OUTPUT_DIR=str(tmp_path),
        )
        from config.validators import validate_config

        validate_config(use_ai=False)

    def test_missing_binance_keys_does_not_raise(self, monkeypatch, tmp_path):
        _patch(
            monkeypatch,
            BINANCE_API_KEY="",
            BINANCE_API_SECRET="",
            OPENAI_API_KEY="sk-ok",
            OUTPUT_DIR=str(tmp_path),
        )
        from config.validators import validate_config

        validate_config(use_ai=True)

    @pytest.mark.parametrize("interval", ["1m", "5m", "15m", "1h", "4h", "1d"])
    def test_valid_interval_passes(self, monkeypatch, tmp_path, interval):
        _patch(
            monkeypatch,
            INTERVAL=interval,
            OPENAI_API_KEY="sk-ok",
            OUTPUT_DIR=str(tmp_path),
        )
        from config.validators import validate_config

        validate_config(use_ai=True)


class TestValidateConfigMissingAI:
    def test_openai_missing_key_raises(self, monkeypatch, tmp_path):
        _patch(
            monkeypatch,
            AI_PROVIDER="openai",
            OPENAI_API_KEY="",
            OUTPUT_DIR=str(tmp_path),
        )
        from config.validators import validate_config

        with pytest.raises(ConfigValidationError, match="OPENAI_API_KEY"):
            validate_config(use_ai=True)

    def test_groq_missing_key_raises(self, monkeypatch, tmp_path):
        _patch(
            monkeypatch,
            AI_PROVIDER="groq",
            GROQ_API_KEY="",
            OUTPUT_DIR=str(tmp_path),
        )
        from config.validators import validate_config

        with pytest.raises(ConfigValidationError, match="GROQ_API_KEY"):
            validate_config(use_ai=True)

    def test_error_message_hints_at_noai_flag(self, monkeypatch, tmp_path):
        _patch(
            monkeypatch,
            AI_PROVIDER="openai",
            OPENAI_API_KEY="",
            OUTPUT_DIR=str(tmp_path),
        )
        from config.validators import validate_config

        with pytest.raises(ConfigValidationError, match="noai"):
            validate_config(use_ai=True)


class TestValidateConfigInvalidProvider:
    @pytest.mark.parametrize("bad_provider", ["anthropic", "gemini", "", "OPENAI"])
    def test_invalid_ai_provider_raises(self, monkeypatch, tmp_path, bad_provider):
        _patch(monkeypatch, AI_PROVIDER=bad_provider, OUTPUT_DIR=str(tmp_path))
        from config.validators import validate_config

        with pytest.raises(ConfigValidationError, match="AI_PROVIDER"):
            validate_config(use_ai=False)


class TestValidateConfigLookback:
    @pytest.mark.parametrize("bad_value", [0, -1, -100])
    def test_zero_or_negative_lookback_raises(self, monkeypatch, tmp_path, bad_value):
        _patch(
            monkeypatch,
            LOOKBACK_CANDLES=bad_value,
            OPENAI_API_KEY="sk-ok",
            OUTPUT_DIR=str(tmp_path),
        )
        from config.validators import validate_config

        with pytest.raises(ConfigValidationError, match="LOOKBACK_CANDLES"):
            validate_config(use_ai=True)

    def test_positive_lookback_passes(self, monkeypatch, tmp_path):
        _patch(
            monkeypatch,
            LOOKBACK_CANDLES=50,
            OPENAI_API_KEY="sk-ok",
            OUTPUT_DIR=str(tmp_path),
        )
        from config.validators import validate_config

        validate_config(use_ai=True)


class TestValidateConfigErrorAggregation:
    def test_multiple_errors_reported_together(self, monkeypatch, tmp_path):
        _patch(
            monkeypatch,
            AI_PROVIDER="openai",
            OPENAI_API_KEY="",
            LOOKBACK_CANDLES=0,
            OUTPUT_DIR=str(tmp_path),
        )
        from config.validators import validate_config

        with pytest.raises(ConfigValidationError) as exc_info:
            validate_config(use_ai=True)

        message = str(exc_info.value)
        assert "OPENAI_API_KEY" in message
        assert "LOOKBACK_CANDLES" in message
