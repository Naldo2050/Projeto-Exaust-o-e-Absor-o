import json
import os
from datetime import datetime
from tabulate import tabulate
from colorama import Fore, Style, Back
from config.settings import settings
from utils.logger import setup_logger

logger = setup_logger("report")

class ReportGenerator:
    """
    Gera relatórios estruturados e os salva
    para análise da IA e visualização.
    """
    
    def __init__(self):
        os.makedirs(settings.OUTPUT_DIR, exist_ok=True)

    @staticmethod
    def _fmt_number(value, prefix: str = "", suffix: str = "", fmt: str = ",.2f", na: str = "N/A") -> str:
        if value is None or value == "":
            return na
        try:
            return f"{prefix}{float(value):{fmt}}{suffix}"
        except (TypeError, ValueError):
            return str(value)
    
    def compile_full_report(
        self,
        ticker: dict,
        price_levels: dict,
        absorption_summary: dict,
        exhaustion_summary: dict,
        defense_summary: dict,
        flow_summary: dict,
        liquidity_sweep_summary: dict,
        microstructure_summary: dict,
        order_book: dict = None
    ) -> dict:
        """Compila todos os dados em relatório unificado."""
        
        report = {
            'metadata': {
                'symbol': settings.SYMBOL,
                'generated_at': datetime.now().isoformat(),
                'timeframe': settings.INTERVAL
            },
            'market_overview': ticker,
            'price_levels': price_levels,
            'absorption_analysis': absorption_summary,
            'exhaustion_analysis': exhaustion_summary,
            'defense_zones': defense_summary,
            'institutional_flow': flow_summary,
            'liquidity_sweeps': liquidity_sweep_summary,
            'microstructure_analysis': microstructure_summary
        }
        
        return report
    
    def save_json_report(self, report: dict) -> str:
        """Salva relatório JSON para a IA processar."""
        filepath = os.path.join(settings.OUTPUT_DIR, settings.REPORT_FILE)
        temp_path = f"{filepath}.tmp"
        
        with open(temp_path, 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=2, default=str, ensure_ascii=False)
        os.replace(temp_path, filepath)
        
        logger.info("JSON report saved: %s", filepath)
        return filepath
    
    def save_ai_analysis(self, analysis: str) -> str:
        """Salva análise da IA."""
        filepath = os.path.join(settings.OUTPUT_DIR, settings.ANALYSIS_FILE)
        timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(f"ANÁLISE INSTITUCIONAL BTC/USD\n")
            f.write(f"Gerado em: {timestamp}\n")
            f.write("=" * 60 + "\n\n")
            f.write(analysis)
        
        logger.info("AI analysis saved: %s", filepath)
        return filepath
    
    def print_terminal_summary(self, report: dict, ai_analysis: str):
        """Imprime resumo formatado no terminal."""
        
        print("\n" + "=" * 70)
        print(f"{Back.BLUE}{Fore.WHITE}  ANÁLISE INSTITUCIONAL BTC/USD  {Style.RESET_ALL}")
        print("=" * 70)
        
        # Market Overview
        ticker = report.get('market_overview', {})
        levels = report.get('price_levels', {})
        
        print(f"\n{Fore.YELLOW}> MERCADO{Style.RESET_ALL}")
        market_data = [
            ["Preço", self._fmt_number(ticker.get('price'), prefix="$")],
            ["Variação 24h", self._fmt_number(ticker.get('change_pct'), suffix="%", fmt="+.2f")],
            ["High 24h", self._fmt_number(ticker.get('high_24h'), prefix="$")],
            ["Low 24h", self._fmt_number(ticker.get('low_24h'), prefix="$")],
            ["POC", self._fmt_number(levels.get('poc'), prefix="$")],
            ["VAH", self._fmt_number(levels.get('value_area_high'), prefix="$")],
            ["VAL", self._fmt_number(levels.get('value_area_low'), prefix="$")],
        ]
        print(tabulate(market_data, tablefmt='simple'))
        
        # Institutional Flow
        flow = report.get('institutional_flow', {})
        delta = flow.get('delta_profile', {})
        
        print(f"\n{Fore.RED}> FLUXO INSTITUCIONAL{Style.RESET_ALL}")
        flow_data = [
            ["Controle", delta.get('control', 'N/A')],
            ["Delta 20c", self._fmt_number(delta.get('cumulative_delta_20'), fmt="+,.0f")],
            ["Dominância Compra", self._fmt_number(delta.get('buy_dominance_pct'), suffix="%", fmt=".1f")],
            ["Divergência Delta/Preço", str(delta.get('delta_price_divergence', False))],
        ]
        print(tabulate(flow_data, tablefmt='simple'))

        # Microstructure
        micro = report.get('microstructure_analysis', {})
        print(f"\n{Fore.CYAN}> MICROESTRUTURA{Style.RESET_ALL}")
        micro_data = [
            ["Disponível", str(micro.get('available', False))],
            ["OFI", self._fmt_number(micro.get('ofi'), fmt="+,.4f") if micro.get('available') else micro.get('reason', 'N/A')],
            ["OFI Normalizado", self._fmt_number(micro.get('ofi_normalized'), fmt="+.2%") if micro.get('available') else 'N/A'],
            ["Bias", micro.get('bias', 'N/A')],
            ["Microprice Δ", self._fmt_number(micro.get('microprice_change'), fmt="+,.4f") if micro.get('available') else 'N/A'],
        ]
        print(tabulate(micro_data, tablefmt='simple'))
        
        # Defense Zones
        defense = report.get('defense_zones', {})
        context = defense.get('current_context', {})
        
        print(f"\n{Fore.BLUE}> ZONAS DE DEFESA{Style.RESET_ALL}")
        nearest_sup = context.get('nearest_support', {})
        nearest_res = context.get('nearest_resistance', {})
        
        zone_data = [
            ["Posição Atual", context.get('position_context', 'N/A')],
            ["Suporte Próximo", self._fmt_number(nearest_sup.get('price_center'), prefix="$") if nearest_sup else 'N/A'],
            ["Resistência Próxima", self._fmt_number(nearest_res.get('price_center'), prefix="$") if nearest_res else 'N/A'],
            ["Dist. ao Suporte", self._fmt_number(context.get('distance_to_support_pct'), suffix="%")],
            ["Dist. à Resistência", self._fmt_number(context.get('distance_to_resistance_pct'), suffix="%")],
            ["Risk/Reward", str(context.get('risk_reward', 'N/A'))],
        ]
        print(tabulate(zone_data, tablefmt='simple'))
        
        # Absorption
        absorption = report.get('absorption_analysis', {})
        print(f"\n{Fore.YELLOW}> ABSORÇÃO{Style.RESET_ALL}")
        abs_data = [
            ["Absorções de Compra", absorption.get('total_buy_absorptions', 0)],
            ["Absorções de Venda", absorption.get('total_sell_absorptions', 0)],
            ["Lado Dominante", absorption.get('dominant_side', 'N/A')],
            ["Zonas Confirmadas", len(absorption.get('absorption_zones', []))],
        ]
        print(tabulate(abs_data, tablefmt='simple'))

        # Liquidity Sweeps
        sweeps = report.get('liquidity_sweeps', {})
        print(f"\n{Fore.CYAN}> LIQUIDITY SWEEP{Style.RESET_ALL}")
        sweep_data = [
            ["Total", sweeps.get('total_sweeps', 0)],
            ["Bullish", sweeps.get('total_bullish_sweeps', 0)],
            ["Bearish", sweeps.get('total_bearish_sweeps', 0)],
            ["Bias", sweeps.get('sweep_bias', 'N/A')],
        ]
        print(tabulate(sweep_data, tablefmt='simple'))
        
        # Exhaustion
        exhaustion = report.get('exhaustion_analysis', {})
        print(f"\n{Fore.MAGENTA}> EXAUSTÃO{Style.RESET_ALL}")
        ext_data = [
            ["Exaustão de Alta", len(exhaustion.get('upside_exhaustion', []))],
            ["Exaustão de Baixa", len(exhaustion.get('downside_exhaustion', []))],
            ["Climax de Volume", len(exhaustion.get('volume_climax', []))],
            ["Bias", exhaustion.get('exhaustion_bias', 'N/A')],
        ]
        print(tabulate(ext_data, tablefmt='simple'))

        historical = report.get('historical_zones', {})
        active_retests = historical.get('active_retests', [])
        nearby_zones = historical.get('nearby_zones', [])

        print(f"\n{Fore.CYAN}> MEMÓRIA DE ZONAS{Style.RESET_ALL}")
        memory_data = [
            ["Zonas Históricas", historical.get('total_zones', 0)],
            ["Retestes Ativos", len(active_retests)],
            ["Zonas Próximas", len(nearby_zones)],
            ["Arquivo", historical.get('memory_file', 'N/A')],
        ]
        print(tabulate(memory_data, tablefmt='simple'))

        if active_retests:
            retest_data = [
                [
                    retest.get('type'),
                    self._fmt_number(retest.get('price_center'), prefix="$"),
                    f"{self._fmt_number(retest.get('price_low'))} - {self._fmt_number(retest.get('price_high'))}",
                    retest.get('strength'),
                    retest.get('retest_count'),
                ]
                for retest in active_retests[:5]
            ]
            print(tabulate(
                retest_data,
                headers=["Tipo", "Centro", "Faixa", "Força", "Retestes"],
                tablefmt='simple'
            ))
        
        # AI Analysis
        print(f"\n{'='*70}")
        print(f"{Back.GREEN}{Fore.BLACK}  ANÁLISE DA IA INSTITUCIONAL  {Style.RESET_ALL}")
        print("=" * 70)
        print(ai_analysis)
        print("=" * 70 + "\n")
