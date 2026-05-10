# Sistema de Analise Institucional BTC/USDT

Projeto em Python para leitura institucional do mercado de BTC/USDT usando dados publicos da Binance e, opcionalmente, uma analise complementar com IA via Groq ou OpenAI.

O sistema foca em seis blocos principais:

- Absorcao de fluxo
- Exaustao de movimento
- Zonas de defesa institucional
- Fluxo institucional por volume, delta e order book
- Liquidity sweep
- Microestrutura leve por OFI entre snapshots de book

## Visao Geral

O fluxo principal esta em `main.py`. A cada ciclo, o sistema:

1. Valida as configuracoes obrigatorias.
2. Coleta candles, ticker 24h e order book publicos da Binance.
3. Usa cache local para evitar baixar todos os candles em toda execucao.
4. Processa metricas de volume, preco, delta, CVD, ATR, volume profile e order book.
   Se houver gaps temporais nos candles, registra warning nos logs.
5. Executa os analisadores institucionais.
6. Calcula microestrutura leve comparando o book atual com o snapshot anterior.
7. Gera relatorio JSON em `output/`.
8. Atualiza a memoria historica de zonas institucionais.
9. Opcionalmente envia o relatorio para IA.
10. Registra logs em arquivo dentro de `logs/`.

## Estrutura dos Arquivos

A lista abaixo foi conferida contra os arquivos atuais do projeto. Os diretorios `venv/` e `__pycache__/` existem localmente, mas sao artefatos gerados e nao fazem parte da estrutura de codigo documentada.

```text
Sistema de Absorcao e exaustao/
|
|-- main.py
|   Entrada principal do sistema. Controla os modos de execucao, ciclo unico,
|   loop continuo, cache, tratamento de erros e graceful shutdown.
|
|-- test_api.py
|   Script de teste dos endpoints publicos da Binance e, quando configurado,
|   validacao opcional de credenciais autenticadas.
|
|-- requirements.txt
|   Dependencias Python do projeto.
|
|-- pytest.ini
|   Configura a suite automatizada para coletar apenas os testes em `tests/`.
|
|-- .env
|   Arquivo local com chaves de API e configuracoes sensiveis.
|
|-- .gitignore
|   Regras para ignorar ambiente virtual, caches, logs e saidas geradas.
|
|-- README.md
|   Documentacao do projeto.
|
|-- config/
|   |-- __init__.py
|   |-- settings.py
|   |   Centraliza variaveis de ambiente, simbolo, intervalo, thresholds
|   |   institucionais e nomes dos arquivos de saida.
|   |
|   |-- validators.py
|       Valida configuracoes obrigatorias antes da execucao.
|
|-- core/
|   |-- __init__.py
|   |-- exceptions.py
|       Define excecoes customizadas do sistema.
|
|-- data/
|   |-- __init__.py
|   |-- binance_client.py
|   |   Cliente da Binance com endpoints publicos, timeout, retry, backoff e logs.
|   |
|   |-- cache_manager.py
|   |   Gerencia cache local de candles em Parquet.
|   |
|   |-- data_processor.py
|   |   Calcula metricas de volume, preco, CVD, ATR, volume profile e order book.
|   |
|   |-- book_snapshot_memory.py
|   |   Persiste o ultimo top-of-book para calcular OFI entre ciclos REST.
|   |
|   |-- zone_memory.py
|       Guarda historico de zonas de defesa, absorcao, exaustao e liquidity sweep.
|
|-- analysis/
|   |-- __init__.py
|   |-- absorption.py
|   |   Detecta eventos e zonas de absorcao.
|   |
|   |-- defense_zones.py
|   |   Identifica suportes, resistencias e zonas defendidas.
|   |
|   |-- exhaustion.py
|   |   Detecta exaustao de alta, exaustao de baixa e climax de volume.
|   |
|   |-- institutional_flow.py
|   |   Analisa delta, agressao, sequencias institucionais e defesa no book.
|   |
|   |-- liquidity_sweep.py
|   |   Detecta falsos rompimentos acima de topos e abaixo de fundos recentes.
|   |
|   |-- microstructure.py
|       Analisa OFI, microprice, spread e mudanca de pressao do book entre ciclos.
|
|-- metrics/
|   |-- __init__.py
|   |-- ofi.py
|       Calcula Order Flow Imbalance no melhor bid/ask.
|
|-- ai_analysis/
|   |-- __init__.py
|   |-- ai_client.py
|   |   Cliente de IA usado para gerar a leitura institucional em texto.
|   |
|   |-- prompt_builder.py
|       Monta prompts compactos para analise com IA.
|
|-- reports/
|   |-- __init__.py
|   |-- report_generator.py
|       Compila o relatorio final, salva JSON, salva analise da IA e imprime
|       o resumo no terminal.
|
|-- utils/
|   |-- __init__.py
|   |-- logger.py
|       Configura logging em console e arquivo rotativo.
|
|-- logs/
|   |-- .gitkeep
|   |   Mantem a pasta de logs no projeto.
|   |
|   |-- institutional_YYYY-MM-DD.log
|       Arquivos de log gerados automaticamente em tempo de execucao.
|
|-- output/
|   |-- ai_analysis.txt
|   |   Ultima analise textual gerada pela IA.
|   |
|   |-- institutional_report.json
|   |   Ultimo relatorio institucional estruturado.
|   |
|   |-- zone_memory.json
|   |   Memoria persistida das zonas institucionais detectadas.
|   |
|   |-- book_snapshot.json
|   |   Ultimo snapshot de top-of-book usado para OFI entre ciclos.
|   |
|   |-- cache/
|       |-- BTCUSDT_5m_cache.parquet
|           Cache local de candles do par e intervalo configurados.
```

