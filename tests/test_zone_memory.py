from __future__ import annotations

from datetime import datetime, timedelta
from typing import Optional


def _now_naive() -> str:
    return datetime.now().isoformat()


def _ago_naive(days: int) -> str:
    return (datetime.now() - timedelta(days=days)).isoformat()


def _zone_record(
    zone_type: str = "DEFENSE_SUPPORT",
    center: float = 100_000.0,
    width: float = 200.0,
    strength: str = "STRONG",
    last_seen_days_ago: int = 0,
    seen_count: int = 1,
    retest_count: int = 0,
    retests: Optional[list] = None,
    source: str = "defense",
) -> dict:
    timestamp = _ago_naive(last_seen_days_ago)
    return {
        "id": f"BTCUSDT_{zone_type}_{round(center)}",
        "type": zone_type,
        "source": source,
        "last_source": source,
        "price_low": round(center - width / 2, 2),
        "price_high": round(center + width / 2, 2),
        "price_center": round(center, 2),
        "strength": strength,
        "metadata": {},
        "first_seen": timestamp,
        "last_seen": timestamp,
        "seen_count": seen_count,
        "retest_count": retest_count,
        "retests": retests or [],
    }


def _seed(zone_memory, zones: list[dict]) -> None:
    zone_memory.save(
        {
            "symbol": "BTCUSDT",
            "zones": zones,
            "last_updated": _now_naive(),
        }
    )


class TestLoadSave:
    def test_load_missing_file_returns_empty_default(self, zone_memory):
        result = zone_memory.load()
        assert result == {"symbol": "BTCUSDT", "zones": []}

    def test_save_then_load_round_trip(self, zone_memory):
        zone = _zone_record()
        _seed(zone_memory, [zone])
        loaded = zone_memory.load()
        assert len(loaded["zones"]) == 1
        assert loaded["zones"][0]["price_center"] == 100_000.0

    def test_load_corrupt_json_returns_empty_default(self, zone_memory):
        with open(zone_memory.filepath, "w", encoding="utf-8") as file:
            file.write("{corrupt][json")
        result = zone_memory.load()
        assert result == {"symbol": "BTCUSDT", "zones": []}


class TestZoneMatching:
    def test_same_type_within_tolerance_increments_seen_count(self, zone_memory, minimal_report):
        _seed(zone_memory, [_zone_record("DEFENSE_SUPPORT", center=100_000.0)])

        minimal_report["defense_zones"]["support_zones"] = [
            {
                "price_center": 100_100.0,
                "price_low": 99_900.0,
                "price_high": 100_300.0,
                "strength": "STRONG",
            }
        ]
        minimal_report["market_overview"]["price"] = 98_000.0

        zone_memory.update_from_report(minimal_report)
        data = zone_memory.load()

        assert len(data["zones"]) == 1
        assert data["zones"][0]["seen_count"] == 2

    def test_different_type_same_price_adds_new_zone(self, zone_memory, minimal_report):
        _seed(zone_memory, [_zone_record("DEFENSE_SUPPORT", center=100_000.0)])

        minimal_report["defense_zones"]["resistance_zones"] = [
            {
                "price_center": 100_000.0,
                "price_low": 99_800.0,
                "price_high": 100_200.0,
                "strength": "MODERATE",
            }
        ]
        minimal_report["market_overview"]["price"] = 98_000.0

        zone_memory.update_from_report(minimal_report)
        data = zone_memory.load()

        types = [zone["type"] for zone in data["zones"]]
        assert "DEFENSE_SUPPORT" in types
        assert "DEFENSE_RESISTANCE" in types
        assert len(data["zones"]) == 2

    def test_price_outside_tolerance_creates_new_zone(self, zone_memory, minimal_report):
        _seed(zone_memory, [_zone_record("DEFENSE_SUPPORT", center=100_000.0)])

        minimal_report["defense_zones"]["support_zones"] = [
            {
                "price_center": 98_000.0,
                "price_low": 97_800.0,
                "price_high": 98_200.0,
                "strength": "WEAK",
            }
        ]
        minimal_report["market_overview"]["price"] = 97_000.0

        zone_memory.update_from_report(minimal_report)
        data = zone_memory.load()

        assert len(data["zones"]) == 2

    def test_same_type_and_price_different_source_adds_new_zone(self, zone_memory, minimal_report):
        _seed(zone_memory, [_zone_record("ABSORPTION", center=100_000.0, source="manual")])

        minimal_report["absorption_analysis"]["absorption_zones"] = [
            {
                "zone_price": 100_050.0,
                "zone_low": 99_900.0,
                "zone_high": 100_200.0,
                "strength": "MODERATE",
            }
        ]
        minimal_report["market_overview"]["price"] = 98_000.0

        zone_memory.update_from_report(minimal_report)
        data = zone_memory.load()

        assert len(data["zones"]) == 2


