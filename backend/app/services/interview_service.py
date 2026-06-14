"""Orchestratore del colloquio: gestione di un singolo turno utente.

Flusso di un turno:
  1. Append turno utente al conversation_log
  2. (Se buffer ≥ 15) compressione Haiku dei turni più vecchi
  3. Build system blocks (rules cacheable + block-specific cacheable + non-cacheable)
  4. Chiamata Sonnet con prompt caching attivo
  5. Validazione hard-coded (response_check)
     - se fallisce: una rigenerazione con feedback (max 1 retry per non esplodere costi)
  6. Append turno assistant
  7. Trigger F3 se turn % 3 == 0 oppure se il turno corrente chiude una sezione
  8. Merge ExtractionResult nel registry
  9. Avanza il blocco se tutte le sezioni del blocco corrente sono completate
 10. Salva registry crittato
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.settings import settings
from app.db.models import InterviewSession
from app.llm.budget import assert_under_budget
from app.llm.client import LLMClient
from app.llm.extraction import extract_from_turns
from app.llm.prompt_builder import build_interview_system_blocks
from app.llm.response_check import check_response
from app.llm.sliding_window import compress_oldest_turns, should_compress
from app.schemas.enums import Block
from app.schemas.registry import BlockSummary, ProfileRegistry
from app.services.registry_merge import (
    advance_block_if_completed,
    apply_extraction,
    should_run_extraction,
)
from app.services.session_repo import (
    append_turn,
    count_user_turns,
    load_registry,
    recent_turns_for_extraction,
    save_registry,
    to_messages,
)

logger = logging.getLogger(__name__)

MAX_REGENERATION_RETRIES = 1


@dataclass
class TurnResult:
    assistant_message: str
    turn_number: int
    block: Block
    section: str | None
    block_completed: bool
    mini_summary: str | None
    next_choice_prompt: str | None
    interview_completed: bool = False


async def process_user_turn(
    *,
    db: AsyncSession,
    client: LLMClient,
    session: InterviewSession,
    user_message: str,
) -> TurnResult:
    """Esegue un turno completo. Mutates `session` in place — il caller deve commitarlo."""

    # Budget guard
    await assert_under_budget(db, session.session_id)

    registry = load_registry(session)

    user_turn_number = count_user_turns(session) + 1
    append_turn(session, role="user", content=user_message, turn_number=user_turn_number)

    # Sliding window compression
    if should_compress(session.conversation_log):
        new_log, new_summary = await compress_oldest_turns(
            client=client,
            conversation_log=session.conversation_log,
            existing_summary=session.conversation_summary,
            domain=registry.domain,
            block_number=registry.current_block,
            db_session=db,
            user_id=session.user_id,
            session_id=session.session_id,
        )
        session.conversation_log = new_log
        session.conversation_summary = new_summary

    is_first_turn_ever = user_turn_number == 1 and registry.current_block == 1

    assistant_text = await _generate_with_check(
        client=client,
        registry=registry,
        session=session,
        db=db,
        is_first_turn_ever=is_first_turn_ever,
    )

    append_turn(session, role="assistant", content=assistant_text)

    # F3 trigger: ogni 3 turni utente OPPURE se il modello produce un mini-riassunto di fine blocco
    force_extraction = "📋 RIASSUNTO BLOCCO" in assistant_text
    if should_run_extraction(user_turn_number, force=force_extraction):
        try:
            extraction = await extract_from_turns(
                client=client,
                recent_turns=recent_turns_for_extraction(session, n=6),
                current_block=registry.current_block,
                current_section_id=registry.current_section,
                domain=registry.domain,
                force_section_complete_check=force_extraction,
                db_session=db,
                user_id=session.user_id,
                session_id=session.session_id,
            )
            apply_extraction(registry, extraction)
            registry.current_section = extraction.section_id
        except Exception as exc:
            logger.warning("F3 extraction failed at turn %d: %s", user_turn_number, exc)
            # Non bloccare il turno conversazionale: l'estrazione si recupera al prossimo

    # Mini-riassunto: se il modello l'ha appena prodotto, registralo
    mini_summary, next_choice = _split_mini_summary(assistant_text)
    block_completed = False
    if mini_summary:
        registry.block_summaries.append(
            BlockSummary(
                block=registry.current_block,
                summary_text=mini_summary,
                emerged_clearly=[],
                to_deepen=[],
                completed_at=_now_utc(),
            )
        )
        # Mark all sections of current block as completed (deduzione: il modello ha prodotto
        # un riassunto solo se ha esaurito il blocco)
        from app.protocol.blocks import BLOCK_SECTIONS

        for sid in BLOCK_SECTIONS[registry.current_block]:
            snap = registry.sections.get(sid)
            if snap is None:
                from app.schemas.registry import SectionSnapshot

                snap = SectionSnapshot(section_id=sid, completed=True)
            else:
                snap.completed = True
            registry.sections[sid] = snap

        block_completed = advance_block_if_completed(registry, registry.current_block)

    if registry.completed_at:
        session.is_active = False

    save_registry(session, registry)

    return TurnResult(
        assistant_message=assistant_text,
        turn_number=user_turn_number,
        block=registry.current_block,
        section=registry.current_section,
        block_completed=block_completed,
        mini_summary=mini_summary,
        next_choice_prompt=next_choice,
        interview_completed=registry.completed_at is not None,
    )


async def _generate_with_check(
    *,
    client: LLMClient,
    registry: ProfileRegistry,
    session: InterviewSession,
    db: AsyncSession,
    is_first_turn_ever: bool,
) -> str:
    """Chiama Sonnet, valida la risposta, rigenera al massimo MAX_REGENERATION_RETRIES volte
    con feedback se la validazione fallisce."""

    system_blocks = build_interview_system_blocks(
        current_block=registry.current_block,
        domain=registry.domain,
        previous_summaries=registry.block_summaries,
        conversation_summary=session.conversation_summary,
        is_first_turn_ever=is_first_turn_ever,
    )
    messages = to_messages(session)

    response = await client.complete(
        messages=messages,
        system_blocks=system_blocks,
        model=settings.model_interview,
        purpose="interview",
        max_tokens=600,
        temperature=0.7,
        db_session=db,
        user_id=session.user_id,
        session_id=session.session_id,
    )
    text = response.text.strip()

    for attempt in range(MAX_REGENERATION_RETRIES):
        report = check_response(text)
        if report.ok:
            return text
        logger.info(
            "Response check failed (attempt %d): %s. Regenerating...",
            attempt + 1,
            report.violations,
        )
        feedback = report.feedback_message()
        retry_messages = list(messages)
        retry_messages.append({"role": "assistant", "content": text})
        retry_messages.append({"role": "user", "content": feedback})

        response = await client.complete(
            messages=retry_messages,
            system_blocks=system_blocks,
            model=settings.model_interview,
            purpose="regenerate",
            max_tokens=600,
            temperature=0.5,
            db_session=db,
            user_id=session.user_id,
            session_id=session.session_id,
        )
        text = response.text.strip()

    # Even if the final check fails, return what we have (logged for audit).
    final = check_response(text)
    if not final.ok:
        logger.warning(
            "Response still violates protocol after %d retries: %s",
            MAX_REGENERATION_RETRIES,
            final.violations,
        )
    return text


def _split_mini_summary(text: str) -> tuple[str | None, str | None]:
    """Se il messaggio assistant è un mini-riassunto di fine blocco, separa il
    riassunto dalla domanda di scelta a-b-c.
    """
    if "📋 RIASSUNTO BLOCCO" not in text:
        return None, None

    # Trova l'inizio della scelta a-b-c
    import re

    m = re.search(r"\n\s*Vuoi:\s*\n\s*a\)", text)
    if not m:
        # tutto il testo è il riassunto, manca la domanda di check
        return text, None
    summary = text[: m.start()].strip()
    choice = text[m.start() :].strip()
    return summary, choice


def _now_utc():
    from datetime import UTC, datetime

    return datetime.now(UTC)
