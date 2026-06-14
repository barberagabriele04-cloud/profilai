"""Test integrazione del flusso colloquio con un LLM fake."""

from __future__ import annotations

import pytest
import pytest_asyncio

from app.schemas.registry import ProfileRegistry
from app.services.interview_service import process_user_turn
from app.services.session_repo import create_session, get_or_create_user, load_registry


@pytest_asyncio.fixture
async def session_in_db(db):
    user = await get_or_create_user(db)
    session = await create_session(db, user_id=user.user_id)
    await db.flush()
    return session


@pytest.mark.asyncio
async def test_first_turn_appends_to_log(db, session_in_db, fake_llm):
    fake_llm.get_response = lambda **kw: "Ok, capito. Da quanto tempo ti dedichi a questo?"

    result = await process_user_turn(
        db=db, client=fake_llm, session=session_in_db,
        user_message="Studio diritto privato per l'esame universitario.",
    )
    await db.flush()
    assert result.assistant_message
    assert result.turn_number == 1
    assert session_in_db.conversation_log
    # log contiene user + assistant
    roles = [t["role"] for t in session_in_db.conversation_log]
    assert "user" in roles and "assistant" in roles


@pytest.mark.asyncio
async def test_response_regenerated_if_banlist_detected(db, session_in_db, fake_llm):
    """Se la prima risposta contiene la banlist, il service rigenera."""
    responses = iter([
        "Vediamo la tua metacognizione. Da quanto studi?",  # banlist → fallirà
        "Capito, e da quanto tempo ci stai dietro?",        # valida
    ])
    fake_llm.get_response = lambda **kw: next(responses)

    result = await process_user_turn(
        db=db, client=fake_llm, session=session_in_db,
        user_message="Studio diritto.",
    )
    await db.flush()
    # Sono state fatte 2 chiamate (purpose='interview' poi 'regenerate')
    purposes = [c.get("purpose") for c in fake_llm.calls]
    assert "interview" in purposes
    assert "regenerate" in purposes
    # La risposta finale non contiene la banlist
    assert "metacognizione" not in result.assistant_message.lower()


@pytest.mark.asyncio
async def test_extraction_triggered_every_3_user_turns(db, session_in_db, fake_llm):
    """Dopo il 3° turno utente, viene chiamato Haiku per estrazione."""
    fake_llm.get_response = lambda **kw: {
        "section_id": "0",
        "data": {"domain": "diritto"},
        "confidence": "media",
        "section_completed": False,
    } if kw.get("tool_choice") else "Ok. Quando?"

    for i in range(3):
        await process_user_turn(
            db=db, client=fake_llm, session=session_in_db,
            user_message=f"Risposta {i + 1}",
        )
    await db.flush()

    purposes = [c.get("purpose") for c in fake_llm.calls]
    assert "extraction" in purposes


@pytest.mark.asyncio
async def test_no_extraction_before_3rd_turn(db, session_in_db, fake_llm):
    fake_llm.get_response = lambda **kw: {
        "section_id": "0", "data": {}, "confidence": "bassa", "section_completed": False
    } if kw.get("tool_choice") else "Ok. Quando?"

    for i in range(2):
        await process_user_turn(
            db=db, client=fake_llm, session=session_in_db,
            user_message=f"Risposta {i + 1}",
        )
    await db.flush()
    purposes = [c.get("purpose") for c in fake_llm.calls]
    assert "extraction" not in purposes


@pytest.mark.asyncio
async def test_mini_summary_triggers_block_advance(db, session_in_db, fake_llm):
    """Se il modello produce un riassunto di fine blocco, il blocco avanza."""
    summary_text = """📋 RIASSUNTO BLOCCO 1 — Punto di partenza
Studi diritto da 8 mesi, 18 ore/sett.
🟢 Cosa è emerso: ti orienti tra le procedure.
🟡 Cosa vorrei capire meglio: i collegamenti tra istituti.

Vuoi:
a) andare avanti col Blocco 2
b) una pausa breve
c) fermarci e riprendere un'altra volta?"""

    fake_llm.get_response = lambda **kw: (
        {"section_id": "0", "data": {}, "confidence": "alta", "section_completed": True}
        if kw.get("tool_choice")
        else summary_text
    )

    result = await process_user_turn(
        db=db, client=fake_llm, session=session_in_db,
        user_message="ok",
    )
    await db.flush()

    assert result.mini_summary is not None
    assert "RIASSUNTO BLOCCO 1" in result.mini_summary
    assert result.next_choice_prompt is not None
    assert result.block_completed is True

    reg = load_registry(session_in_db)
    assert reg.current_block == 2
    assert reg.blocks_completed == 1