## Arquivos Gerados ou Locais

Estes itens podem existir no ambiente de desenvolvimento, mas nao precisam ser editados manualmente:

- `venv/`: ambiente virtual Python local.
- `__pycache__/`: cache de bytecode do Python.
- `output/`: relatorios, memoria de zonas e cache de candles.
- `logs/*.log`: arquivos de log gerados automaticamente.

## Modulos Principais

### `main.py`

Coordena a execucao completa. Possui:

- `run_analysis(use_ai=True)`: executa um ciclo unico.
- `run_continuous(interval_minutes=15)`: executa em loop.
- `main()`: interpreta o modo solicitado pelo terminal.

Tambem trata `CTRL+C` para finalizar o loop de forma controlada.

### `data/binance_client.py`

Responsavel pela comunicacao com a Binance. Usa endpoints publicos de mercado, entao nao exige chave Binance para executar a analise. Implementa:

- Timeout de requisicao.
- Retry automatico.
- Backoff exponencial.
- Tratamento de erros da Binance.
- Validacao de respostas vazias de candles.
- Logs estruturados.

### `data/cache_manager.py`

Evita baixar todos os candles em cada ciclo. O cache fica em:

```text
output/cache/
```

O sistema mescla os candles novos com os dados em cache, remove duplicatas e mantem os ultimos candles relevantes. A serie final tambem passa por validacao de consistencia temporal para detectar buracos entre candles.

### `data/zone_memory.py`

Persiste zonas institucionais detectadas ao longo do tempo em:

```text
output/zone_memory.json
```

Quando o preco volta a uma zona historica, o sistema registra o reteste com dados do comportamento atual, como delta, controle do fluxo e bid/ask ratio. Essas zonas tambem entram no relatorio JSON e no prompt da IA. A memoria usa timestamps UTC para evitar divergencia entre ambientes.

Os retestes tambem podem guardar dados de microestrutura, como `net_delta_ratio`, `book_pressure_10`, `microprice`, `spread_pct`, `ofi`, `ofi_normalized` e `microstructure_bias`.

### `analysis/liquidity_sweep.py`

Detecta varridas de liquidez usando pivots reais de swing, nao apenas o maximo/minimo absoluto do lookback:

- `BULLISH_LIQUIDITY_SWEEP`: rompe um fundo de swing anterior, rejeita com delta comprador e fecha novamente acima do fundo rompido.
- `BEARISH_LIQUIDITY_SWEEP`: rompe um topo de swing anterior, rejeita com delta vendedor e fecha novamente abaixo do topo rompido.

Esses sinais entram no relatorio, no prompt da IA e na memoria historica de zonas.

### `analysis/microstructure.py`

Calcula uma leitura leve de microestrutura usando snapshots REST entre ciclos. O primeiro ciclo salva `output/book_snapshot.json`; a partir do segundo ciclo, o sistema compara o book anterior com o atual e calcula:

- OFI.
- OFI normalizado.
- Mudanca de microprice.
- Mudanca de spread.
- Mudanca de pressao do book.
- Bias de microestrutura.

Essa leitura ainda nao substitui WebSocket/tick-by-tick. Ela prepara o formato do relatorio para uma futura integracao em tempo real.

O snapshot inclui `symbol` e `schema_version`; se o par ou o schema mudar, o snapshot antigo e ignorado.

### `metrics/ofi.py`

Contem a formula de Order Flow Imbalance no melhor bid/ask. Valor positivo indica pressao compradora no topo do book; valor negativo indica pressao vendedora.

