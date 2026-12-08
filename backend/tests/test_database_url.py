"""Neon connection strings work as pasted; the pooled endpoint is refused with a reason."""

import pytest

from app.database import database_target

NEON = "postgresql://u:p%40ss@ep-calm-sun-123.eu-central-1.aws.neon.tech/neondb"


def test_a_neon_url_is_converted_for_asyncpg():
    url, connect_args = database_target(NEON + "?sslmode=require&channel_binding=require")
    assert url.drivername == "postgresql+asyncpg"
    assert dict(url.query) == {}
    assert connect_args == {"ssl": "require"}
    assert url.password == "p@ss" and url.database == "neondb"


def test_the_postgres_scheme_and_stricter_ssl_modes_are_kept():
    url, connect_args = database_target("postgres://u:p@db.example.com/x?sslmode=verify-full")
    assert url.drivername == "postgresql+asyncpg"
    assert connect_args == {"ssl": "verify-full"}


def test_the_local_compose_url_is_unchanged():
    raw = "postgresql+asyncpg://echelon:echelon@postgres:5432/echelon"
    url, connect_args = database_target(raw)
    assert url.render_as_string(hide_password=False) == raw
    assert connect_args == {}


def test_a_pooler_host_is_refused_with_a_readable_error():
    with pytest.raises(SystemExit) as exc:
        database_target(NEON.replace("-123.", "-123-pooler.") + "?sslmode=require")
    message = str(exc.value)
    assert "direct connection string" in message and "-pooler" in message
    assert "p%40ss" not in message and "p@ss" not in message
