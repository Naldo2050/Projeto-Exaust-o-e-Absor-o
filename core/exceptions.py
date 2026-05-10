class InstitutionalAnalysisError(Exception):
    """Base error for the institutional analysis system."""


class ConfigValidationError(InstitutionalAnalysisError):
    """Required configuration is missing or invalid."""


class BinanceAPIError(InstitutionalAnalysisError):
    """Error while communicating with Binance."""


class DataProcessingError(InstitutionalAnalysisError):
    """Error while processing market data."""


class AIAnalysisError(InstitutionalAnalysisError):
    """Error while running AI analysis."""
