import pytest

from app.config import Settings, load_settings

DB = "postgresql+asyncpg://a:b@h/d"


def test_strips_crlf_and_whitespace(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", DB + "\r")
    monkeypatch.setenv("GROQ_API_KEY", " gsk_abc\r\n")
    s = load_settings()
    assert s.groq_api_key == "gsk_abc"
    assert s.database_url.endswith("/d")


def test_reads_env_file_with_utf8_bom(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_bytes(("﻿DATABASE_URL=" + DB + "\r\nGROQ_API_KEY=gsk_x\r\n").encode("utf-8"))
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.chdir(tmp_path)
    s = load_settings()
    # The BOM sits on the first key; it must be read, not silently dropped.
    assert s.database_url == DB
    assert s.groq_api_key == "gsk_x"


def test_missing_database_url_lists_variable(monkeypatch, tmp_path):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit) as exc:
        load_settings()
    msg = str(exc.value)
    assert "Echelon: fix these in your .env file:" in msg
    assert "DATABASE_URL" in msg


def test_invalid_value_names_variable(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", DB)
    monkeypatch.setenv("COURSE_CACHE_TTL_DAYS", "soon")
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit) as exc:
        load_settings()
    assert "COURSE_CACHE_TTL_DAYS" in str(exc.value)


def test_placeholder_key_is_named():
    s = Settings(database_url=DB, groq_api_key="your_groq_api_key_here")
    assert "example value" in s.groq_key_problem()


def test_empty_key_is_named():
    s = Settings(database_url=DB, groq_api_key="  ")
    assert s.groq_key_problem() == (
        "GROQ_API_KEY is empty. Get a key at https://console.groq.com/keys and paste it into .env"
    )


def test_real_key_has_no_problem():
    assert Settings(database_url=DB, groq_api_key="gsk_real").groq_key_problem() is None


def test_ports_default_and_both_forms(monkeypatch):
    for k in ("ECHELON_WEB_PORT", "ECHELON_API_PORT"):
        monkeypatch.delenv(k, raising=False)
    s = Settings(database_url=DB)
    assert (s.web_port, s.api_port) == (3000, 8000)
    # by field name (constructor)
    s = Settings(database_url=DB, web_port=3100, api_port=8100)
    assert (s.web_port, s.api_port) == (3100, 8100)
    # by env var
    monkeypatch.setenv("ECHELON_WEB_PORT", "3200")
    monkeypatch.setenv("ECHELON_API_PORT", "8200")
    s = Settings(database_url=DB)
    assert (s.web_port, s.api_port) == (3200, 8200)


def test_empty_web_port_falls_back_to_default(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", DB)
    monkeypatch.setenv("GROQ_API_KEY", "gsk_x")
    monkeypatch.setenv("ECHELON_WEB_PORT", "")
    assert load_settings().web_port == 3000


def test_empty_groq_key_still_reported(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", DB)
    monkeypatch.setenv("GROQ_API_KEY", "")
    assert "GROQ_API_KEY is empty" in load_settings().groq_key_problem()


def test_empty_database_url_still_reported_missing(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", "")
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit) as exc:
        load_settings()
    assert "DATABASE_URL" in str(exc.value)
