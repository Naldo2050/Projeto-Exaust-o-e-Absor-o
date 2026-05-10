"""
BTC institutional analysis system.

Focus: absorption, exhaustion, defense zones and institutional flow.
Data sources: Binance REST API and optional OpenAI analysis.
"""

import signal
import sys
import time
from datetime import datetime

from colorama import Fore, Style, init

from ai_analysis.ai_client import AIAnalysisClient
from analysis.absorption import AbsorptionAnalyzer
from analysis.defense_zones import DefenseZoneAnalyzer
from analysis.exhaustion import ExhaustionAnalyzer
from analysis.institutional_flow import InstitutionalFlowAnalyzer
from analysis.liquidity_sweep import LiquiditySweepAnalyzer
from analysis.microstructure import MicrostructureAnalyzer
from config.settings import settings
from config.validators import validate_config
from core.exceptions import ConfigValidationError, InstitutionalAnalysisError
from data.binance_client import BinanceDataClient
from data.cache_manager import DataCache
from data.data_processor import DataProcessor
from data.zone_memory import ZoneMemory
from reports.report_generator import ReportGenerator
from utils.logger import setup_logger

init(autoreset=True)
logger = setup_logger("main")

running = True
VALID_MODES = {"single", "noai", "loop"}


def signal_handler(sig, frame):
    global running
    logger.warning("Shutdown requested. Finishing current cycle...")
    running = False


signal.signal(signal.SIGINT, signal_handler)
if hasattr(signal, "SIGTERM"):
    signal.signal(signal.SIGTERM, signal_handler)


def run_analysis(use_ai: bool = True, binance: BinanceDataClient = None, cache: DataCache = None):
    """
    Execute one full institutional analysis cycle.
    """
    logger.info("Starting institutional analysis cycle")

    try:
        logger.info("Phase 1: Data collection")
        binance = binance or BinanceDataClient()
        cache = cache or DataCache(settings.SYMBOL, settings.INTERVAL)

        limit = cache.get_missing_count(settings.LOOKBACK_CANDLES)
        if limit < settings.CACHE_REFRESH_THRESHOLD:
            df_new = binance.get_klines(interval=settings.INTERVAL, limit=limit)
            df = cache.merge(df_new)
            df = df.iloc[-settings.LOOKBACK_CANDLES :].copy()
            logger.info("Data merged with cache. Analysis candles: %s", len(df))
        else:
            df = binance.get_klines(
                interval=settings.INTERVAL,
                limit=settings.LOOKBACK_CANDLES,
            )
            cache.save(df)

        if len(df) < settings.MIN_ANALYSIS_CANDLES:
            logger.warning(
                "Analysis has only %s candles. Some institutional signals may be unavailable.",
                len(df),
            )

        order_book = binance.get_order_book(depth=50)
        ticker = binance.get_ticker_24h()

        logger.info("Phase 2: Processing")
        processor = DataProcessor()
        temporal = processor.validate_temporal_consistency(df, settings.INTERVAL)
        if not temporal["valid"]:
            logger.warning(
                "Candle time series has %s gaps. Max gap: %s candles.",
                temporal["gap_count"],
                temporal["max_gap_candles"],
            )
        df = processor.add_volume_metrics(df)
        df = processor.add_price_metrics(df)
        price_levels = processor.calculate_price_levels(df)
        ob_levels = processor.process_order_book_levels(order_book)

        logger.info("Phase 3: Institutional analysis")
        absorption_summary = AbsorptionAnalyzer(df).get_summary()
        exhaustion_summary = ExhaustionAnalyzer(df).get_summary()
        defense_summary = DefenseZoneAnalyzer(df, order_book).get_summary()
        flow_summary = InstitutionalFlowAnalyzer(df).get_summary(order_book_levels=ob_levels)
        liquidity_sweep_summary = LiquiditySweepAnalyzer(df).get_summary()
        microstructure_summary = MicrostructureAnalyzer(order_book, ob_levels).get_summary()

        logger.info("Phase 4: Report compilation")
        report_generator = ReportGenerator()
        report = report_generator.compile_full_report(
            ticker=ticker,
            price_levels=price_levels,
            absorption_summary=absorption_summary,
            exhaustion_summary=exhaustion_summary,
            defense_summary=defense_summary,
            flow_summary=flow_summary,
            liquidity_sweep_summary=liquidity_sweep_summary,
            microstructure_summary=microstructure_summary,
            order_book=order_book,
        )

        zone_memory = ZoneMemory(settings.SYMBOL)
        historical_zones = zone_memory.update_from_report(report)
        report["historical_zones"] = historical_zones

        report_generator.save_json_report(report)

        ai_analysis = ""
        if use_ai and settings.has_ai_credentials():
            logger.info("Phase 5: AI analysis")
            ai_client = AIAnalysisClient()
            ai_analysis = ai_client.analyze_report(report)
            report_generator.save_ai_analysis(ai_analysis)
        else:
            ai_analysis = "AI analysis disabled."
            logger.info("AI disabled")

        report_generator.print_terminal_summary(report, ai_analysis)
        logger.info("Cycle completed successfully")

        return report, ai_analysis

    except InstitutionalAnalysisError:
        logger.exception("Controlled system error")
        raise
    except Exception as exc:
        logger.exception("Unexpected error: %s", exc)
        raise


