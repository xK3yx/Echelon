"""
Vantage chat service — orchestrates conversation flow.

Responsibilities:
  1. Load recommendation + profile (the persistent context)
  2. Load chat history (last N turns)
  3. Build the Groq messages payload, including any image attachment
  4. Pick the right model (vision when an image is present, text otherwise)
  5. Call Groq, persist user message + assistant response, return them
"""

from __future__ import annotations

import logging
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.budget import BudgetSpent, try_spend
from app.config import settings
from app.engine.routes import UnknownCareer, build_routes, format_for_context
from app.llm import client as groq
from app.llm.client import GroqError
from app.models.chat import ChatMessage
from app.models.onet import OnetWorkStyle
from app.models.profile import Profile
from app.models.recommendation import Recommendation
from app.services.chat import guard
from app.services.chat.attachments import ProcessedAttachment
from app.services.chat.prompts import (
    VANTAGE_SYSTEM_PROMPT,
    build_attachment_note,
    build_context_block,
)

logger = logging.getLogger(__name__)

# Keep history bounded to control prompt cost; older messages drop off
_MAX_HISTORY_TURNS = 12

# Cap response length so a runaway model doesn't blow tokens
_MAX_RESPONSE_TOKENS = 800


async def load_history(recommendation_id: uuid.UUID, db: AsyncSession) -> list[ChatMessage]:
    """Return ChatMessage rows for *recommendation_id* in chronological order."""
    rows = await db.execute(
        select(ChatMessage)
        .where(ChatMessage.recommendation_id == recommendation_id)
        .order_by(ChatMessage.created_at.asc())
    )
    return list(rows.scalars().all())


async def _load_recommendation_with_profile(
    recommendation_id: uuid.UUID, db: AsyncSession
) -> tuple[Recommendation, Profile]:
    """Load the recommendation + its source profile, or raise ValueError."""
    rec_row = await db.execute(select(Recommendation).where(Recommendation.id == recommendation_id))
    rec = rec_row.scalar_one_or_none()
    if rec is None:
        raise ValueError("recommendation_not_found")

    prof_row = await db.execute(select(Profile).where(Profile.id == rec.profile_id))
    profile = prof_row.scalar_one_or_none()
    if profile is None:
        raise ValueError("profile_not_found")

    return rec, profile


async def _routes_context(
    rec: Recommendation, career_code: str | None, db: AsyncSession
) -> str | None:
    """The Routes in text for the career the user is viewing, when it belongs to this
    recommendation (a shown, reserve or index career); otherwise None."""
    if not career_code:
        return None
    titles = {c["code"]: c["title"] for c in rec.result.get("careers", [])}
    titles.update({e["code"]: e["title"] for e in rec.result.get("reserve_index", [])})
    if career_code not in titles:
        return None
    try:
        routes = await build_routes(career_code, db)
    except UnknownCareer:
        return None
    return format_for_context(routes, titles[career_code])


def _profile_to_dict(profile: Profile, style_names: dict[str, str]) -> dict:
    return {
        "skills": profile.skills,
        "education_level": profile.education_level,
        "riasec": profile.riasec,
        "work_styles": {style_names.get(k, k): v for k, v in profile.work_styles.items()},
    }


