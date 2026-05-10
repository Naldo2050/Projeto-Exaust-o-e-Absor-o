"""
Script de teste para validar conexao com Binance API.

Por padrao, testa apenas endpoints publicos, que sao suficientes para este projeto:
ticker, candles e order book. Se BINANCE_API_KEY e BINANCE_API_SECRET reais
estiverem no .env, tambem tenta validar a leitura da conta.
"""

import os
import sys
import time

from dotenv import load_dotenv

PLACEHOLDER_VALUES = {
    "sua_chave_binance",
    "seu_secret_binance",
    "your_binance_api_key",
    "your_binance_secret_key",
    "cole_a_api_key_aqui",
    "cole_o_secret_aqui",
    "chave_aqui",
    "secret_aqui",
}


def clean_credential(value: str) -> str:
    value = (value or "").strip()
    if not value or value.lower() in PLACEHOLDER_VALUES or value.lower().endswith("aqui"):
        return ""
    return value


load_dotenv()

print("=" * 60)
print("TESTE DE CONEXAO - BINANCE API")
print("=" * 60)

api_key = clean_credential(os.getenv("BINANCE_API_KEY", ""))
api_secret = clean_credential(os.getenv("BINANCE_API_SECRET", ""))

print("\n[1] Verificando .env...")
print(f"    BINANCE_API_KEY valida: {'SIM' if api_key else 'NAO'}")
print(f"    BINANCE_API_SECRET valida: {'SIM' if api_secret else 'NAO'}")

if api_key:
    print(f"    API Key (ultimos 4): ...{api_key[-4:]}")
if api_secret:
    print(f"    API Secret (ultimos 4): ...{api_secret[-4:]}")

if not api_key or not api_secret:
    print("    INFO - Sem key/secret validos. Testando somente endpoints publicos.")

print("\n[2] Tentando conectar na Binance...")

try:
    from binance.client import Client
    from binance.exceptions import BinanceAPIException

    client = Client(
        api_key=api_key or None,
        api_secret=api_secret or None,
        requests_params={"timeout": 10},
    )

    client.ping()
    print("    OK - Ping")

    server_time = client.get_server_time()
    local_time = int(time.time() * 1000)
    diff = abs(local_time - server_time["serverTime"])
    print(f"    OK - Server Time (diferenca de {diff}ms)")
    client.timestamp_offset = server_time["serverTime"] - local_time

    info = client.get_exchange_info()
    symbols = [symbol["symbol"] for symbol in info["symbols"] if symbol["symbol"] == "BTCUSDT"]
    if symbols:
        print("    OK - Par BTCUSDT encontrado na exchange")
    else:
        print("    FALHA - Par BTCUSDT nao encontrado")
        sys.exit(1)

    print("\n[3] Coletando dados de mercado...")
    ticker = client.get_ticker(symbol="BTCUSDT")
    print("    OK - Ticker 24h")
    print(f"      Preco atual: ${float(ticker['lastPrice']):,.2f}")
    print(f"      Variacao 24h: {float(ticker['priceChangePercent']):+.2f}%")
    print(f"      Volume 24h: {float(ticker['volume']):,.4f} BTC")

    print("\n[4] Coletando candles (5m, ultimos 5)...")
    klines = client.get_klines(symbol="BTCUSDT", interval="5m", limit=5)
    print(f"    OK - Klines ({len(klines)} candles recebidos)")
    print(
        f"      Ultimo candle: Open ${float(klines[-1][1]):,.2f} | "
        f"Close ${float(klines[-1][4]):,.2f} | "
        f"Volume {float(klines[-1][5]):,.4f}"
    )

    print("\n[5] Coletando Order Book (depth=20)...")
    order_book = client.get_order_book(symbol="BTCUSDT", limit=20)
    best_bid = float(order_book["bids"][0][0])
    best_ask = float(order_book["asks"][0][0])
    print("    OK - Order Book")
    print(f"      Melhor Bid: ${best_bid:,.2f}")
    print(f"      Melhor Ask: ${best_ask:,.2f}")
    print(f"      Spread: ${best_ask - best_bid:,.2f}")

    if api_key and api_secret:
        print("\n[6] Verificando permissoes da API Key...")
        account = client.get_account()
        print("    OK - Permissao de leitura da conta")
        print(f"      Status da conta: {'Pode trading' if account['canTrade'] else 'Apenas leitura'}")
        if account["canTrade"]:
            print("    AVISO - Chave permite TRADING. Recomendado: criar chave apenas de leitura.")
    else:
        print("\n[6] Verificacao autenticada pulada.")
        print("    INFO - Este projeto funciona sem key/secret para leitura publica de mercado.")

    print(f"\n{'=' * 60}")
    print("TESTE PUBLICO PASSOU. A Binance esta respondendo corretamente.")
    print("Voce pode executar: python main.py noai")
    print(f"{'=' * 60}")

except ModuleNotFoundError as exc:
    if exc.name == "binance":
        print("\n[ERRO DEPENDENCIA] Pacote python-binance nao encontrado.")
        print("                  Rode: pip install -r requirements.txt")
    else:
        print(f"\n[ERRO DEPENDENCIA] Modulo nao encontrado: {exc.name}")
    sys.exit(1)

except BinanceAPIException as exc:
    print(f"\n[ERRO BINANCE] Codigo: {exc.code}")
    print(f"               Mensagem: {exc.message}")
    print("\nDiagnostico comum:")
    if exc.code == -2014:
        print("- Formato da API Key invalido. Remova a key/secret do .env ou use valores reais.")
    elif exc.code == -2015:
        print("- Chave invalida, IP nao autorizado ou sem permissoes.")
    elif exc.code == -1021:
        print("- Timestamp fora de sincronia. Ajuste o relogio do seu PC.")
    elif exc.code == -1022:
        print("- Assinatura invalida. Verifique se API Secret esta correto.")
    sys.exit(1)

except Exception as exc:
    print(f"\n[ERRO INESPERADO] {type(exc).__name__}: {exc}")
    sys.exit(1)