def run_continuous(interval_minutes: int = None, use_ai: bool = True):
    """Run analysis continuously with graceful shutdown."""
    global running
    interval_minutes = interval_minutes or settings.LOOP_INTERVAL_MINUTES

    logger.info("Continuous mode started. Interval: %s min", interval_minutes)
    binance = BinanceDataClient()
    cache = DataCache(settings.SYMBOL, settings.INTERVAL)
    cycle = 1

    while running:
        print(f"\n{'=' * 60}")
        print(f"  CYCLE #{cycle} - {datetime.now().strftime('%H:%M:%S')}")
        print(f"{'=' * 60}")

        try:
            run_analysis(use_ai=use_ai, binance=binance, cache=cache)
        except Exception as exc:
            logger.error("Cycle #%s failed: %s", cycle, exc, exc_info=True)
            print(f"{Fore.RED}[ERROR] Cycle failed. Waiting for next one...{Style.RESET_ALL}")

        if not running:
            break

        cycle += 1
        wait_seconds = interval_minutes * 60
        print(
            f"\n{Fore.YELLOW}Next analysis in {interval_minutes} minutes. "
            f"Press CTRL+C to stop.{Style.RESET_ALL}"
        )

        for _ in range(wait_seconds):
            if not running:
                break
            time.sleep(1)

    logger.info("System closed gracefully")
    print(f"\n{Fore.GREEN}System closed. Logs saved in /logs{Style.RESET_ALL}")


def main() -> int:
    mode = sys.argv[1] if len(sys.argv) > 1 else "single"

    if mode not in VALID_MODES:
        logger.error("Invalid mode: %s. Use one of: %s", mode, ", ".join(sorted(VALID_MODES)))
        print(f"{Fore.RED}[ERROR] Invalid mode: '{mode}'. Use: {', '.join(sorted(VALID_MODES))}{Style.RESET_ALL}")
        return 1

    try:
        if mode == "noai":
            validate_config(use_ai=False)
            run_analysis(use_ai=False)
        elif mode == "loop":
            use_ai = settings.AI_ENABLED and settings.has_ai_credentials()
            validate_config(use_ai=use_ai)
            run_continuous(use_ai=use_ai)
        else:
            use_ai = settings.AI_ENABLED and settings.has_ai_credentials()
            validate_config(use_ai=use_ai)
            run_analysis(use_ai=use_ai)
    except ConfigValidationError as exc:
        logger.error("Configuration validation failed: %s", exc)
        return 1
    except KeyboardInterrupt:
        logger.warning("Interrupted by user")
        return 130
    except Exception as exc:
        logger.error("Execution failed: %s", exc, exc_info=True)
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
