from __future__ import annotations

import json
from datetime import datetime, timedelta
from typing import Any, Optional

from models import db, ApiCache


class CacheStore:
    def get(self, key: str) -> Optional[Any]:
        row = ApiCache.query.filter_by(key=key).first()
        if not row:
            return None
        if datetime.utcnow() > row.expires_at:
            db.session.delete(row)
            db.session.commit()
            return None
        return json.loads(row.payload_json)

    def set(self, key: str, value: Any, ttl_seconds: int) -> None:
        expires = datetime.utcnow() + timedelta(seconds=ttl_seconds)
        payload = json.dumps(value, ensure_ascii=False)
        row = ApiCache.query.filter_by(key=key).first()
        if row:
            row.payload_json = payload
            row.expires_at = expires
            row.updated_at = datetime.utcnow()
        else:
            row = ApiCache(key=key, payload_json=payload, expires_at=expires, updated_at=datetime.utcnow())
            db.session.add(row)
        db.session.commit()