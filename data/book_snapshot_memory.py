import json
import os
from datetime import datetime

from config.settings import settings
from utils.logger import setup_logger

logger = setup_logger("book_snapshot")


class BookSnapshotMemory:
    """Persiste o último top-of-book para cálculo de microestrutura entre ciclos."""

    def __init__(self, symbol: str):
        self.symbol = symbol
        self.filepath = os.path.join(settings.OUTPUT_DIR, "book_snapshot.json")
        os.makedirs(settings.OUTPUT_DIR, exist_ok=True)

    def load(self) -> dict | None:
        if not os.path.exists(self.filepath):
            return None

        try:
            with open(self.filepath, "r", encoding="utf-8") as file:
                data = json.load(file)
        except Exception as exc:
            logger.warning("Could not load book snapshot: %s", exc)
            return None

        if data.get("symbol") != self.symbol:
            return None
        return data

    def save(self, snapshot: dict) -> None:
        payload = {
            **snapshot,
            "symbol": self.symbol,
            "saved_at": datetime.now().isoformat(),
        }
        with open(self.filepath, "w", encoding="utf-8") as file:
            json.dump(payload, file, indent=2, ensure_ascii=False, default=str)
        logger.info("Book snapshot saved: %s", self.filepath)
