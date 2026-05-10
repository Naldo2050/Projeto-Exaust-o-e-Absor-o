from __future__ import annotations

import importlib
import sys

import pytest


ENV_KEYS = (
    "AI_PROVIDER",
    "OPENAI_API_KEY",
    "GROQ_API_KEY",
    "AI_MAX_TOKENS",
    "SYMBOL",
    "INTERVAL",
    "LOOKBACK_CANDLES",
    "LOOP_INTERVAL_MINUTES",
    "NET_DELTA_CONTROL_THRESHOLD",
)


@pytest.fixture(autouse=True)
def _restore_settings_module():
    original = sys.modules.get("config.settings")
    yield
    if original is not None:
        sys.modules["config.settings"] = original
        if "config" in sys.modules:
            setattr(sys.modules["config"], "settings", original)


def _load_settings(monkeypatch, **env):
    import dotenv

    monkeypatch.setattr(dotenv, "load_dotenv", lambda *args, **kwargs: False)
    for key in ENV_KEYS:
        monkeypatch.delenv(key, raising=False)
    for key, value in env.items():
        monkeypatch.setenv(key, str(value))

    sys.modules.pop("config.settings", None)
    if "config" in sys.modules and hasattr(sys.modules["config"], "settings"):
        delattr(sys.modules["config"], "settings")

    module = importlib.import_module("config.settings")
    return module.Settings


class TestSettingsDefaults:
    def test_default_symbol(self, monkeypatch):
        Settings = _load_settings(monkeypatch)
        assert Settings().SYMBOL == "BTCUSDT"

    def test_default_interval(self, monkeypatch):
        Settings = _load_settings(monkeypatch)
        assert Settings().INTERVAL == "5m"

    def test_default_numeric_values(self, monkeypatch):
        Settings = _load_settings(monkeypatch)
        settings = Settings()
        assert settings.LOOKBACK_CANDLES == 200
        assert settings.LOOP_INTERVAL_MINUTES == 15


class TestSettingsEnvOverrides:
    def test_symbol_from_env(self, monkeypatch):
        Settings = _load_settings(monkeypatch, SYMBOL="ETHUSDT")
        assert Settings().SYMBOL == "ETHUSDT"

    def test_integer_from_env(self, monkeypatch):
        Settings = _load_settings(monkeypatch, LOOKBACK_CANDLES="500")
        assert Settings().LOOKBACK_CANDLES == 500

    def test_float_from_env(self, monkeypatch):
        Settings = _load_settings(monkeypatch, NET_DELTA_CONTROL_THRESHOLD="0.12")
        assert Settings().NET_DELTA_CONTROL_THRESHOLD == pytest.approx(0.12)


class TestHasAiCredentials:
    def test_openai_with_key(self, monkeypatch):
        Settings = _load_settings(
            monkeypatch,
            AI_PROVIDER="openai",
            OPENAI_API_KEY="sk-test",
            GROQ_API_KEY="",
        )
        assert Settings().has_ai_credentials() is True

    def test_openai_without_key(self, monkeypatch):
        Settings = _load_settings(monkeypatch, AI_PROVIDER="openai", OPENAI_API_KEY="")
        assert Settings().has_ai_credentials() is False

    def test_groq_with_key(self, monkeypatch):
        Settings = _load_settings(
            monkeypatch,
            AI_PROVIDER="groq",
            GROQ_API_KEY="gsk-test",
            OPENAI_API_KEY="",
        )
        assert Settings().has_ai_credentials() is True

    def test_groq_without_key(self, monkeypatch):
        Settings = _load_settings(monkeypatch, AI_PROVIDER="groq", GROQ_API_KEY="")
        assert Settings().has_ai_credentials() is False

    def test_unknown_provider_returns_false(self, monkeypatch):
        Settings = _load_settings(monkeypatch, AI_PROVIDER="anthropic")
        assert Settings().has_ai_credentials() is False