def _build_messages(
    *,
    profile: Profile,
    style_names: dict[str, str],
    recommendation: Recommendation,
    history: list[ChatMessage],
    user_text: str,
    attachment: ProcessedAttachment | None,
    career_routes: str | None = None,
) -> tuple[list[dict], bool]:
    """
    Assemble the Groq messages list.

    Returns (messages, has_image). When has_image is True the caller must
    use a vision-capable model.
    """
    profile_dict = _profile_to_dict(profile, style_names)
    context = build_context_block(
        profile_dict, recommendation.result, recommendation.steering or [], career_routes
    )

    messages: list[dict] = [
        {
            "role": "system",
            "content": f"{VANTAGE_SYSTEM_PROMPT}\n\n{context}",
        }
    ]

    # Truncate history to the last N turns
    trimmed = history[-_MAX_HISTORY_TURNS:]
    for m in trimmed:
        # Reattach the doc excerpt note so the LLM still sees what was sent
        prefix = build_attachment_note(m.attachment_kind, m.attachment_name, m.attachment_excerpt)
        messages.append(
            {
                "role": m.role,
                "content": f"{prefix}{m.content}" if prefix else m.content,
            }
        )

    has_image = attachment is not None and attachment.kind == "image"
    user_text_with_doc = user_text
    if attachment and attachment.kind != "image":
        user_text_with_doc = (
            build_attachment_note(attachment.kind, attachment.name, attachment.excerpt) + user_text
        )

    if has_image:
        # Multimodal message: text + inline image (Groq is OpenAI-compatible)
        messages.append(
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": user_text or "Please analyse this image."},
                    {
                        "type": "image_url",
                        "image_url": {"url": attachment.image_data_url},  # type: ignore[union-attr]
                    },
                ],
            }
        )
    else:
        messages.append({"role": "user", "content": user_text_with_doc})

    return messages, has_image


async def send_message(
    *,
    recommendation_id: uuid.UUID,
    user_text: str,
    attachment: ProcessedAttachment | None,
    db: AsyncSession,
    career_code: str | None = None,
) -> ChatMessage:
    """
    Run one chat turn end-to-end.

    Persists the user message, calls Groq, persists the assistant
    response, returns the assistant ChatMessage row.
    """
    rec, profile = await _load_recommendation_with_profile(recommendation_id, db)

    if not await try_spend(db):
        raise BudgetSpent

    history = await load_history(recommendation_id, db)
    career_routes = await _routes_context(rec, career_code, db)
    styles = await db.execute(select(OnetWorkStyle))
    style_names = {w.id: w.name for w in styles.scalars().all()}
    messages, has_image = _build_messages(
        profile=profile,
        style_names=style_names,
        recommendation=rec,
        history=history,
        user_text=user_text,
        attachment=attachment,
        career_routes=career_routes,
    )

    model = settings.groq_model_chat_vision if has_image else settings.groq_model_chat
    logger.info(
        "vantage: rec=%s history=%d attachment=%s vision=%s",
        recommendation_id,
        len(history),
        attachment.kind if attachment else "none",
        has_image,
    )

    try:
        raw = await groq.chat_completion(
            model=model,
            messages=messages,
            temperature=0.5,
            max_tokens=_MAX_RESPONSE_TOKENS,
        )
    except GroqError:
        # Re-raise so the router can return a 502 with a sensible body
        raise

    first_reply = raw["choices"][0]["message"]["content"].strip()

    async def _retry(corrective: str) -> str:
        try:
            retried = await groq.chat_completion(
                model=model,
                messages=[*messages, {"role": "system", "content": corrective}],
                temperature=0.2,
                max_tokens=_MAX_RESPONSE_TOKENS,
            )
            content = retried["choices"][0]["message"]["content"]
            if not isinstance(content, str):
                raise TypeError("retry reply has no text")
            return content
        except Exception:
            # Never fail the turn over the retry; the guard strips the first reply instead
            logger.warning("vantage guard: retry failed", exc_info=True)
            return first_reply

    # A duration is also allowed when its exact phrase is in the data we sent or in the
    # user's own message. Replies are not streamed, so the guard runs on the final text.
    context = build_context_block(
        _profile_to_dict(profile, style_names), rec.result, rec.steering or [], career_routes
    )
    assistant_text = await guard.enforce(
        first_reply,
        guard.allowed_minutes(rec.result),
        _retry,
        context + chr(10) + user_text,
        question=user_text,
    )

    # Persist both messages atomically
    user_msg = ChatMessage(
        recommendation_id=recommendation_id,
        role="user",
        content=user_text,
        attachment_kind=attachment.kind if attachment else None,
        attachment_name=attachment.name if attachment else None,
        attachment_excerpt=attachment.excerpt if attachment else None,
    )
    assistant_msg = ChatMessage(
        recommendation_id=recommendation_id,
        role="assistant",
        content=assistant_text,
    )
    db.add(user_msg)
    db.add(assistant_msg)
    await db.commit()
    await db.refresh(assistant_msg)

    return assistant_msg
