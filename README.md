# Market Flow

Dashboard estilo B3/TradingView para acompanhar ativos, ver gráficos e manter uma carteira com favoritos e anotações (MVP educacional).

> Protótipo educacional • Dados via provedor externo • Sem recomendação financeira.

## Preview

![Home](docs/screenshots/home.png)
![Buscar](docs/screenshots/buscar.png)
![Empresa](docs/screenshots/empresa.png)
![Carteira](docs/screenshots/carteira.png)

## Funcionalidades

- Home com movers (Em alta / Em baixa) + busca local
- Página de ativo com gráfico e estatísticas
- Busca de ativos por símbolo/nome
- Carteira (até 10 ativos) + sparklines + notas
- Cache em memória + cache persistente (SQLite) para reduzir chamadas

## Stack

- Python + Flask
- SQLite (SQLAlchemy)
- yfinance (cotações/histórico)
- AwesomeAPI (USD/BRL)
- Chart.js (gráficos)
- HTML/CSS/JS (frontend simples e rápido)

## Como rodar localmente

```bash
# 1) criar ambiente virtual
python -m venv .venv

# 2) ativar
# Linux/Mac:
source .venv/bin/activate
# Windows:
# .venv\Scripts\activate

# 3) instalar dependências
pip install -r requirements.txt

# 4) rodar
python app.py