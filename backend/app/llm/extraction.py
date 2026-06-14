"""F3 — Estrazione strutturata incrementale con Haiku.

Trigger: ogni 3 turni dell'utente + forzato a fine sezione/blocco.
Modello: claude-haiku-4-5 (1/3 del costo di Sonnet, eccelle in classificazione/estrazione).

Strategia: tool use con un singolo tool `record_extraction` il cui input schema è
volutamente flessibile (oggetti `data` arbitrari), perché lo schema rigido finale è
applicato in F5-step1 (Opus). Qui ci serve solo dato strutturato pulito.

Output: ExtractionResult (Pydantic). Merge nel ProfileRegistry avviene nel service.
"""

import json
from datetime import UTC, datetime
from typing import Any

from app.llm.client import LLMClient, SystemBlock
from app.llm.extraction_hints import get_hints_for_block
from app.protocol.blocks import BLOCK_SECTIONS
from app.core.settings import settings
from app.schemas.enums import Block
from app.schemas.registry import EvidenceItem, ExtractionResult, OpenObservations


EXTRACTION_TOOL: dict[str, Any] = {
    "name": "record_extraction",
    "description": (
        "Registra i dati strutturati estratti dagli ultimi turni di colloquio. "
        "Usa SEMPRE questo tool: è l'unico modo di rispondere."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "section_id": {
                "type": "string",
                "description": "ID della sezione del questionario a cui si riferiscono i dati (es. '0','3','12').",
            },
            "data": {
                "type": "object",
                "description": (
                    "Dati strutturati per questa sezione, secondo gli hint forniti nel system prompt. "
                    "Includi SOLO quanto è stato effettivamente detto o chiaramente deducibile."
                ),
                "additionalProperties": True,
            },
            "confidence": {
                "type": "string",
                "enum": ["alta", "media", "bassa"],
                "description": "Confidenza sui dati estratti. Alta = esempi concreti e datati. Bassa = solo auto-narrazione vaga.",
            },
            "new_evidence": {
                "type": "array",
                "description": "Esempi concreti citati dall'utente in QUESTI turni. Citazioni testuali o parafrasi strette.",
                "items": {
                    "type": "object",
                    "properties": {
                        "section": {"type": "string"},
                        "question_id": {"type": ["string", "null"]},
                        "quote": {"type": "string"},
                    },
                    "required": ["section", "quote"],
                },
            },
            "detected_misconceptions": {
                "type": "array",
                "description": "Possibili misconcezioni rilevate. Solo per la Sezione 1 o quando emergono spontaneamente.",
                "items": {
                    "type": "object",
                    "properties": {
                        "topic": {"type": "string"},
                        "what_user_believes": {"type": "string"},
                        "likely_reality": {"type": "string"},
                        "confidence": {"type": "string", "enum": ["alta", "media", "bassa"]},
                    },
                    "required": ["topic", "what_user_believes", "likely_reality", "confidence"],
                },
            },
            "observations": {
                "type": "object",
                "description": "Note meta-colloquio. Punti da approfondire, possibili contraddizioni, dati non verificati (max 2 rilanci falliti).",
                "properties": {
                    "to_deepen": {"type": "array", "items": {"type": "string"}},
                    "contradictions": {"type": "array", "items": {"type": "string"}},
                    "unverified_data_markers": {"type": "array", "items": {"type": "string"}},
                },
            },
            "section_completed": {
                "type": "boolean",
                "description": "True solo se TUTTE le domande della sezione sono state poste E risposte (anche con 'dato non verificato'). False altrimenti.",
            },
        },
        "required": ["section_id", "data", "confidence", "section_completed"],
    },
}


