from __future__ import annotations

import os
from datetime import datetime

from flask import Flask, jsonify, redirect, render_template, request, url_for, flash

from models import db, Company, WatchlistItem, Note, PricePoint
from services.market_data import MarketData, MarketDataError


B3_UNIVERSE = [
  "PETR4","VALE3","ITUB4","BBDC4","ABEV3","BBAS3","WEGE3","B3SA3","MGLU3",
  "PRIO3","SUZB3","GGBR4","JBSS3","ELET3","ELET6","RADL3","LREN3","HAPV3",
  "RENT3","CSNA3","USIM5","CIEL3","VIVT3","TIMS3","CMIG4","KLBN11","RAIL3"
]

def create_app() -> Flask:
    app = Flask(__name__, instance_relative_config=True)

    os.makedirs(app.instance_path, exist_ok=True)

    app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "dev-secret-key")
    db_path = os.path.join(app.instance_path, "b3lite.db")
    app.config["SQLALCHEMY_DATABASE_URI"] = os.getenv("DATABASE_URL", f"sqlite:///{db_path}")
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

    db.init_app(app)
    market = MarketData()

    with app.app_context():
        db.create_all()

    def portfolio_count() -> int:
        return WatchlistItem.query.count()

    def ensure_portfolio_limit() -> bool:
        return portfolio_count() < 10

    @app.get("/")
    def home():
        top_symbols_b3 = ["PETR4", "VALE3", "ITUB4", "BBDC4", "ABEV3"]
        return render_template("home.html", top_symbols=top_symbols_b3)

    @app.get("/buscar")
    def search_page():
        return render_template("search.html")

    @app.get("/carteira")
    def portfolio_page():
        items = (
            WatchlistItem.query.join(Company)
            .order_by(WatchlistItem.added_at.desc())
            .all()
        )
        return render_template("portfolio.html", items=items)

    @app.get("/empresa/<symbol>")
    def company_page(symbol: str):
        market_code = request.args.get("m", "b3")
        symbol = symbol.strip().upper()
        return render_template("company.html", symbol=symbol, market=market_code)

    @app.post("/carteira/adicionar")
    def portfolio_add():
        symbol = (request.form.get("symbol") or "").strip().upper()
        market_code = (request.form.get("market") or "b3").strip().lower()

        if not symbol:
            flash("Símbolo inválido.", "error")
            return redirect(request.referrer or url_for("portfolio_page"))

        if not ensure_portfolio_limit():
            flash("Limite de 10 empresas na carteira atingido.", "error")
            return redirect(request.referrer or url_for("portfolio_page"))

        existing_company = Company.query.filter_by(symbol=symbol, market=market_code).first()
        if existing_company is None:
            try:
                q = market.get_quote(symbol, market_code)
                name = q.get("name") or symbol
                currency = q.get("currency")
            except MarketDataError:
                name = symbol
                currency = None

            existing_company = Company(symbol=symbol, market=market_code, name=name, currency=currency)
            db.session.add(existing_company)
            db.session.commit()

        if WatchlistItem.query.filter_by(company_id=existing_company.id).first() is None:
            db.session.add(WatchlistItem(company_id=existing_company.id))
            db.session.commit()
            flash("Empresa adicionada à carteira.", "ok")
        else:
            flash("Essa empresa já está na carteira.", "info")

        return redirect(request.referrer or url_for("portfolio_page"))

    @app.post("/carteira/remover")
    def portfolio_remove():
        company_id = request.form.get("company_id")
        item = WatchlistItem.query.filter_by(company_id=company_id).first()
        if item:
            Note.query.filter_by(watchlist_item_id=item.id).delete()
            db.session.delete(item)
            db.session.commit()
            flash("Removido da carteira.", "ok")
        return redirect(request.referrer or url_for("portfolio_page"))

    @app.post("/carteira/nota")
    def portfolio_add_note():
        company_id = request.form.get("company_id")
        text = (request.form.get("text") or "").strip()

        item = WatchlistItem.query.filter_by(company_id=company_id).first()
        if not item:
            flash("Empresa não encontrada na carteira.", "error")
            return redirect(request.referrer or url_for("portfolio_page"))

        if not text:
            flash("Nota vazia.", "error")
            return redirect(request.referrer or url_for("portfolio_page"))

        db.session.add(Note(watchlist_item_id=item.id, text=text))
        db.session.commit()
        flash("Nota salva.", "ok")
        return redirect(request.referrer or url_for("portfolio_page"))

    @app.get("/api/usdbrl")
    def api_usdbrl():
        try:
            data = market.get_usdbrl()
            return jsonify({"ok": True, **data})
        except MarketDataError as e:
            return jsonify({"ok": False, "error": str(e)}), 502

    @app.get("/api/quote/<symbol>")
    def api_quote(symbol: str):
        market_code = request.args.get("m", "b3")
        try:
            data = market.get_quote(symbol, market_code)
            return jsonify({"ok": True, **data})
        except MarketDataError as e:
            return jsonify({"ok": False, "error": str(e)}), 502

    @app.get("/api/history/<symbol>")
    def api_history(symbol: str):
        market_code = request.args.get("m", "b3")
        range_code = request.args.get("range", "1d")
        try:
            data = market.get_history(symbol, market_code, range_code)
            return jsonify({"ok": True, **data})
        except MarketDataError as e:
            return jsonify({"ok": False, "error": str(e)}), 502

    @app.get("/api/top5")
    def api_top5():
        by = (request.args.get("by") or "volume").lower()  # volume | changepct | price
        out = []

        for sym in B3_UNIVERSE:
            try:
                q = market.get_quote(sym, "b3")
                out.append(q)
            except Exception:
                continue

        def k(x):
            if by == "changepct":
                return x.get("changePct") or 0
            if by == "price":
                return x.get("price") or 0
            return x.get("volume") or 0

        out.sort(key=k, reverse=True)
        top = out[:5]
        return jsonify({"ok": True, "by": by, "items": top})

    @app.get("/api/movers")
    def api_movers():
        direction = (request.args.get("dir") or "up").lower()   # up | down
        limit = int(request.args.get("limit") or 10)

        out = []
        for sym in B3_UNIVERSE:
            try:
                q = market.get_quote(sym, "b3")
                # só entra se tiver % de variação
                if q.get("changePct") is not None:
                    out.append(q)
            except Exception:
                continue

        # ordenação
        if direction == "down":
            out.sort(key=lambda x: x.get("changePct") or 0)  # mais negativo primeiro
        else:
            out.sort(key=lambda x: x.get("changePct") or 0, reverse=True)

        return jsonify({"ok": True, "dir": direction, "items": out[:limit]})


    @app.post("/api/snapshot/<symbol>")
    def api_snapshot(symbol: str):
        market_code = request.args.get("m", "b3")
        try:
            q = market.get_quote(symbol, market_code)
        except MarketDataError as e:
            return jsonify({"ok": False, "error": str(e)}), 502

        company = Company.query.filter_by(symbol=q["symbol"], market=market_code).first()
        if not company:
            company = Company(
                symbol=q["symbol"],
                market=market_code,
                name=q.get("name") or q["symbol"],
                currency=q.get("currency"),
            )
            db.session.add(company)
            db.session.commit()

        ts = datetime.utcnow()
        close = q.get("price")
        if close is None:
            return jsonify({"ok": False, "error": "Preço indisponível."}), 400

        db.session.add(PricePoint(company_id=company.id, ts=ts, close=float(close)))
        db.session.commit()
        return jsonify({"ok": True, "saved": True})

    return app


if __name__ == "__main__":
    create_app().run(debug=True)