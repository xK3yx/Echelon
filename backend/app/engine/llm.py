"""Minimal LLM interface for the engine: the model may only pick from supplied candidates."""

from __future__ import annotations

from typing import Protocol

from app.config import settings
from app.llm.client import chat_completion


class LlmClient(Protocol):
    async def complete(
        self,
        messages: list[dict],
        *,
        max_tokens: int,
        temperature: float,
        json_mode: bool = False,
    ) -> str: ...


class GroqLlm:
    """LlmClient backed by the Groq extraction model."""

    async def complete(
        self,
        messages: list[dict],
        *,
        max_tokens: int,
        temperature: float,
        json_mode: bool = False,
    ) -> str:
        data = await chat_completion(
            model=settings.groq_model_extraction,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            response_format={"type": "json_object"} if json_mode else None,
        )
        return data["choices"][0]["message"]["content"]


def llm_or_none() -> LlmClient | None:
    """None when the Groq key is missing or a placeholder."""
    if settings.groq_key_problem() is not None:
        return None
    return GroqLlm()
