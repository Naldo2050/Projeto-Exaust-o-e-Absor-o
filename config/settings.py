import os
from dotenv import load_dotenv

load_dotenv()

class Settings:
    # Binance
    BINANCE_API_KEY = os.getenv("BINANCE_API_KEY", "")
    BINANCE_API_SECRET = os.getenv("BINANCE_API_SECRET", "")
    
    # IA
    AI_PROVIDER = os.getenv("AI_PROVIDER", "openai").lower()
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
    GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
    AI_MODEL = os.getenv("AI_MODEL", "gpt-4o")
    AI_MAX_TOKENS = int(os.getenv("AI_MAX_TOKENS", "4000"))
    AI_ENABLED = os.getenv("AI_ENABLED", "true").lower() in {"1", "true", "yes", "on"}

    def has_ai_credentials(self) -> bool:
        if self.AI_PROVIDER == "groq":
            return bool(self.GROQ_API_KEY)
        if self.AI_PROVIDER == "openai":
            return bool(self.OPENAI_API_KEY)
        return False
    
    # Trading
    SYMBOL = os.getenv("SYMBOL", "BTCUSDT")
    INTERVAL = os.getenv("INTERVAL", "5m")
    LOOKBACK_CANDLES = int(os.getenv("LOOKBACK_CANDLES", "200"))
    LOOP_INTERVAL_MINUTES = int(os.getenv("LOOP_INTERVAL_MINUTES", "15"))
    CACHE_REFRESH_THRESHOLD = int(os.getenv("CACHE_REFRESH_THRESHOLD", "50"))
    MIN_ANALYSIS_CANDLES = int(os.getenv("MIN_ANALYSIS_CANDLES", "50"))
    
    # Thresholds Institucionais
    ABSORPTION_VOLUME_MULTIPLIER = 2.5   # Volume X vezes acima da média
    ABSORPTION_BODY_RATIO = float(os.getenv("ABSORPTION_BODY_RATIO", "0.25"))
    EXHAUSTION_CANDLE_RATIO = 0.25       # Corpo < 25% do range total
    DEFENSE_ZONE_TOUCHES = 3             # Mínimo de toques para zona de defesa
    INSTITUTIONAL_VOLUME_PERCENTILE = 85 # Percentil para considerar volume institucional
    
    # Análise
    CVD_PERIOD = 20          # Cumulative Volume Delta period
    IMBALANCE_THRESHOLD = 0.65  # 65% de dominância para considerar desequilíbrio
    NET_DELTA_CONTROL_THRESHOLD = float(os.getenv("NET_DELTA_CONTROL_THRESHOLD", "0.08"))
    DELTA_DIVERGENCE_PRICE_THRESHOLD = float(os.getenv("DELTA_DIVERGENCE_PRICE_THRESHOLD", "0.05"))
    DELTA_DIVERGENCE_RATIO_THRESHOLD = float(os.getenv("DELTA_DIVERGENCE_RATIO_THRESHOLD", "0.05"))
    LIQUIDITY_SWEEP_LOOKBACK = int(os.getenv("LIQUIDITY_SWEEP_LOOKBACK", "20"))
    LIQUIDITY_SWEEP_VOLUME_RATIO = float(os.getenv("LIQUIDITY_SWEEP_VOLUME_RATIO", "1.5"))
    LIQUIDITY_SWEEP_MAX_DISTANCE_PCT = float(os.getenv("LIQUIDITY_SWEEP_MAX_DISTANCE_PCT", "1.0"))
    OFI_BIAS_THRESHOLD = float(os.getenv("OFI_BIAS_THRESHOLD", "0.20"))
    ZONE_MATCH_TOLERANCE_PCT = float(os.getenv("ZONE_MATCH_TOLERANCE_PCT", "0.002"))
    ZONE_MATCH_MIN_TOLERANCE_PCT = float(os.getenv("ZONE_MATCH_MIN_TOLERANCE_PCT", "0.0005"))
    ZONE_MEMORY_MAX_AGE_DAYS = int(os.getenv("ZONE_MEMORY_MAX_AGE_DAYS", "45"))
    
    # Outputs
    OUTPUT_DIR = "output"
    REPORT_FILE = "institutional_report.json"
    ANALYSIS_FILE = "ai_analysis.txt"

settings = Settings()