### `reports/report_generator.py`

Compila os resultados dos analisadores, salva o relatorio institucional em JSON, salva a analise textual da IA quando disponivel e imprime um resumo operacional no terminal.

### `utils/logger.py`

Cria logs em console e arquivo. Os arquivos seguem o formato:

```text
logs/institutional_YYYY-MM-DD.log
```

Os logs usam niveis como `INFO`, `WARNING`, `ERROR` e `CRITICAL`.

## Configuracao

Crie um arquivo `.env` na raiz do projeto. Para rodar sem IA, as chaves abaixo podem ficar vazias ou ausentes:

```env
AI_PROVIDER=groq
AI_ENABLED=true
GROQ_API_KEY=sua_chave_groq
AI_MODEL=openai/gpt-oss-120b
AI_MAX_TOKENS=4000

SYMBOL=BTCUSDT
INTERVAL=5m
LOOKBACK_CANDLES=200
LOOP_INTERVAL_MINUTES=15
CACHE_REFRESH_THRESHOLD=50
MIN_ANALYSIS_CANDLES=50

ABSORPTION_VOLUME_MULTIPLIER=2.5
ABSORPTION_BODY_RATIO=0.25
NET_DELTA_CONTROL_THRESHOLD=0.08
DELTA_DIVERGENCE_PRICE_THRESHOLD=0.05
DELTA_DIVERGENCE_RATIO_THRESHOLD=0.05
LIQUIDITY_SWEEP_LOOKBACK=20
LIQUIDITY_SWEEP_VOLUME_RATIO=1.5
LIQUIDITY_SWEEP_MAX_DISTANCE_PCT=1.0
OFI_BIAS_THRESHOLD=0.20
ZONE_MATCH_TOLERANCE_PCT=0.002
ZONE_MATCH_MIN_TOLERANCE_PCT=0.0005
ZONE_MEMORY_MAX_AGE_DAYS=45
```

Para usar OpenAI em vez de Groq:

```env
AI_PROVIDER=openai
OPENAI_API_KEY=sua_chave_openai
AI_MODEL=gpt-4o
```

Para rodar sem IA, use o modo `noai`. Binance API Key e Secret sao opcionais porque o sistema usa dados publicos de mercado.

## Instalacao

```powershell
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

## Modos de Execucao

### Analise unica com IA

```powershell
python main.py
```

### Analise unica sem IA

```powershell
python main.py noai
```

### Loop continuo

```powershell
python main.py loop
```

Por padrao, o loop executa uma analise a cada 15 minutos.

## Saidas Geradas

```text
output/institutional_report.json
output/ai_analysis.txt
output/cache/*.parquet
output/zone_memory.json
output/book_snapshot.json
logs/institutional_YYYY-MM-DD.log
```

## Dependencias

Principais bibliotecas usadas:

- `python-binance`
- `pandas`
- `numpy`
- `python-dotenv`
- `openai`
- `groq`
- `requests`
- `colorama`
- `tabulate`
- `pyarrow`

## Teste da Binance

O arquivo `test_api.py` valida a conexao com os endpoints publicos da Binance:

```powershell
venv\Scripts\python.exe test_api.py
```

Ele testa `ping`, horario do servidor, par `BTCUSDT`, ticker 24h, candles e order book. A verificacao autenticada da conta so roda se `BINANCE_API_KEY` e `BINANCE_API_SECRET` reais estiverem no `.env`.

## Testes Automatizados

```powershell
pytest -q
```

A suite automatizada fica em `tests/`. O script `test_api.py` e manual e nao e coletado pelo `pytest`.

## Observacoes Operacionais

- Chaves da Binance nao sao obrigatorias para este projeto.
- Se usar chaves Binance, elas devem ser apenas de leitura.
- O modo `noai` nao exige `OPENAI_API_KEY`.
- O cache reduz chamadas repetidas para a Binance.
- A memoria de zonas guarda regioes historicas de defesa, absorcao, exaustao e liquidity sweep para comparar retestes futuros.
- Zonas historicas antigas sao podadas conforme `ZONE_MEMORY_MAX_AGE_DAYS`.
- O primeiro ciclo apos limpar `output/book_snapshot.json` nao tera OFI disponivel; ele apenas salva o snapshot inicial. O OFI aparece a partir do ciclo seguinte.
- O OFI atual usa snapshots REST entre ciclos. Para leitura institucional mais fina, a evolucao natural e adicionar WebSocket de book/trades.
- Os logs permitem auditoria e diagnostico posterior.
- O projeto nao executa ordens, nao faz trade e nao envia comandos para a Binance.
