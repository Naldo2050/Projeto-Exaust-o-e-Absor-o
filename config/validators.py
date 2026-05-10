import os

from config.settings import settings
from core.exceptions import ConfigValidationError
from utils.logger import setup_logger

logger = setup_logger("validators")

VALID_INTERVALS = {
    "1m", "3m", "5m", "15m", "30m",
    "1h", "2h", "4h", "6h", "8h", "12h",
    "1d", "3d", "1w", "1M",
}


def _has_ai_credentials() -> bool:
    if settings.AI_PROVIDER == "openai":
        return bool(settings.OPENAI_API_KEY)
    if settings.AI_PROVIDER == "groq":
        return bool(settings.GROQ_API_KEY)
    return False


def validate_config(use_ai: bool = False) -> None:
    """
    Validate required settings before the system starts.

    Binance credentials are optional because market data endpoints are public.
    AI credentials are required only when use_ai=True.
    """
    errors = []

    binance_api_key = getattr(settings, "binance_api_key_clean", settings.BINANCE_API_KEY)
    binance_api_secret = getattr(settings, "binance_api_secret_clean", settings.BINANCE_API_SECRET)
    if not binance_api_key or not binance_api_secret:
        logger.info("BINANCE_API_KEY/SECRET not configured. Using public Binance endpoints.")

    if not settings.SYMBOL or not settings.SYMBOL.strip():
        errors.append("SYMBOL must be configured")
    elif " " in settings.SYMBOL:
        errors.append("SYMBOL must not contain spaces")

    if settings.INTERVAL not in VALID_INTERVALS:
        errors.append(f"INTERVAL must be one of {sorted(VALID_INTERVALS)}, got '{settings.INTERVAL}'")

    if settings.AI_PROVIDER not in {"openai", "groq"}:
        errors.append("AI_PROVIDER must be 'openai' or 'groq'")

    if getattr(settings, "AI_ENABLED", True) and not use_ai and not _has_ai_credentials():
        logger.warning(
            "AI_ENABLED=true but %s credentials are missing. Continuing without AI.",
            settings.AI_PROVIDER,
        )

    if use_ai:
        if not settings.AI_MODEL:
            errors.append("AI_MODEL must be configured when using AI")
        if settings.AI_PROVIDER == "openai":
            if not settings.OPENAI_API_KEY:
                errors.append("OPENAI_API_KEY is not configured. Use: python main.py noai")
        elif settings.AI_PROVIDER == "groq":
            if not settings.GROQ_API_KEY:
                errors.append("GROQ_API_KEY is not configured. Use: python main.py noai")

    if not (20 <= settings.LOOKBACK_CANDLES <= 1000):
        errors.append("LOOKBACK_CANDLES must be between 20 and 1000")

    if settings.MIN_ANALYSIS_CANDLES < 20:
        errors.append("MIN_ANALYSIS_CANDLES must be at least 20")

    if settings.CACHE_REFRESH_THRESHOLD <= 0:
        errors.append("CACHE_REFRESH_THRESHOLD must be greater than zero")

    if settings.LOOP_INTERVAL_MINUTES <= 0:
        errors.append("LOOP_INTERVAL_MINUTES must be greater than zero")

    if settings.ABSORPTION_VOLUME_MULTIPLIER <= 0:
        errors.append("ABSORPTION_VOLUME_MULTIPLIER must be positive")

    if getattr(settings, "ABSORPTION_VOLUME_ZSCORE_THRESHOLD", 2.5) <= 0:
        errors.append("ABSORPTION_VOLUME_ZSCORE_THRESHOLD must be positive")

    if not (0 < settings.ABSORPTION_BODY_RATIO <= 1):
        errors.append("ABSORPTION_BODY_RATIO must be between 0 and 1")

    if not (0 < settings.EXHAUSTION_CANDLE_RATIO <= 1):
        errors.append("EXHAUSTION_CANDLE_RATIO must be between 0 and 1")

    if not (0 < settings.NET_DELTA_CONTROL_THRESHOLD < 1):
        errors.append("NET_DELTA_CONTROL_THRESHOLD must be between 0 and 1")

    if settings.DELTA_DIVERGENCE_PRICE_THRESHOLD < 0:
        errors.append("DELTA_DIVERGENCE_PRICE_THRESHOLD must be non-negative")

    if not (0 <= settings.DELTA_DIVERGENCE_RATIO_THRESHOLD < 1):
        errors.append("DELTA_DIVERGENCE_RATIO_THRESHOLD must be between 0 and 1")

    if settings.LIQUIDITY_SWEEP_LOOKBACK < 2:
        errors.append("LIQUIDITY_SWEEP_LOOKBACK must be at least 2")

    if settings.LIQUIDITY_SWEEP_VOLUME_RATIO <= 0:
        errors.append("LIQUIDITY_SWEEP_VOLUME_RATIO must be positive")

    if settings.LIQUIDITY_SWEEP_MAX_DISTANCE_PCT <= 0:
        errors.append("LIQUIDITY_SWEEP_MAX_DISTANCE_PCT must be positive")

    if not (0 <= settings.OFI_BIAS_THRESHOLD < 10):
        errors.append("OFI_BIAS_THRESHOLD must be between 0 and 10")

    if settings.ZONE_MATCH_TOLERANCE_PCT <= 0:
        errors.append("ZONE_MATCH_TOLERANCE_PCT must be positive")

    if settings.ZONE_MATCH_MIN_TOLERANCE_PCT < 0:
        errors.append("ZONE_MATCH_MIN_TOLERANCE_PCT must be non-negative")

    if settings.ZONE_MEMORY_MAX_AGE_DAYS <= 0:
        errors.append("ZONE_MEMORY_MAX_AGE_DAYS must be positive")

    os.makedirs(settings.OUTPUT_DIR, exist_ok=True)
    if not os.access(settings.OUTPUT_DIR, os.W_OK):
        errors.append(f"OUTPUT_DIR '{settings.OUTPUT_DIR}' is not writable")

    if errors:
        for error in errors:
            logger.error(error)
        raise ConfigValidationError("; ".join(errors))

    logger.info("Configuration validated")
