from pydantic import AliasChoices, Field, ValidationError, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_EXAMPLE_GROQ_KEY = "your_groq_api_key_here"
_GROQ_KEYS_URL = "https://console.groq.com/keys"


class Settings(BaseSettings):
    database_url: str
    groq_api_key: str = ""
    # Groq retires models periodically (the original Llama 3.x and Llama 4
    # Scout models are gone), so every model is overridable from the env.
    # Smaller model used only for pure formatting/extraction steps (faster, cheaper)
    groq_model_extraction: str = "openai/gpt-oss-20b"
    # Vantage chat (Phase B) — text and vision-capable models
    groq_model_chat: str = "openai/gpt-oss-120b"
    groq_model_chat_vision: str = "qwen/qwen3.8-27b"
    # Text models that back each other up on a rate limit (429). Comma separated; a model not
    # listed has no fallback, so one name alone turns it off.
    groq_fallback_models: str = "openai/gpt-oss-20b,openai/gpt-oss-120b"
    debug: bool = False
    # Resume upload (Phase 3)
    max_upload_size_mb: float = 5.0
    resume_confidence_threshold: float = 0.4
    # Course recommendations (Phase 5) — optional; features degrade gracefully if unset
    youtube_api_key: str = ""
    tavily_api_key: str = ""
    course_cache_ttl_days: int = 30
    # O*NET snapshot loaded on first start; relative paths resolve against the backend dir.
    onet_snapshot_path: str = "data/onet/onet_snapshot.json.gz"
    # Deployment (Phase 11) — production frontend URL, added to CORS allow-list
    public_base_url: str = ""  # e.g. https://echelon.vercel.app
    # A header the hosting edge sets itself and visitors cannot forge (CF-Connecting-IP on
    # Render, which sits behind Cloudflare). Leave empty anywhere without such an edge.
    client_ip_header: str = ""
    # Requests a day that may use the free AI and search quotas (see app/budget.py).
    daily_ai_request_cap: int = 300

    # Host ports (used by compose and the launcher). Settable from the env as
    # ECHELON_WEB_PORT / ECHELON_API_PORT, or by field name in the constructor.
    web_port: int = Field(3000, validation_alias=AliasChoices("ECHELON_WEB_PORT", "web_port"))
    api_port: int = Field(8000, validation_alias=AliasChoices("ECHELON_API_PORT", "api_port"))

    # utf-8-sig drops a BOM that Windows editors add to the first line of .env.
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8-sig",
        extra="ignore",
        env_ignore_empty=True,
    )

    @field_validator("*", mode="before")
    @classmethod
    def _strip_str(cls, v):
        # CRLF .env files leave a trailing carriage return on values; trim stray whitespace too.
        return v.strip() if isinstance(v, str) else v

    def groq_key_problem(self) -> str | None:
        if self.groq_api_key == _EXAMPLE_GROQ_KEY:
            return (
                f"GROQ_API_KEY is still the example value. Get a key at {_GROQ_KEYS_URL} "
                "and paste it into .env"
            )
        if not self.groq_api_key:
            return f"GROQ_API_KEY is empty. Get a key at {_GROQ_KEYS_URL} and paste it into .env"
        return None


def load_settings() -> Settings:
    try:
        return Settings()
    except ValidationError as exc:
        names: list[str] = []
        for err in exc.errors():
            name = str(err["loc"][-1]).upper() if err["loc"] else "SETTINGS"
            if name not in names:
                names.append(name)
        lines = "\n".join(f"  {n}" for n in names)
        raise SystemExit(f"Echelon: fix these in your .env file:\n{lines}") from None


settings = load_settings()
