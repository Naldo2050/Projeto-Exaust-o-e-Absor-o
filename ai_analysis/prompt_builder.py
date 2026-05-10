import json
from datetime import datetime, timezone


class InstitutionalPromptBuilder:
    """
    Builds compact prompts for institutional BTC flow analysis.
    """

    SYSTEM_PROMPT = """Voce e um analista institucional de microestrutura em BTCUSDT.
Use apenas fluxo, volume, delta, absorcao, exaustao, liquidity sweep, microestrutura, zonas de defesa e order book.
Responda de forma direta, profissional e acionavel. Evite indicadores tradicionais.
Sempre cite precos especificos, forca do sinal (FRACO/MODERADO/FORTE/CRITICO) e invalidacao."""

    @staticmethod
    def _compact_json(data, limit: int = 3) -> str:
        if isinstance(data, list):
            data = data[:limit]
        return json.dumps(data, ensure_ascii=False, default=str, separators=(",", ":"))

    @staticmethod
    def _number(data: dict, key: str, default: float = 0.0) -> float:
        value = data.get(key, default)
        if value is None or value == "":
            return default
        try:
            return float(value)
        except (TypeError, ValueError):
            return default

    @staticmethod
    def build_analysis_prompt(report: dict) -> str:
        ticker = report.get("market_overview", {})
        absorption = report.get("absorption_analysis", {})
        exhaustion = report.get("exhaustion_analysis", {})
        defense = report.get("defense_zones", {})
        flow = report.get("institutional_flow", {})
        liquidity = report.get("liquidity_sweeps", {})
        microstructure = report.get("microstructure_analysis", {})
        levels = report.get("price_levels", {})
        historical = report.get("historical_zones", {})

        return f"""
RELATORIO INSTITUCIONAL BTCUSDT
Timestamp: {datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")} UTC

MERCADO
Preco: ${InstitutionalPromptBuilder._number(ticker, "price"):,.2f}
Variacao 24h: {InstitutionalPromptBuilder._number(ticker, "change_pct"):+.2f}%
High/Low 24h: ${InstitutionalPromptBuilder._number(ticker, "high_24h"):,.2f} / ${InstitutionalPromptBuilder._number(ticker, "low_24h"):,.2f}
Volume 24h: {InstitutionalPromptBuilder._number(ticker, "volume_24h"):,.2f} BTC

NIVEIS
POC: ${InstitutionalPromptBuilder._number(levels, "poc"):,.2f}
VAH/VAL: ${InstitutionalPromptBuilder._number(levels, "value_area_high"):,.2f} / ${InstitutionalPromptBuilder._number(levels, "value_area_low"):,.2f}
Sessao High/Low: ${InstitutionalPromptBuilder._number(levels, "session_high"):,.2f} / ${InstitutionalPromptBuilder._number(levels, "session_low"):,.2f}

ABSORCAO
Compras: {absorption.get("total_buy_absorptions", 0)}
Vendas: {absorption.get("total_sell_absorptions", 0)}
Dominante: {absorption.get("dominant_side", "N/A")}
Zonas: {InstitutionalPromptBuilder._compact_json(absorption.get("absorption_zones", []))}
Ultima: {InstitutionalPromptBuilder._compact_json(absorption.get("last_absorption", {}))}

EXAUSTAO
Alta: {len(exhaustion.get("upside_exhaustion", []))}
Baixa: {len(exhaustion.get("downside_exhaustion", []))}
Climax: {len(exhaustion.get("volume_climax", []))}
Bias: {exhaustion.get("exhaustion_bias", "N/A")}
Ultimo sinal: {InstitutionalPromptBuilder._compact_json(exhaustion.get("last_exhaustion_signal", {}))}

LIQUIDITY SWEEP
Total: {liquidity.get("total_sweeps", 0)}
Bullish/Bearish: {liquidity.get("total_bullish_sweeps", 0)} / {liquidity.get("total_bearish_sweeps", 0)}
Bias: {liquidity.get("sweep_bias", "N/A")}
Recentes: {InstitutionalPromptBuilder._compact_json(liquidity.get("recent_sweeps", []), limit=5)}
Ultimo: {InstitutionalPromptBuilder._compact_json(liquidity.get("last_sweep", {}))}

DEFESA
Suportes: {defense.get("total_supports", 0)}
Resistencias: {defense.get("total_resistances", 0)}
Top suportes: {InstitutionalPromptBuilder._compact_json(defense.get("support_zones", []))}
Top resistencias: {InstitutionalPromptBuilder._compact_json(defense.get("resistance_zones", []))}
Contexto: {InstitutionalPromptBuilder._compact_json(defense.get("current_context", {}))}

FLUXO
Delta: {InstitutionalPromptBuilder._compact_json(flow.get("delta_profile", {}))}
Controle: {flow.get("overall_bias", "N/A")}
Agressoes: {InstitutionalPromptBuilder._compact_json(flow.get("recent_aggressions", []), limit=5)}
Sequencias: {InstitutionalPromptBuilder._compact_json(flow.get("institutional_sequences", []))}
Book: {InstitutionalPromptBuilder._compact_json(flow.get("book_defense", {}))}

MICROESTRUTURA
OFI snapshot: {InstitutionalPromptBuilder._compact_json(microstructure)}

MEMORIA HISTORICA DE ZONAS
Zonas salvas: {historical.get("total_zones", 0)}
Retestes ativos agora: {InstitutionalPromptBuilder._compact_json(historical.get("active_retests", []), limit=5)}
Zonas historicas proximas: {InstitutionalPromptBuilder._compact_json(historical.get("nearby_zones", []), limit=8)}

ENTREGUE:
1. Diagnostico institucional atual.
2. Zonas criticas com precos exatos: suporte, resistencia, absorcao ativa, liquidity sweep e alvo.
3. Se houver reteste de zona historica, compare o comportamento atual contra a defesa/absorcao/exaustao original.
4. Cenario mais provavel com confianca estimada.
5. Sinais de confirmacao e invalidacao.
6. Mapa de precos: resistencias, preco atual, suportes e zonas historicas proximas.
Formato do mapa de precos:
- Resistencia 1: $preco (forca, origem)
- Preco atual: $preco
- Suporte 1: $preco (forca, origem)
- Zona historica proxima: $preco-$preco (tipo, comportamento atual)
"""

    @staticmethod
    def build_quick_alert_prompt(signal_type: str, data: dict) -> str:
        return f"""
Alerta institucional BTCUSDT
Tipo: {signal_type}
Dados: {json.dumps(data, ensure_ascii=False, default=str, separators=(",", ":"))}

Responda em 3 a 5 linhas:
o que aconteceu, significado institucional e ponto de invalidacao.
"""
