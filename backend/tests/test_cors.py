from app.config import Settings
from app.main import cors_origins


def test_cors_follows_web_port():
    s = Settings(
        database_url="postgresql+asyncpg://a:b@h/d",
        web_port=3100,
        public_base_url="https://echelon.example/",
    )
    assert cors_origins(s) == [
        "http://localhost:3100",
        "http://127.0.0.1:3100",
        "https://echelon.example",
    ]
