"""
Salva um snapshot (ponto) de preço para todas as empresas da carteira.

Uso:
  source venv/bin/activate
  python scripts/snapshot_portfolio.py
"""

from __future__ import annotations

from app import create_app
from models import WatchlistItem


def main() -> None:
    app = create_app()

    with app.app_context():
        items = WatchlistItem.query.all()
        if not items:
            print("Carteira vazia.")
            return

        client = app.test_client()
        for it in items:
            sym = it.company.symbol
            m = it.company.market
            resp = client.post(f"/api/snapshot/{sym}?m={m}")
            print(sym, m, resp.status_code)


if __name__ == "__main__":
    main()