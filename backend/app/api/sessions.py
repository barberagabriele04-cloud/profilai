"""Endpoint per gestione utente/sessione."""

from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import DbSession
from app.schemas.api import SessionCreateResponse, SessionStateResponse
from app.schemas.enums import Block
from app.services.session_repo import get_active_session, get_or_create_user

router = APIRouter(prefix="/api/sessions", tags=["sessions"])


@router.post("", response_model=SessionCreateResponse)
async def create_session(db: AsyncSession = DbSession) -> SessionCreateResponse:
    """Crea (o recupera implicitamente) un utente anonimo. Restituisce user_id."""
    user = await get_or_create_user(db)
    return SessionCreateResponse(user_id=user.user_id, created_at=user.created_at or datetime.now(UTC))


@router.get("/{user_id}", response_model=SessionStateResponse)
async def get_session_state(
    user_id: str, db: AsyncSession = DbSession
) -> SessionStateResponse:
    user = await get_or_create_user(db, user_id=user_id)
    if user.user_id != user_id:
        raise HTTPException(status_code=404, detail="User not found")

    session = await get_active_session(db, user_id)
    if not session:
        return SessionStateResponse(
            user_id=user_id,
            has_active_interview=False,
            blocks_completed=0,
        )
    return SessionStateResponse(
        user_id=user_id,
        has_active_interview=session.is_active,
        current_block=session.current_block,  # type: ignore[arg-type]
        current_section=session.current_section,
        blocks_completed=session.blocks_completed,
        domain=session.domain,
        last_active_at=session.last_active_at,
    )
