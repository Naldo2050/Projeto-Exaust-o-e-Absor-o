from datetime import datetime, timezone
from typing import Optional

from config.settings import settings
from data.book_snapshot_memory import SCHEMA_VERSION, BookSnapshotMemory
from metrics.ofi import BestBook, calculate_ofi, normalize_ofi
from utils.logger import setup_logger

logger = setup_logger("microstructure")


class MicrostructureAnalyzer:
    """
    Analisa microestrutura leve comparando snapshots REST entre ciclos.

    Esta leitura prepara o caminho para WebSocket, mas ainda não substitui
    OFI calculado tick a tick.
    """

    def __init__(self, order_book: dict, order_book_levels: dict, symbol: str = None):
        self.order_book = order_book
        self.levels = order_book_levels or {}
        self.symbol = symbol or settings.SYMBOL
        self.memory = BookSnapshotMemory(self.symbol)

    def _current_snapshot(self) -> dict:
        bids = self.order_book.get("bids")
        asks = self.order_book.get("asks")

        if bids is None or asks is None or bids.empty or asks.empty:
            return {
                "available": False,
                "reason": "empty_order_book",
            }

        bids = bids.sort_values("price", ascending=False)
        asks = asks.sort_values("price", ascending=True)

        return {
            "available": True,
            "symbol": self.symbol,
            "schema_version": SCHEMA_VERSION,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "best_bid": float(bids["price"].iloc[0]),
            "best_bid_qty": float(bids["quantity"].iloc[0]),
            "best_ask": float(asks["price"].iloc[0]),
            "best_ask_qty": float(asks["quantity"].iloc[0]),
            "mid_price": self.levels.get("mid_price"),
            "microprice": self.levels.get("microprice"),
            "spread": self.levels.get("spread"),
            "spread_pct": self.levels.get("spread_pct"),
            "book_pressure_10": self.levels.get("book_pressure_10"),
            "bid_ask_imbalance": self.levels.get("bid_ask_imbalance"),
            "bid_ask_imbalance_10": self.levels.get("bid_ask_imbalance_10"),
            "bid_ask_imbalance_total": self.levels.get("bid_ask_imbalance_total"),
        }

    @staticmethod
    def _best_book(snapshot: dict) -> BestBook:
        return BestBook(
            bid_price=float(snapshot["best_bid"]),
            bid_qty=float(snapshot["best_bid_qty"]),
            ask_price=float(snapshot["best_ask"]),
            ask_qty=float(snapshot["best_ask_qty"]),
        )

    @staticmethod
    def _delta(curr: dict, prev: dict, key: str) -> Optional[float]:
        curr_value = curr.get(key)
        prev_value = prev.get(key)
        if curr_value is None or prev_value is None:
            return None
        return float(curr_value) - float(prev_value)

    @staticmethod
    def _classify(ofi_normalized: float, microprice_change: Optional[float]) -> str:
        threshold = settings.OFI_BIAS_THRESHOLD
        if ofi_normalized > threshold:
            return "BUY_PRESSURE"
        if ofi_normalized < -threshold:
            return "SELL_PRESSURE"

        if microprice_change is not None:
            if microprice_change > 0:
                return "MILD_BUY_PRESSURE"
            if microprice_change < 0:
                return "MILD_SELL_PRESSURE"

        return "NEUTRAL"

    def get_summary(self) -> dict:
        curr = self._current_snapshot()
        if not curr.get("available"):
            return curr

        prev = self.memory.load()
        self.memory.save(curr)

        if not prev or not prev.get("available"):
            summary = {
                "available": False,
                "reason": "no_previous_snapshot",
                "current_snapshot": curr,
                "interpretation": (
                    "Snapshot inicial de book salvo. OFI estará disponível no próximo ciclo."
                ),
            }
            logger.info("Microstructure OFI unavailable: initial snapshot")
            return summary

        required_snapshot = {"best_bid", "best_bid_qty", "best_ask", "best_ask_qty"}
        if required_snapshot - set(prev):
            summary = {
                "available": False,
                "reason": "previous_snapshot_incompatible",
                "current_snapshot": curr,
                "interpretation": (
                    "Snapshot anterior incompatível. Novo snapshot salvo para o próximo ciclo."
                ),
            }
            logger.info("Microstructure OFI unavailable: incompatible previous snapshot")
            return summary

        prev_book = self._best_book(prev)
        curr_book = self._best_book(curr)
        ofi = calculate_ofi(prev_book, curr_book)
        ofi_normalized = normalize_ofi(ofi, prev_book, curr_book)
        microprice_change = self._delta(curr, prev, "microprice")
        spread_change = self._delta(curr, prev, "spread")
        spread_pct_change = self._delta(curr, prev, "spread_pct")
        book_pressure_change = self._delta(curr, prev, "book_pressure_10")
        bid_ask_imbalance_change = self._delta(curr, prev, "bid_ask_imbalance")
        bid_ask_imbalance_10_change = self._delta(curr, prev, "bid_ask_imbalance_10")
        bid_ask_imbalance_total_change = self._delta(curr, prev, "bid_ask_imbalance_total")
        bias = self._classify(ofi_normalized, microprice_change)
        microprice_text = f"{microprice_change:+.4f}" if microprice_change is not None else "N/A"

        summary = {
            "available": True,
            "ofi": round(ofi, 8),
            "ofi_normalized": round(ofi_normalized, 6),
            "microprice_change": round(microprice_change, 8) if microprice_change is not None else None,
            "spread_change": round(spread_change, 8) if spread_change is not None else None,
            "spread_pct_change": round(spread_pct_change, 8) if spread_pct_change is not None else None,
            "book_pressure_change": (
                round(book_pressure_change, 6)
                if book_pressure_change is not None else None
            ),
            "bid_ask_imbalance_change": (
                round(bid_ask_imbalance_change, 6)
                if bid_ask_imbalance_change is not None else None
            ),
            "bid_ask_imbalance_10_change": (
                round(bid_ask_imbalance_10_change, 6)
                if bid_ask_imbalance_10_change is not None else None
            ),
            "bid_ask_imbalance_total_change": (
                round(bid_ask_imbalance_total_change, 6)
                if bid_ask_imbalance_total_change is not None else None
            ),
            "bias": bias,
            "previous_snapshot_time": prev.get("timestamp") or prev.get("saved_at"),
            "current_snapshot_time": curr.get("timestamp"),
            "current_snapshot": curr,
            "interpretation": (
                f"OFI snapshot: {ofi:+.4f} "
                f"({ofi_normalized:+.2%} normalizado). "
                f"Microprice: {microprice_text}. "
                f"Bias: {bias}."
            )
        }

        logger.info(
            "Microstructure - OFI: %+0.4f | Norm: %+.2f%% | Bias: %s",
            ofi,
            ofi_normalized * 100,
            bias,
        )

        return summary
