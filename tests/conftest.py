"""Test harness: every test runs against a throwaway SQLite file, never data/marto.db."""

import os
import sqlite3
import tempfile
from pathlib import Path

import pytest

_tmp = Path(tempfile.mkdtemp(prefix="marto-tests-")) / "test.db"
# Must be set before `app` is imported: settings are read at import time.
os.environ["DEBUG"] = "false"
os.environ["RATE_LIMIT_ENABLED"] = "false"  # one test client = one IP; enabled per-test
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{_tmp.as_posix()}"

from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from app.database.base import Base
from app.main import app

assert "marto-tests-" in os.environ["DATABASE_URL"]


@pytest.fixture(scope="session")
def client():
    sync_engine = create_engine(f"sqlite:///{_tmp.as_posix()}")
    Base.metadata.create_all(sync_engine)
    sync_engine.dispose()
    db = sqlite3.connect(_tmp)
    db.execute(
        "INSERT INTO domains (name, slug, is_active) VALUES ('Test Domain', 'test-domain', 1)"
    )
    db.commit()
    db.close()
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="session")
def sql():
    """Read/write helper for assertions and direct data setup on the temp DB."""

    def run(query, params=()):
        con = sqlite3.connect(_tmp)
        try:
            rows = con.execute(query, params).fetchall()
            con.commit()
            return rows
        finally:
            con.close()

    return run
