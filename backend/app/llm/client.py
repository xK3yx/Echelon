"""
Async httpx wrapper for the Groq chat-completions API.

All calls log: model, message count, temperature, max_tokens, latency,
prompt/completion token counts, and validation outcome (set by callers).
Never fabricates output — raises GroqError when the key is missing or the
API returns a non-200 status.
"""

import logging
import re
import time

import httpx

from app.config import settings

# uvicorn configures this logger, so each request and its token counts are in the server log.
logger = logging.getLogger("uvicorn.error")

_BASE_URL = "https://api.groq.com/openai/v1"


# Reasoning models spend completion tokens on hidden reasoning before they
# answer. Without headroom, a small max_tokens budget can be used up entirely
# by reasoning and return an empty answer, so keep reasoning short and add room.
_REASONING_HEADROOM = 1024


def _model_options(model: str, max_tokens: int) -> dict:
    if model.startswith("openai/gpt-oss"):
        return {"max_tokens": max_tokens + _REASONING_HEADROOM, "reasoning_effort": "low"}
    if model.startswith("qwen/qwen3"):
        return {"max_tokens": max_tokens + _REASONING_HEADROOM, "reasoning_effort": "none"}
    return {"max_tokens": max_tokens}


# A model that used up its allowance for the day is left alone for this long.
_DAILY_SKIP_S = 15 * 60
_DAILY_LIMIT = re.compile(r"per day|\((?:RPD|TPD)\)")
_skip_until: dict[str, float] = {}
_clock = time.monotonic  # swapped out in tests


def reset_daily_limits() -> None:
    _skip_until.clear()


def _candidates(model: str) -> list[str]:
    """The models to try, in order. A model in GROQ_FALLBACK_MODELS is backed up by the others
    listed there, leaving out any that hit its daily limit. When all of them have, only the
    requested one is tried, and its 429 is the answer."""
    group = [m.strip() for m in settings.groq_fallback_models.split(",") if m.strip()]
    if model not in group:
        return [model]
    ordered = [model, *(m for m in group if m != model)]
    now = _clock()
    return [m for m in ordered if _skip_until.get(m, 0.0) <= now] or [model]


async def _post(payload: dict) -> httpx.Response:
    async with httpx.AsyncClient(timeout=60.0) as client:
        return await client.post(
            f"{_BASE_URL}/chat/completions",
            headers={
                "Authorization": f"Bearer {settings.groq_api_key}",
                "Content-Type": "application/json",
            },
            json=payload,
        )


class GroqError(Exception):
    def __init__(self, status_code: int, message: str, code: str | None = None) -> None:
        self.status_code = status_code
        self.code = code  # Groq's own error code, e.g. "json_validate_failed"
        super().__init__(message)


def _error_code(resp: httpx.Response) -> str | None:
    try:
        return resp.json()["error"]["code"]
    except (ValueError, KeyError, TypeError):
        return None


async def chat_completion(
    *,
    model: str,
    messages: list[dict],
    temperature: float,
    max_tokens: int,
    response_format: dict | None = None,
) -> dict:
    """
    Sends a single chat-completion request to Groq and returns the raw
    parsed response dict (the full API envelope, not just the content string). On a 429
    the other text model is tried straight away (see `_candidates`).

    Raises:
        GroqError(400, ...) — GROQ_API_KEY not configured
        GroqError(status, ...) — non-200 HTTP response from Groq
        httpx.TimeoutException — request timed out (caller decides retry)
    """
    if not settings.groq_api_key:
        raise GroqError(
            400,
            "GROQ_API_KEY is not configured. Set it in your .env file.",
        )

    for candidate in _candidates(model):
        payload: dict = {
            "model": candidate,
            "messages": messages,
            "temperature": temperature,
            **_model_options(candidate, max_tokens),
        }
        if response_format:
            payload["response_format"] = response_format

        logger.info(
            "groq_request | model=%s | messages=%d | temperature=%.2f | max_tokens=%d",
            candidate,
            len(messages),
            temperature,
            payload["max_tokens"],
        )

        t0 = time.monotonic()
        resp = await _post(payload)
        elapsed = time.monotonic() - t0
        if resp.status_code == 200:
            break

        logger.error(
            "groq_error | model=%s | status=%d | body=%.500s",
            candidate,
            resp.status_code,
            resp.text,
        )
        if resp.status_code != 429:
            break
        if _DAILY_LIMIT.search(resp.text):
            _skip_until[candidate] = _clock() + _DAILY_SKIP_S

    if resp.status_code != 200:
        raise GroqError(
            resp.status_code, f"Groq API returned {resp.status_code}", _error_code(resp)
        )

    data = resp.json()
    # Callers index choices[0].message.content directly; normalise a null
    # content (possible when a reasoning model runs out of tokens) to "".
    for choice in data.get("choices", []):
        message = choice.get("message") or {}
        if message.get("content") is None:
            message["content"] = ""
    usage = data.get("usage", {})
    logger.info(
        "groq_response | model=%s | latency=%.2fs | prompt_tokens=%s | completion_tokens=%s",
        payload["model"],
        elapsed,
        usage.get("prompt_tokens", "?"),
        usage.get("completion_tokens", "?"),
    )

    return data
