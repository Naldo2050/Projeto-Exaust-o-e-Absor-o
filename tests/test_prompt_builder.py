from __future__ import annotations

import inspect
import json
import re

import pytest

import ai_analysis.prompt_builder as pb_module
from ai_analysis.prompt_builder import InstitutionalPromptBuilder as PB


def _price_in_text(text: str, price: float) -> bool:
    return f"{price:,.2f}" in text


class TestPromptTimestamp:
    def test_timestamp_format_present_in_prompt(self, minimal_report):
        prompt = PB.build_analysis_prompt(minimal_report)
        match = re.search(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2} UTC", prompt)
        assert match

    def test_source_does_not_use_deprecated_utcnow(self):
        source = inspect.getsource(pb_module)
        assert "utcnow" not in source


class TestPromptSections:
    EXPECTED_SECTIONS = [
        "MERCADO",
        "NIVEIS",
        "ABSORCAO",
        "EXAUSTAO",
        "LIQUIDITY SWEEP",
        "DEFESA",
        "FLUXO",
        "MICROESTRUTURA",
        "MEMORIA HISTORICA",
        "ENTREGUE",
    ]

    @pytest.mark.parametrize("section", EXPECTED_SECTIONS)
    def test_section_present_in_prompt(self, minimal_report, section):
        prompt = PB.build_analysis_prompt(minimal_report)
        assert section in prompt

    def test_current_price_rendered_as_number(self, minimal_report):
        price = minimal_report["market_overview"]["price"]
        prompt = PB.build_analysis_prompt(minimal_report)
        assert _price_in_text(prompt, price)

    def test_no_none_literal_in_price_lines(self, minimal_report):
        price_prefixes = ("preco:", "vah", "val:", "poc:", "high", "low")
        prompt = PB.build_analysis_prompt(minimal_report)
        for line in prompt.splitlines():
            stripped = line.strip().lower()
            if any(stripped.startswith(prefix) for prefix in price_prefixes):
                assert "None" not in line

    def test_none_market_number_uses_default_zero(self, minimal_report):
        minimal_report["market_overview"]["volume_24h"] = None
        prompt = PB.build_analysis_prompt(minimal_report)

        assert "Volume 24h: 0.00 BTC" in prompt


class TestCompactJson:
    def test_list_truncated_to_limit(self):
        data = list(range(10))
        raw = PB._compact_json(data, limit=3)
        json_part = raw.split(" ...")[0] if " ..." in raw else raw
        parsed = json.loads(json_part)
        assert len(parsed) <= 3

    def test_dict_not_truncated(self):
        data = {"a": 1, "b": 2, "c": 3}
        result = PB._compact_json(data, limit=1)
        parsed = json.loads(result)
        assert len(parsed) == 3

    def test_empty_list_produces_valid_json(self):
        result = PB._compact_json([])
        assert result == "[]"

    def test_none_value_serializes_to_null(self):
        result = PB._compact_json({"key": None})
        assert "null" in result

    def test_datetime_value_serialized(self):
        from datetime import datetime

        data = {"ts": datetime(2024, 1, 15, 10, 30, 0)}
        result = PB._compact_json(data)
        assert "2024-01-15" in result


class TestQuickAlertPrompt:
    def test_returns_nonempty_string(self):
        result = PB.build_quick_alert_prompt("TEST_SIGNAL", {})
        assert isinstance(result, str)
        assert result.strip()

    def test_signal_type_present_in_output(self):
        signal = "BEARISH_LIQUIDITY_SWEEP"
        result = PB.build_quick_alert_prompt(signal, {})
        assert signal in result

    def test_prompt_contains_what_happened_instruction(self):
        result = PB.build_quick_alert_prompt("SIGNAL", {})
        has_what = any(
            phrase in result.lower()
            for phrase in ("o que aconteceu", "what happened", "aconteceu")
        )
        assert has_what

    def test_prompt_contains_institutional_significance(self):
        result = PB.build_quick_alert_prompt("SIGNAL", {})
        has_significance = any(
            phrase in result.lower()
            for phrase in ("significado institucional", "institutional", "significado")
        )
        assert has_significance

    def test_prompt_contains_complete_invalidation_clause(self):
        result = PB.build_quick_alert_prompt("SIGNAL", {})
        assert not result.strip().endswith("o e invalidacao.")
        assert "invalidacao" in result.lower()

    def test_data_fields_appear_in_prompt(self):
        data = {"close": 99_500.0, "volume_ratio": 3.2}
        result = PB.build_quick_alert_prompt("SIGNAL", data)
        assert "close" in result or "99500" in result
