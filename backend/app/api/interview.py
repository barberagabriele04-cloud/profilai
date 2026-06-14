"""Endpoint per il colloquio: start/message/pause/resume."""

import logging

from fastapi import APIRouter, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import DbSession, UserLlmClientDep
from app.core.settings import settings
from app.llm.budget import BudgetExceeded
from app.llm.client import LLMClient, SystemBlock
from app.llm.prompt_builder import build_interview_system_blocks
from app.schemas.api import (
    InterviewStartResponse,
    MessageRequest,
    MessageResponse,
    PauseResponse,
)
from app.services.interview_service import process_user_turn
from app.services.session_repo import (
    append_turn,
    create_session,
    get_active_session,
    get_or_create_user,
    load_registry,
    save_registry,
)
from app.services.state_summary import build_state_summary

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/interview", tags=["interview"])


@router.post("/{user_id}/start", response_model=InterviewStartResponse)
async def start_interview(
    user_id: str,
    db: AsyncSession = DbSession,
    client: LLMClient = UserLlmClientDep,
) -> InterviewStartResponse:
    """Inizia (o riprende) un colloquio.

    Se esiste già una sessione attiva, la riprende e produce un messaggio di ripresa.
    Se non esiste, ne crea una e produce il saluto di apertura del Blocco 1.
    """
    user = await get_or_create_user(db, user_id=user_id)

    session = await get_active_session(db, user.user_id)
    is_resumption = session is not None
    if not session:
        session = await create_session(db, user_id=user.user_id)

    registry = load_registry(session)
    is_first_turn_ever = not session.conversation_log

    # Crea il primo messaggio assistant senza un input utente: usiamo system_prompt
    # con flag is_first_turn_ever per pilotare il saluto.
    system_blocks = build_interview_system_blocks(
        current_block=registry.current_block,
        domain=registry.domain,
        previous_summaries=registry.block_summaries,
        conversation_summary=session.conversation_summary,
        is_first_turn_ever=is_first_turn_ever,
    )
    primer = (
        "Apri il colloquio salutando l'utente come da istruzioni del system prompt."
        if is_first_turn_ever
        else f"Riprendi il colloquio dal Blocco {registry.current_block}. Saluta brevemente in 1-2 frasi e poni la prima domanda di questo blocco."
    )
    response = await client.complete(
        messages=[{"role": "user", "content": primer}],
        system_blocks=system_blocks,
        model=settings.model_interview,
        purpose="interview",
        max_tokens=400,
        temperature=0.5,
        db_session=db,
        user_id=user.user_id,
        session_id=session.session_id,
    )
    assistant_text = response.text.strip()

    append_turn(session, role="assistant", content=assistant_text)
    save_registry(session, registry)
    await db.flush()

    return InterviewStartResponse(
        session_id=session.session_id,
        block=registry.current_block,
        assistant_message=assistant_text,
        is_resumption=is_resumption,
    )


@router.post("/{user_id}/message", response_model=MessageResponse)
async def post_message(
    user_id: str,
    payload: MessageRequest,
    db: AsyncSession = DbSession,
    client: LLMClient = UserLlmClientDep,
) -> MessageResponse:
    session = await get_active_session(db, user_id)
    if not session:
        raise HTTPException(status_code=404, detail="No active interview session. Call /start first.")

    try:
        result = await process_user_turn(
            db=db, client=client, session=session, user_message=payload.content
        )
    except BudgetExceeded as exc:
        logger.error(str(exc))
        raise HTTPException(
            status_code=402,
            detail=(
                f"Budget per il colloquio superato ({exc.current_usd:.2f}$ ≥ {exc.limit_usd:.2f}$). "
                "Audit del setup di caching o aumento della soglia richiesto."
            ),
        ) from exc

    await db.flush()
    return MessageResponse(
        assistant_message=result.assistant_message,
        turn_number=result.turn_number,
        block=result.block,
        section=result.section,
        block_completed=result.block_completed,
        mini_summary=result.mini_summary,
        next_choice_prompt=result.next_choice_prompt,
        interview_completed=result.interview_completed,
    )


@router.post("/{user_id}/pause", response_model=PauseResponse)
async def pause_interview(user_id: str, db: AsyncSession = DbSession) -> PauseResponse:
    session = await get_active_session(db, user_id)
    if not session:
        raise HTTPException(status_code=404, detail="No active interview session.")

    registry = load_registry(session)
    summary = build_state_summary(registry)
    return PauseResponse(state_summary_markdown=summary)


@router.post("/{user_id}/resume", response_model=InterviewStartResponse)
async def resume_interview(
    user_id: str,
    db: AsyncSession = DbSession,
    client: LLMClient = UserLlmClientDep,
) -> InterviewStartResponse:
    """Alias di /start con semantica esplicita di ripresa."""
    return await start_interview(user_id=user_id, db=db, client=client)
