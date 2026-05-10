import json
import os
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from config.settings import settings
from utils.logger import setup_logger

logger = setup_logger("zone_memory")


class ZoneMemory:
    """Persistent memory for institutional zones and retests."""

    def __init__(self, symbol: str):
        self.symbol = symbol
        self.filepath = os.path.join(settings.OUTPUT_DIR, "zone_memory.json")
        os.makedirs(settings.OUTPUT_DIR, exist_ok=True)

    def load(self) -> dict:
        if not os.path.exists(self.filepath):
            return {"symbol": self.symbol, "zones": []}

        try:
            with open(self.filepath, "r", encoding="utf-8") as file:
                data = json.load(file)
            if "zones" not in data:
                data["zones"] = []
            return data
        except Exception as exc:
            logger.warning("Could not load zone memory: %s", exc)
            return {"symbol": self.symbol, "zones": []}

    def save(self, data: dict) -> None:
        temp_path = f"{self.filepath}.tmp"
        with open(temp_path, "w", encoding="utf-8") as file:
            json.dump(data, file, indent=2, ensure_ascii=False, default=str)
        os.replace(temp_path, self.filepath)
        logger.info("Zone memory saved: %s zones", len(data.get("zones", [])))

    def update_from_report(self, report: dict) -> dict:
        data = self.load()
        zones = data.setdefault("zones", [])
        current_price = float(report.get("market_overview", {}).get("price", 0) or 0)
        now = datetime.now(timezone.utc).isoformat()

        new_zones = self._extract_zones(report)
        for zone in new_zones:
            existing = self._find_existing(zones, zone)
            if existing:
                existing["last_seen"] = now
                existing["seen_count"] = int(existing.get("seen_count", 1)) + 1
                existing["strength"] = zone.get("strength") or existing.get("strength")
                existing["last_source"] = zone.get("source")
                existing["price_low"] = min(float(existing["price_low"]), float(zone["price_low"]))
                existing["price_high"] = max(float(existing["price_high"]), float(zone["price_high"]))
                existing["price_center"] = round(
                    (float(existing["price_low"]) + float(existing["price_high"])) / 2,
                    2,
                )
            else:
                zone.update(
                    {
                        "id": self._zone_id(zone),
                        "first_seen": now,
                        "last_seen": now,
                        "seen_count": 1,
                        "retest_count": 0,
                        "retests": [],
                    }
                )
                zones.append(zone)

        zones = self._prune_stale_zones(zones)
        data["zones"] = zones
        active_retests = self._mark_retests(zones, report, current_price, now)
        data["symbol"] = self.symbol
        data["last_updated"] = now
        data["active_retests"] = active_retests
        self.save(data)

        return {
            "memory_file": self.filepath,
            "total_zones": len(zones),
            "active_retests": active_retests,
            "nearby_zones": self._nearby_zones(zones, current_price),
        }

    def _extract_zones(self, report: dict) -> list[dict]:
        zones = []
        defense = report.get("defense_zones", {})
        absorption = report.get("absorption_analysis", {})
        exhaustion = report.get("exhaustion_analysis", {})
        liquidity = report.get("liquidity_sweeps", {})

        for zone in defense.get("support_zones", []):
            zones.append(self._normalize_zone("DEFENSE_SUPPORT", "defense", zone))
        for zone in defense.get("resistance_zones", []):
            zones.append(self._normalize_zone("DEFENSE_RESISTANCE", "defense", zone))
        for zone in defense.get("accumulation_zones", []):
            zones.append(self._normalize_zone("ACCUMULATION", "defense", zone))
        for zone in absorption.get("absorption_zones", []):
            zones.append(self._normalize_zone("ABSORPTION", "absorption", zone))

        for signal in absorption.get("recent_buy_absorptions", []):
            zones.append(self._signal_zone("BUY_ABSORPTION", "absorption", signal, width_pct=0.0015))
        for signal in absorption.get("recent_sell_absorptions", []):
            zones.append(self._signal_zone("SELL_ABSORPTION", "absorption", signal, width_pct=0.0015))
        for signal in exhaustion.get("upside_exhaustion", []):
            zones.append(self._signal_zone("UPSIDE_EXHAUSTION", "exhaustion", signal, width_pct=0.001))
        for signal in exhaustion.get("downside_exhaustion", []):
            zones.append(self._signal_zone("DOWNSIDE_EXHAUSTION", "exhaustion", signal, width_pct=0.001))
        for signal in exhaustion.get("volume_climax", []):
            zones.append(self._signal_zone("CVD_EXHAUSTION", "exhaustion", signal, width_pct=0.001))
        for signal in liquidity.get("recent_sweeps", []):
            zones.append(self._sweep_zone(signal))

        return [zone for zone in zones if zone]

    def _normalize_zone(self, zone_type: str, source: str, raw: dict[str, Any]) -> Optional[dict]:
        center = raw.get("price_center") or raw.get("zone_price") or raw.get("price")
        low = raw.get("price_low") or raw.get("zone_low")
        high = raw.get("price_high") or raw.get("zone_high")

        if center is None and low is not None and high is not None:
            center = (float(low) + float(high)) / 2
        if center is None:
            return None

        center = float(center)
        low = float(low) if low is not None else center * 0.9985
        high = float(high) if high is not None else center * 1.0015

        return {
            "type": zone_type,
            "source": source,
            "last_source": source,
            "price_low": round(min(low, high), 2),
            "price_high": round(max(low, high), 2),
            "price_center": round(center, 2),
            "strength": raw.get("strength") or raw.get("confidence") or "N/A",
            "metadata": self._compact_metadata(raw),
        }

    def _signal_zone(self, zone_type: str, source: str, signal: dict, width_pct: float) -> Optional[dict]:
        price = signal.get("price")
        if price is None:
            return None
        price = float(price)
        width = price * width_pct
        return {
            "type": zone_type,
            "source": source,
            "last_source": source,
            "price_low": round(float(signal.get("price_low", price - width)), 2),
            "price_high": round(float(signal.get("price_high", price + width)), 2),
            "price_center": round(price, 2),
            "strength": signal.get("strength") or signal.get("confidence") or "N/A",
            "metadata": self._compact_metadata(signal),
        }

    def _sweep_zone(self, signal: dict) -> Optional[dict]:
        swept_level = signal.get("swept_level")
        if swept_level is None:
            return None

        swept_level = float(swept_level)
        zone_type = signal.get("type") or "LIQUIDITY_SWEEP"
        direction = signal.get("direction")

        if direction == "BULLISH":
            low = signal.get("low")
            price_low = float(low) if low is not None else swept_level * 0.999
            price_high = swept_level
        elif direction == "BEARISH":
            high = signal.get("high")
            price_low = swept_level
            price_high = float(high) if high is not None else swept_level * 1.001
        else:
            width = swept_level * 0.001
            price_low = swept_level - width
            price_high = swept_level + width

        if price_low == price_high:
            width = swept_level * 0.0005
            price_low -= width
            price_high += width

        volume_ratio = float(signal.get("volume_ratio", 0) or 0)
        if volume_ratio >= 2.5:
            strength = "STRONG"
        elif volume_ratio >= 1.5:
            strength = "MODERATE"
        else:
            strength = "WEAK"

        return {
            "type": zone_type,
            "source": "liquidity_sweep",
            "last_source": "liquidity_sweep",
            "price_low": round(min(price_low, price_high), 2),
            "price_high": round(max(price_low, price_high), 2),
            "price_center": round(swept_level, 2),
            "strength": strength,
            "metadata": self._compact_metadata(signal),
        }

    def _compact_metadata(self, raw: dict) -> dict:
        keep = [
            "datetime",
            "last_touch",
            "volume",
            "volume_ratio",
            "volume_delta",
            "avg_delta",
            "quality_score",
            "touches",
            "signals_confirmed",
            "divergence",
            "type",
            "direction",
            "swept_level",
            "high",
            "low",
            "close",
            "sweep_distance_pct",
        ]
        return {key: raw.get(key) for key in keep if key in raw}

    def _find_existing(self, zones: list[dict], zone: dict) -> Optional[dict]:
        center = float(zone["price_center"])
        tolerance = max(
            center * settings.ZONE_MATCH_TOLERANCE_PCT,
            center * settings.ZONE_MATCH_MIN_TOLERANCE_PCT,
        )
        for existing in zones:
            if existing.get("type") != zone.get("type"):
                continue
            if existing.get("source") != zone.get("source"):
                continue
            if abs(float(existing["price_center"]) - center) <= tolerance:
                return existing
        return None

    def _prune_stale_zones(self, zones: list[dict]) -> list[dict]:
        cutoff = datetime.now(timezone.utc) - timedelta(days=settings.ZONE_MEMORY_MAX_AGE_DAYS)
        pruned = []

        for zone in zones:
            last_seen = zone.get("last_seen") or zone.get("first_seen")
            if not last_seen:
                pruned.append(zone)
                continue

            try:
                last_seen_dt = datetime.fromisoformat(str(last_seen))
            except ValueError:
                pruned.append(zone)
                continue
            if last_seen_dt.tzinfo is None:
                last_seen_dt = last_seen_dt.replace(tzinfo=timezone.utc)

            if last_seen_dt >= cutoff:
                pruned.append(zone)

        removed = len(zones) - len(pruned)
        if removed:
            logger.info("Pruned %s stale zones", removed)
        return pruned

    def _mark_retests(self, zones: list[dict], report: dict, current_price: float, now: str) -> list[dict]:
        active = []
        flow = report.get("institutional_flow", {})
        delta = flow.get("delta_profile", {})
        microstructure = report.get("microstructure_analysis", {})
        book = flow.get("book_defense", {})
        if not book:
            book = report.get("defense_zones", {}).get("current_context", {}).get("book_context", {})

        for zone in zones:
            if not (float(zone["price_low"]) <= current_price <= float(zone["price_high"])):
                continue

            retest = {
                "datetime": now,
                "price": current_price,
                "delta_20": delta.get("cumulative_delta_20"),
                "control": delta.get("control"),
                "buy_dominance_pct": delta.get("buy_dominance_pct"),
                "net_delta_ratio": delta.get("net_delta_ratio"),
                "bid_ask_ratio": book.get("bid_ask_imbalance") or book.get("bid_ask_ratio"),
                "bid_ask_imbalance_total": book.get("bid_ask_imbalance_total"),
                "bid_ask_imbalance_10": book.get("bid_ask_imbalance_10"),
                "book_pressure_10": book.get("book_pressure_10"),
                "microprice": book.get("microprice"),
                "spread_pct": book.get("spread_pct"),
                "ofi": microstructure.get("ofi"),
                "ofi_normalized": microstructure.get("ofi_normalized"),
                "microstructure_bias": microstructure.get("bias"),
            }
            zone.setdefault("retests", []).append(retest)
            zone["retests"] = zone["retests"][-20:]
            zone["retest_count"] = int(zone.get("retest_count", 0)) + 1
            zone["last_retest"] = now

            active.append(
                {
                    "id": zone.get("id"),
                    "type": zone.get("type"),
                    "price_low": zone.get("price_low"),
                    "price_high": zone.get("price_high"),
                    "price_center": zone.get("price_center"),
                    "strength": zone.get("strength"),
                    "retest_count": zone.get("retest_count"),
                    "current_behavior": retest,
                }
            )

        return active

    def _nearby_zones(self, zones: list[dict], current_price: float) -> list[dict]:
        if not current_price:
            return []
        nearby = []
        for zone in zones:
            distance_pct = abs(float(zone["price_center"]) - current_price) / current_price * 100
            if distance_pct <= 1.0:
                nearby.append(
                    {
                        "id": zone.get("id"),
                        "type": zone.get("type"),
                        "price_center": zone.get("price_center"),
                        "price_low": zone.get("price_low"),
                        "price_high": zone.get("price_high"),
                        "strength": zone.get("strength"),
                        "seen_count": zone.get("seen_count"),
                        "retest_count": zone.get("retest_count"),
                        "distance_pct": round(distance_pct, 3),
                    }
                )
        return sorted(nearby, key=lambda item: item["distance_pct"])[:10]

    def _zone_id(self, zone: dict) -> str:
        price = f"{float(zone['price_center']):.1f}".replace(".", "p")
        return f"{self.symbol}_{zone['type']}_{price}"
