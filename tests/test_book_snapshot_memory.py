from __future__ import annotations

import json


def _make_memory(tmp_path, monkeypatch):
    import data.book_snapshot_memory as module

    stub = type("SettingsStub", (), {"OUTPUT_DIR": str(tmp_path)})()
    monkeypatch.setattr(module, "settings", stub)
    return module.BookSnapshotMemory("BTCUSDT")


class TestBookSnapshotMemory:
    def test_load_missing_file_returns_none(self, tmp_path, monkeypatch):
        memory = _make_memory(tmp_path, monkeypatch)
        assert memory.load() is None

    def test_save_then_load_round_trip(self, tmp_path, monkeypatch):
        memory = _make_memory(tmp_path, monkeypatch)
        snapshot = {
            "available": True,
            "timestamp": "2024-01-15T12:00:00",
            "best_bid": 99_995.0,
            "best_bid_qty": 1.5,
            "best_ask": 100_005.0,
            "best_ask_qty": 1.2,
        }

        memory.save(snapshot)
        loaded = memory.load()

        assert loaded is not None
        assert loaded["symbol"] == "BTCUSDT"
        assert loaded["schema_version"] == "1.0"
        assert loaded["best_bid"] == 99_995.0
        assert loaded["best_ask"] == 100_005.0
        assert "saved_at" in loaded

    def test_load_ignores_snapshot_from_other_symbol(self, tmp_path, monkeypatch):
        memory = _make_memory(tmp_path, monkeypatch)
        memory.save({"available": True, "best_bid": 1.0})

        other_memory = memory.__class__("ETHUSDT")
        assert other_memory.load() is None

    def test_load_ignores_snapshot_from_other_schema(self, tmp_path, monkeypatch):
        memory = _make_memory(tmp_path, monkeypatch)
        memory.save({"available": True, "best_bid": 1.0})
        with open(memory.filepath, "r", encoding="utf-8") as file:
            payload = json.load(file)
        payload["schema_version"] = "0.9"
        with open(memory.filepath, "w", encoding="utf-8") as file:
            json.dump(payload, file)

        assert memory.load() is None

    def test_load_corrupt_json_returns_none(self, tmp_path, monkeypatch):
        memory = _make_memory(tmp_path, monkeypatch)
        with open(memory.filepath, "w", encoding="utf-8") as file:
            file.write("{corrupt")

        assert memory.load() is None
