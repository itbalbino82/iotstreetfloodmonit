import logging
import os

import pytest
from fastapi.testclient import TestClient

from middleware.store import MemoryStore, PgStore, set_store

logging.disable(logging.CRITICAL)


@pytest.fixture()
def client(monkeypatch):
    """Usa MemoryStore; com TEST_DATABASE_URL roda a mesma suíte contra PostgreSQL real."""
    monkeypatch.setenv("DEMO_SEED", "0")
    monkeypatch.delenv("INGEST_API_KEY", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    dsn = os.getenv("TEST_DATABASE_URL")
    if dsn:
        store = PgStore(dsn)
        store._q("truncate alertas, leituras restart identity")
    else:
        store = MemoryStore()
    set_store(store)
    from webapp.main import app

    with TestClient(app) as c:
        yield c
    set_store(None)
