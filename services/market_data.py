from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple
from services.cache_store import CacheStore
import requests

try:
    import yfinance as yf
except Exception:  # pragma: no cover
    yf = None


class MarketDataError(RuntimeError):
    pass


@dataclass
class CacheItem:
    value: Any
    expires_at: float


class TTLCache:
    def __init__(self, ttl_seconds: int = 15):
        self.ttl = ttl_seconds
        self._store: Dict[str, CacheItem] = {}

    def get(self, key: str) -> Optional[Any]:
        item = self._store.get(key)
        if not item:
            return None
        if time.time() > item.expires_at:
            self._store.pop(key, None)
            return None
        return item.value

    def set(self, key: str, value: Any, ttl_seconds: Optional[int] = None) -> None:
        ttl = ttl_seconds if ttl_seconds is not None else self.ttl
        self._store[key] = CacheItem(value=value, expires_at=time.time() + ttl)


class MarketData:
    """
    MVP: yfinance (rápido para protótipo).
    Em produção, troque por provedor oficial/licenciado.
    """

    def __init__(self) -> None:
        self.cache = TTLCache(ttl_seconds=20)
        self.store = CacheStore()

    def normalize_symbol(self, symbol: str, market: str) -> str:
        s = (symbol or "").strip().upper()
        m = (market or "b3").strip().lower()

        if not s:
            raise MarketDataError("Símbolo vazio.")

        # B3 no Yahoo costuma usar .SA
        if m == "b3" and not s.endswith(".SA"):
            return f"{s}.SA"

        return s

    def get_usdbrl(self) -> Dict[str, Any]:
        cached = self.cache.get("usdbrl")
        if cached:
            return cached

        url = "https://economia.awesomeapi.com.br/json/last/USD-BRL"
        try:
            r = requests.get(url, timeout=8)
            r.raise_for_status()
            payload = r.json().get("USDBRL")
            if not payload:
                raise MarketDataError("Resposta inesperada do provedor de câmbio.")

            bid = float(payload["bid"])
            pct = float(payload.get("pctChange", 0.0))
            ts = payload.get("create_date")
            out = {"pair": "USD/BRL", "rate": bid, "pctChange": pct, "timestamp": ts}
            self.cache.set("usdbrl", out, ttl_seconds=30)
            return out
        except requests.RequestException as e:
            raise MarketDataError(f"Falha ao consultar câmbio: {e}") from e
        except (KeyError, ValueError, TypeError) as e:
            raise MarketDataError("Falha ao interpretar resposta de câmbio.") from e

    def get_quote(self, symbol: str, market: str = "b3") -> Dict[str, Any]:
        if yf is None:
            raise MarketDataError("Dependência 'yfinance' não instalada.")

        norm = self.normalize_symbol(symbol, market)
        cache_key = f"quote:{market}:{norm}"

        cached = self.cache.get(cache_key)
        if cached:
            return cached

        persisted = self.store.get(cache_key)
        if persisted:
            self.cache.set(cache_key, persisted, ttl_seconds=10)  # aquece RAM
            return persisted

        try:
            t = yf.Ticker(norm)

            fi = getattr(t, "fast_info", {}) or {}
            last = fi.get("last_price")
            prev = fi.get("previous_close")
            currency = fi.get("currency")

            name = None
            try:
                info = t.get_info()
                name = info.get("shortName") or info.get("longName")
                currency = currency or info.get("currency")
            except Exception:
                name = None

            hist = t.history(period="1d", interval="5m")
            if hist is not None and not hist.empty:
                open_ = float(hist["Open"].iloc[0])
                high = float(hist["High"].max())
                low = float(hist["Low"].min())
                volume = float(hist["Volume"].sum())
                last = float(hist["Close"].iloc[-1]) if last is None else float(last)
            else:
                open_ = high = low = volume = None

            if last is None:
                raise MarketDataError("Preço indisponível para o ativo informado.")

            if prev is None and hist is not None and not hist.empty:
                prev = float(hist["Close"].iloc[0])

            change = None
            change_pct = None
            if prev:
                change = float(last) - float(prev)
                change_pct = (change / float(prev)) * 100.0

            out = {
                "symbol": symbol.strip().upper(),
                "market": market,
                "provider_symbol": norm,
                "name": name or symbol.strip().upper(),
                "currency": currency,
                "price": float(last),
                "change": float(change) if change is not None else None,
                "changePct": float(change_pct) if change_pct is not None else None,
                "open": open_,
                "high": high,
                "low": low,
                "previousClose": float(prev) if prev is not None else None,
                "volume": volume,
            }

            self.cache.set(cache_key, out, ttl_seconds=10)
            self.store.set(cache_key, out, ttl_seconds=60)
            return out

        except MarketDataError:
            raise
        except Exception as e:
            raise MarketDataError(f"Falha ao consultar ativo '{symbol}'.") from e

    def _range_to_params(self, range_code: str) -> Tuple[str, str]:
        r = (range_code or "1d").lower()
        if r == "1d":
            return "1d", "5m"
        if r == "5d":
            return "5d", "15m"
        if r == "1m":
            return "1mo", "1d"
        if r == "6m":
            return "6mo", "1d"
        if r == "ytd":
            return "ytd", "1d"
        if r == "1y":
            return "1y", "1d"
        if r == "5y":
            return "5y", "1wk"
        return "1d", "5m"

    def get_history(self, symbol: str, market: str = "b3", range_code: str = "1d") -> Dict[str, Any]:
        if yf is None:
            raise MarketDataError("Dependência 'yfinance' não instalada.")

        norm = self.normalize_symbol(symbol, market)
        period, interval = self._range_to_params(range_code)
        cache_key = f"hist:{market}:{norm}:{period}:{interval}"

        cached = self.cache.get(cache_key)
        if cached:
            return cached

        persisted = self.store.get(cache_key)
        if persisted:
            self.cache.set(cache_key, persisted, ttl_seconds=15)
            return persisted

        try:
            t = yf.Ticker(norm)
            hist = t.history(period=period, interval=interval)

            if (hist is None or hist.empty) and (range_code or "").lower() == "1d":
                hist = t.history(period="5d", interval="5m")

            if hist is None or hist.empty:
                raise MarketDataError("Histórico indisponível para este range.")
            
            points: List[Dict[str, Any]] = []
            for idx, row in hist.iterrows():
                ts = idx.to_pydatetime().isoformat()
                points.append({"t": ts, "close": float(row.get("Close"))})

            out = {
                "symbol": symbol.strip().upper(),
                "market": market,
                "range": range_code,
                "period": period,
                "interval": interval,
                "points": points,
            }

            # salva nos caches
            self.cache.set(cache_key, out, ttl_seconds=15)
            self.store.set(cache_key, out, ttl_seconds=60)  # pode subir p/ 120–300s se quiser
            return out

        except MarketDataError:
            raise
        except Exception as e:
            raise MarketDataError(f"Falha ao consultar ativo '{symbol}': {e!r}") from e