from __future__ import annotations

from datetime import datetime
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


class Company(db.Model):
    __tablename__ = "companies"

    id = db.Column(db.Integer, primary_key=True)
    symbol = db.Column(db.String(16), nullable=False)
    market = db.Column(db.String(8), nullable=False, default="b3")  # b3 | us | ...
    name = db.Column(db.String(160), nullable=False)
    currency = db.Column(db.String(8), nullable=True)

    __table_args__ = (
        db.UniqueConstraint("symbol", "market", name="uq_company_symbol_market"),
    )


class WatchlistItem(db.Model):
    __tablename__ = "watchlist_items"

    id = db.Column(db.Integer, primary_key=True)
    company_id = db.Column(db.Integer, db.ForeignKey("companies.id"), nullable=False, unique=True)
    added_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    company = db.relationship("Company", backref=db.backref("watchlist_item", uselist=False))


class Note(db.Model):
    __tablename__ = "notes"

    id = db.Column(db.Integer, primary_key=True)
    watchlist_item_id = db.Column(db.Integer, db.ForeignKey("watchlist_items.id"), nullable=False)
    text = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    watchlist_item = db.relationship(
        "WatchlistItem",
        backref=db.backref("notes", lazy=True, order_by="Note.created_at.desc()"),
    )


class PricePoint(db.Model):
    __tablename__ = "price_points"

    id = db.Column(db.Integer, primary_key=True)
    company_id = db.Column(db.Integer, db.ForeignKey("companies.id"), nullable=False)
    ts = db.Column(db.DateTime, nullable=False, index=True)
    close = db.Column(db.Float, nullable=False)

    company = db.relationship(
        "Company",
        backref=db.backref("price_points", lazy=True, order_by="PricePoint.ts.desc()"),
    )

class ApiCache(db.Model):
    __tablename__ = "api_cache"

    key = db.Column(db.String(255), primary_key=True)
    payload_json = db.Column(db.Text, nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False, index=True)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)