class TestRetests:
    def test_retest_recorded_when_price_inside_zone(self, zone_memory, minimal_report):
        zone = _zone_record(
            "DEFENSE_SUPPORT",
            center=100_000.0,
            width=400.0,
            seen_count=2,
        )
        _seed(zone_memory, [zone])

        minimal_report["market_overview"]["price"] = 100_000.0

        result = zone_memory.update_from_report(minimal_report)
        assert len(result["active_retests"]) == 1
        assert result["active_retests"][0]["type"] == "DEFENSE_SUPPORT"

    def test_no_retest_when_price_outside_zone(self, zone_memory, minimal_report):
        zone = _zone_record("DEFENSE_SUPPORT", center=100_000.0, width=400.0)
        _seed(zone_memory, [zone])

        minimal_report["market_overview"]["price"] = 95_000.0

        result = zone_memory.update_from_report(minimal_report)
        assert result["active_retests"] == []

    def test_retest_list_capped_at_20(self, zone_memory, minimal_report):
        existing = [{"datetime": _ago_naive(i), "price": 100_000.0} for i in range(20)]
        zone = _zone_record(
            "DEFENSE_SUPPORT",
            center=100_000.0,
            width=400.0,
            retest_count=20,
            retests=existing,
        )
        _seed(zone_memory, [zone])

        minimal_report["market_overview"]["price"] = 100_000.0
        zone_memory.update_from_report(minimal_report)

        data = zone_memory.load()
        assert len(data["zones"][0]["retests"]) <= 20


class TestPruning:
    def test_stale_zone_removed_after_max_age(self, zone_memory, minimal_report):
        stale = _zone_record(
            "DEFENSE_SUPPORT",
            center=90_000.0,
            last_seen_days_ago=60,
        )
        _seed(zone_memory, [stale])

        minimal_report["market_overview"]["price"] = 100_000.0
        zone_memory.update_from_report(minimal_report)

        data = zone_memory.load()
        ids = [zone.get("id", "") for zone in data["zones"]]
        assert not any("90000" in zone_id for zone_id in ids)

    def test_fresh_zone_not_pruned(self, zone_memory, minimal_report):
        fresh = _zone_record(
            "DEFENSE_SUPPORT",
            center=100_500.0,
            last_seen_days_ago=0,
        )
        _seed(zone_memory, [fresh])

        minimal_report["market_overview"]["price"] = 95_000.0
        zone_memory.update_from_report(minimal_report)

        data = zone_memory.load()
        ids = [zone.get("id", "") for zone in data["zones"]]
        assert any("100500" in zone_id for zone_id in ids)


class TestNearbyZones:
    def test_zone_within_1pct_included(self, zone_memory, minimal_report):
        zone = _zone_record("DEFENSE_SUPPORT", center=100_500.0)
        _seed(zone_memory, [zone])

        minimal_report["market_overview"]["price"] = 100_000.0
        result = zone_memory.update_from_report(minimal_report)

        centers = [zone["price_center"] for zone in result["nearby_zones"]]
        assert 100_500.0 in centers

    def test_zone_beyond_1pct_excluded(self, zone_memory, minimal_report):
        zone = _zone_record("DEFENSE_SUPPORT", center=97_000.0)
        _seed(zone_memory, [zone])

        minimal_report["market_overview"]["price"] = 100_000.0
        result = zone_memory.update_from_report(minimal_report)

        centers = [zone["price_center"] for zone in result["nearby_zones"]]
        assert 97_000.0 not in centers

    def test_nearby_zones_sorted_by_distance(self, zone_memory, minimal_report):
        zones = [
            _zone_record("DEFENSE_SUPPORT", center=100_800.0),
            _zone_record("DEFENSE_RESISTANCE", center=100_200.0),
        ]
        _seed(zone_memory, zones)

        minimal_report["market_overview"]["price"] = 100_000.0
        result = zone_memory.update_from_report(minimal_report)

        distances = [zone["distance_pct"] for zone in result["nearby_zones"]]
        assert distances == sorted(distances)
