from __future__ import annotations

import json
import os


def _make_generator(tmp_path, monkeypatch):
    import reports.report_generator as module

    stub = type(
        "SettingsStub",
        (),
        {
            "OUTPUT_DIR": str(tmp_path),
            "SYMBOL": "BTCUSDT",
            "INTERVAL": "5m",
            "REPORT_FILE": "institutional_report.json",
            "ANALYSIS_FILE": "ai_analysis.txt",
        },
    )()
    monkeypatch.setattr(module, "settings", stub)
    return module.ReportGenerator()


class TestReportGenerator:
    def test_compile_full_report_structure(self, tmp_path, monkeypatch, minimal_report):
        generator = _make_generator(tmp_path, monkeypatch)

        report = generator.compile_full_report(
            ticker=minimal_report["market_overview"],
            price_levels=minimal_report["price_levels"],
            absorption_summary=minimal_report["absorption_analysis"],
            exhaustion_summary=minimal_report["exhaustion_analysis"],
            defense_summary=minimal_report["defense_zones"],
            flow_summary=minimal_report["institutional_flow"],
            liquidity_sweep_summary=minimal_report["liquidity_sweeps"],
            microstructure_summary=minimal_report["microstructure_analysis"],
        )

        required = {
            "metadata",
            "market_overview",
            "price_levels",
            "absorption_analysis",
            "exhaustion_analysis",
            "defense_zones",
            "institutional_flow",
            "liquidity_sweeps",
            "microstructure_analysis",
        }
        assert required.issubset(report)
        assert report["metadata"]["symbol"] == "BTCUSDT"

    def test_save_json_report_creates_file(self, tmp_path, monkeypatch, minimal_report):
        generator = _make_generator(tmp_path, monkeypatch)

        filepath = generator.save_json_report(minimal_report)

        assert os.path.exists(filepath)
        assert not os.path.exists(f"{filepath}.tmp")
        with open(filepath, "r", encoding="utf-8") as file:
            data = json.load(file)
        assert data["metadata"]["symbol"] == "BTCUSDT"

    def test_save_ai_analysis_creates_file(self, tmp_path, monkeypatch):
        generator = _make_generator(tmp_path, monkeypatch)

        filepath = generator.save_ai_analysis("Test AI analysis output")

        assert os.path.exists(filepath)
        with open(filepath, "r", encoding="utf-8") as file:
            content = file.read()
        assert "INSTITUCIONAL" in content
        assert "Test AI analysis output" in content

    def test_print_terminal_summary_does_not_crash(
        self, tmp_path, monkeypatch, minimal_report, capsys
    ):
        generator = _make_generator(tmp_path, monkeypatch)

        generator.print_terminal_summary(minimal_report, "AI analysis text")
        captured = capsys.readouterr()

        assert "INSTITUCIONAL" in captured.out
        assert "AI analysis text" in captured.out