def _build_extraction_system_blocks(
    *,
    current_block: Block,
    current_section_id: str | None,
    domain: str | None,
) -> list[SystemBlock]:
    section_ids = BLOCK_SECTIONS[current_block]
    hints = get_hints_for_block(section_ids)

    rules = (
        "Sei un estrattore di dati strutturati da un colloquio di profilazione dell'apprendimento. "
        "Ricevi gli ultimi turni di un colloquio condotto da un altro LLM e devi estrarre i dati "
        "pertinenti alla sezione corrente del questionario. "
        "\n\nREGOLE:"
        "\n- Rispondi SEMPRE chiamando il tool `record_extraction`. Mai testo libero."
        "\n- Includi SOLO quanto effettivamente detto o chiaramente deducibile. NON inferire."
        "\n- Citazioni testuali strette in new_evidence (no parafrasi creative)."
        "\n- Per la Sezione 12: SOLO auto-dichiarazioni cliniche. MAI inferire diagnosi."
        "\n- Misconcezioni: identificale solo dove l'utente afferma qualcosa di falso o confonde concetti del proprio dominio. confidence='media' o 'bassa' se non sei sicuro."
    )

    block_context = (
        f"BLOCCO CORRENTE: {current_block} (copre sezioni {', '.join(section_ids)})."
        + (f" Sezione attualmente attiva: {current_section_id}." if current_section_id else "")
        + (f" Dominio dell'utente: «{domain}»." if domain else "")
        + "\n\nSCHEMI DA POPOLARE NEL CAMPO data (per la sezione attiva):\n\n"
        + hints
    )

    # Entrambi i blocchi sono cacheable: rules è invariante, block_context cambia ogni
    # ~3 turni (quando cambia la sezione attiva) — ma le sezioni durano abbastanza da
    # giustificare la cache.
    return [
        SystemBlock(text=rules, cache=True),
        SystemBlock(text=block_context, cache=True),
    ]


def _format_recent_turns(recent_turns: list[dict[str, Any]]) -> str:
    lines = []
    for t in recent_turns:
        role = t.get("role", "user").upper()
        content = t.get("content", "")
        lines.append(f"[{role}] {content}")
    return "\n".join(lines)


async def extract_from_turns(
    *,
    client: LLMClient,
    recent_turns: list[dict[str, Any]],
    current_block: Block,
    current_section_id: str | None,
    domain: str | None,
    force_section_complete_check: bool = False,
    db_session: Any = None,
    user_id: str | None = None,
    session_id: str | None = None,
) -> ExtractionResult:
    """Esegue una chiamata Haiku di estrazione strutturata."""

    system_blocks = _build_extraction_system_blocks(
        current_block=current_block,
        current_section_id=current_section_id,
        domain=domain,
    )

    completion_hint = (
        "Valutazione di chiusura sezione: l'intervistatore ha appena terminato la sezione, "
        "marca section_completed=true se appropriato."
        if force_section_complete_check
        else ""
    )
    user_prompt = (
        f"Estrai i dati strutturati dai seguenti turni di colloquio.\n"
        f"{completion_hint}\n\n"
        f"TURNI:\n{_format_recent_turns(recent_turns)}\n\n"
        f"Chiama record_extraction."
    )

    response = await client.complete(
        messages=[{"role": "user", "content": user_prompt}],
        system_blocks=system_blocks,
        model=settings.model_extraction,
        purpose="extraction",
        max_tokens=1500,
        temperature=0.0,
        tools=[EXTRACTION_TOOL],
        tool_choice={"type": "tool", "name": "record_extraction"},
        db_session=db_session,
        user_id=user_id,
        session_id=session_id,
    )

    tool_input = _extract_tool_input(response.raw, tool_name="record_extraction")
    if tool_input is None:
        raise RuntimeError("Haiku did not return tool_use as required.")

    now = datetime.now(UTC)
    last_turn_n = recent_turns[-1].get("turn_number", 0) if recent_turns else 0

    new_evidence = [
        EvidenceItem(
            section=ev["section"],
            question_id=ev.get("question_id"),
            quote=ev["quote"],
            timestamp=now,
            extracted_at_turn=last_turn_n,
        )
        for ev in tool_input.get("new_evidence", []) or []
    ]

    obs_raw = tool_input.get("observations") or {}
    new_observations = (
        OpenObservations(
            to_deepen=obs_raw.get("to_deepen", []) or [],
            contradictions=obs_raw.get("contradictions", []) or [],
            unverified_data_markers=obs_raw.get("unverified_data_markers", []) or [],
        )
        if obs_raw
        else None
    )

    return ExtractionResult(
        section_id=tool_input["section_id"],
        data=tool_input.get("data", {}) or {},
        confidence=tool_input["confidence"],
        new_evidence=new_evidence,
        detected_misconceptions=tool_input.get("detected_misconceptions", []) or [],
        new_observations=new_observations,
        section_completed=tool_input.get("section_completed", False),
    )


def _extract_tool_input(message: Any, tool_name: str) -> dict[str, Any] | None:
    for block in getattr(message, "content", []):
        if getattr(block, "type", None) == "tool_use" and getattr(block, "name", None) == tool_name:
            inp = getattr(block, "input", None)
            if isinstance(inp, str):
                return json.loads(inp)
            return inp
    return None
