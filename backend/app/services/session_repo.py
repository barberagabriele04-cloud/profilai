"""Repository per InterviewSession: lettura/scrittura con encryption trasparente
del ProfileRegistry serializzato in profile_registry_encrypted.
"""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import InterviewSession, User
from app.schemas.registry import ProfileRegistry
from app.utils.crypto import decrypt_str, encrypt_str


async def get_or_create_user(db: AsyncSession, user_id: str | None = None) -> User:
    if user_id:
        existing = await db.get(User, user_id)
        if existing:
            existing.last_active = datetime.now(UTC)
            return existing
    new_id = user_id or str(uuid.uuid4())
    user = User(user_id=new_id)
    db.add(user)
    await db.flush()
    return user


async def get_active_session(db: AsyncSession, user_id: str) -> InterviewSession | None:
    stmt = (
        select(InterviewSession)
        .where(InterviewSession.user_id == user_id, InterviewSession.is_active.is_(True))
        .order_by(InterviewSession.started_at.desc())
        .limit(1)
    )
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def create_session(
    db: AsyncSession,
    *,
    user_id: str,
    domain: str | None = None,
) -> InterviewSession:
    registry = ProfileRegistry(
        user_id=user_id,
        domain=domain,
        current_block=1,
        started_at=datetime.now(UTC),
        last_active_at=datetime.now(UTC),
    )
    session = InterviewSession(
        session_id=str(uuid.uuid4()),
        user_id=user_id,
        domain=domain,
        current_block=1,
        current_section=None,
        blocks_completed=0,
        profile_registry_encrypted=encrypt_str(registry.model_dump_json()),
        conversation_log=[],
        conversation_summary=None,
        is_active=True,
    )
    db.add(session)
    await db.flush()
    return session


def load_registry(session: InterviewSession) -> ProfileRegistry:
    return ProfileRegistry.model_validate_json(
        decrypt_str(session.profile_registry_encrypted)
    )


def save_registry(session: InterviewSession, registry: ProfileRegistry) -> None:
    """Mutates session.profile_registry_encrypted with the new encrypted blob.

    Also syncs the denormalized fields (current_block, blocks_completed, domain,
    current_section, completed_at) for fast queries.
    """
    session.profile_registry_encrypted = encrypt_str(registry.model_dump_json())
    session.current_block = registry.current_block
    session.current_section = registry.current_section
    session.blocks_completed = registry.blocks_completed
    if registry.domain:
        session.domain = registry.domain
    session.last_active_at = datetime.now(UTC)
    if registry.completed_at:
        session.completed_at = registry.completed_at
        session.is_active = False


def append_turn(
    session: InterviewSession,
    *,
    role: str,
    content: str,
    turn_number: int | None = None,
) -> None:
    """Append a turn to conversation_log. Manca trigger compressione — quello è
    a carico del service che lo chiama (perché serve l'LLMClient)."""

    log: list[dict[str, Any]] = list(session.conversation_log or [])
    entry: dict[str, Any] = {
        "role": role,
        "content": content,
        "timestamp": datetime.now(UTC).isoformat(),
    }
    if turn_number is not None:
        entry["turn_number"] = turn_number
    log.append(entry)
    session.conversation_log = log


def count_user_turns(session: InterviewSession) -> int:
    return sum(1 for t in (session.conversation_log or []) if t.get("role") == "user")


def recent_turns_for_extraction(session: InterviewSession, n: int = 6) -> list[dict[str, Any]]:
    """Ultimi N turni (alternati user/assistant) per F3."""
    log = list(session.conversation_log or [])
    return log[-n:]


def to_messages(session: InterviewSession) -> list[dict[str, Any]]:
    """Converte conversation_log nel formato `messages` dell'API Anthropic."""
    msgs = []
    for t in session.conversation_log or []:
        role = t.get("role")
        if role in ("user", "assistant"):
            msgs.append({"role": role, "content": t["content"]})
    return msgs
