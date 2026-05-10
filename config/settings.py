import os
from typing import Optional

from dotenv import load_dotenv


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


def clean_optional_credential(value: str) -> Optional[str]:
    value = (value or "").strip()
    if not value or value.lower() in PLACEHOLDER_VALUES or value.lower().endswith("aqui"):
        return None
    return value


class Settings:
    def __init__(self):
        load_dotenv()

        # Binance
        self.BINANCE_API_KEY = os.getenv("BINANCE_API_KEY", "")
        self.BINANCE_API_SECRET = os.getenv("BINANCE_API_SECRET", "")

        # AI
        self.AI_PROVIDER = os.getenv("AI_PROVIDER", "openai").lower()
        self.OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
        self.GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
        self.AI_MODEL = os.getenv("AI_MODEL", "gpt-4o")
        self.AI_MAX_TOKENS = int(os.getenv("AI_MAX_TOKENS", "4000"))
        self.AI_ENABLED = os.getenv("AI_ENABLED", "true").lower() in {"1", "true", "yes", "on"}

        # Trading
        self.SYMBOL = os.getenv("SYMBOL", "BTCUSDT")
        self.INTERVAL = os.getenv("INTERVAL", "5m")
        self.LOOKBACK_CANDLES = int(os.getenv("LOOKBACK_CANDLES", "200"))
        self.LOOP_INTERVAL_MINUTES = int(os.getenv("LOOP_INTERVAL_MINUTES", "15"))
        self.CACHE_REFRESH_THRESHOLD = int(os.getenv("CACHE_REFRESH_THRESHOLD", "50"))
        self.MIN_ANALYSIS_CANDLES = int(os.getenv("MIN_ANALYSIS_CANDLES", "50"))

        # Institutional thresholds
        self.ABSORPTION_VOLUME_MULTIPLIER = float(os.getenv("ABSORPTION_VOLUME_MULTIPLIER", "2.5"))
        self.ABSORPTION_VOLUME_ZSCORE_THRESHOLD = float(
            os.getenv("ABSORPTION_VOLUME_ZSCORE_THRESHOLD", "2.5")
        )
        self.ABSORPTION_BODY_RATIO = float(os.getenv("ABSORPTION_BODY_RATIO", "0.25"))
        self.EXHAUSTION_CANDLE_RATIO = float(os.getenv("EXHAUSTION_CANDLE_RATIO", "0.25"))
        self.DEFENSE_ZONE_TOUCHES = int(os.getenv("DEFENSE_ZONE_TOUCHES", "3"))
        self.INSTITUTIONAL_VOLUME_PERCENTILE = int(os.getenv("INSTITUTIONAL_VOLUME_PERCENTILE", "85"))

        # Analysis
        self.CVD_PERIOD = int(os.getenv("CVD_PERIOD", "20"))
        self.IMBALANCE_THRESHOLD = float(os.getenv("IMBALANCE_THRESHOLD", "0.65"))
        self.NET_DELTA_CONTROL_THRESHOLD = float(os.getenv("NET_DELTA_CONTROL_THRESHOLD", "0.08"))
        self.DELTA_DIVERGENCE_PRICE_THRESHOLD = float(os.getenv("DELTA_DIVERGENCE_PRICE_THRESHOLD", "0.05"))
        self.DELTA_DIVERGENCE_RATIO_THRESHOLD = float(os.getenv("DELTA_DIVERGENCE_RATIO_THRESHOLD", "0.05"))
        self.LIQUIDITY_SWEEP_LOOKBACK = int(os.getenv("LIQUIDITY_SWEEP_LOOKBACK", "20"))
        self.LIQUIDITY_SWEEP_VOLUME_RATIO = float(os.getenv("LIQUIDITY_SWEEP_VOLUME_RATIO", "1.5"))
        self.LIQUIDITY_SWEEP_MAX_DISTANCE_PCT = float(os.getenv("LIQUIDITY_SWEEP_MAX_DISTANCE_PCT", "1.0"))
        self.OFI_BIAS_THRESHOLD = float(os.getenv("OFI_BIAS_THRESHOLD", "0.20"))
        self.ZONE_MATCH_TOLERANCE_PCT = float(os.getenv("ZONE_MATCH_TOLERANCE_PCT", "0.002"))
        self.ZONE_MATCH_MIN_TOLERANCE_PCT = float(os.getenv("ZONE_MATCH_MIN_TOLERANCE_PCT", "0.0005"))
        self.ZONE_MEMORY_MAX_AGE_DAYS = int(os.getenv("ZONE_MEMORY_MAX_AGE_DAYS", "45"))

        # Outputs
        self.OUTPUT_DIR = "output"
        self.REPORT_FILE = "institutional_report.json"
        self.ANALYSIS_FILE = "ai_analysis.txt"

    def has_ai_credentials(self) -> bool:
        if self.AI_PROVIDER == "groq":
            return bool(self.GROQ_API_KEY)
        if self.AI_PROVIDER == "openai":
            return bool(self.OPENAI_API_KEY)
        return False

    @property
    def binance_api_key_clean(self) -> Optional[str]:
        return clean_optional_credential(self.BINANCE_API_KEY)

    @property
    def binance_api_secret_clean(self) -> Optional[str]:
        return clean_optional_credential(self.BINANCE_API_SECRET)


settings = Settings()
