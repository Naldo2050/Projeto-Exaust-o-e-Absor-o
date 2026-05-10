import json
import os
from datetime import datetime, timezone
from typing import Optional

from config.settings import settings
from utils.logger import setup_logger

logger = setup_logger("book_snapshot")
SCHEMA_VERSION = "1.0"


class BookSnapshotMemory:
    """Persiste o último top-of-book para cálculo de microestrutura entre ciclos."""

    def __init__(self, symbol: str):
        self.symbol = symbol
        self.filepath = os.path.join(settings.OUTPUT_DIR, "book_snapshot.json")
        os.makedirs(settings.OUTPUT_DIR, exist_ok=True)

    def load(self) -> Optional[dict]:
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
        if data.get("schema_version") != SCHEMA_VERSION:
            logger.info("Ignoring incompatible book snapshot schema: %s", data.get("schema_version"))
            return None
        return data

    def save(self, snapshot: dict) -> None:
        payload = {
            **snapshot,
            "symbol": self.symbol,
            "schema_version": SCHEMA_VERSION,
            "saved_at": datetime.now(timezone.utc).isoformat(),
        }
        with open(self.filepath, "w", encoding="utf-8") as file:
            json.dump(payload, file, indent=2, ensure_ascii=False, default=str)
        logger.info("Book snapshot saved: %s", self.filepath)
