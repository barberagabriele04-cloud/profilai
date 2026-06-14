"""F5 — Sintesi finale del profilo (Opus, due passaggi).

Pipeline:

  Passo 1 — Normalizzazione (ProfileRegistry → LearningProfile JSON)
    Input: registry serializzato + evidence_log + open_observations
    Strategia: tool use con input_schema = JSON Schema di LearningProfile
    Output: LearningProfile validato Pydantic

  Passo 2 — Narrazione (LearningProfile + template + example → SKILL.md)
    Input: JSON validato del passo 1 + template + example (cacheable)
    Output: SKILL.md compilato (testo)
    Cache: example + template + istruzioni narrative sono CACHED (input statico)

Note di costo: il passo 2 ha cache hit massimo (template+example ~5-7k token cacheable,
istruzioni 1-2k cacheable). Il JSON del passo 1 è ~3-5k token nuovi.
"""

import json
from pathlib import Path
from typing import Any

from app.core.settings import settings
from app.llm.client import LLMClient, SystemBlock
from app.schemas.profile import LearningProfile, LearningProfileEnvelope
from app.schemas.registry import ProfileRegistry


def _build_profile_tool_schema() -> dict[str, Any]:
    """Genera lo schema JSON del LearningProfile da Pydantic, da usare come
    input_schema del tool use Anthropic. Garantisce che Opus produca un output
    conforme allo schema (no parsing fragile)."""
    raw = LearningProfile.model_json_schema()
    return _resolve_refs(raw)


def _resolve_refs(schema: dict[str, Any]) -> dict[str, Any]:
    """Inlina i $ref di Pydantic perché Anthropic tool input_schema accetta
    JSON Schema standard, ma alcuni tool runtime non gestiscono $ref con $defs.
    Versione semplice: sostituisce ricorsivamente $ref con la def corrispondente.
    """
    defs = schema.pop("$defs", {})

    def inline(obj: Any) -> Any:
        if isinstance(obj, dict):
            if "$ref" in obj and obj["$ref"].startswith("#/$defs/"):
                name = obj["$ref"].split("/")[-1]
                return inline(defs.get(name, {}))
            return {k: inline(v) for k, v in obj.items()}
        if isinstance(obj, list):
            return [inline(x) for x in obj]
        return obj

    return inline(schema)


def _registry_for_llm(registry: ProfileRegistry) -> dict[str, Any]:
    """Serializzazione 'rich' del registry per il passo 1 — include evidence."""
    return registry.model_dump(mode="json", exclude_none=True)


# ============================================================================
# Passo 1 — Normalizzazione registry → LearningProfile
# ============================================================================

_NORMALIZE_RULES = """Sei un esperto di psicologia cognitiva ed educativa. Trasforma il registro raw di un colloquio di profilazione dell'apprendimento nello schema strutturato LearningProfile.

ISTRUZIONI:
1. Rispondi SEMPRE chiamando il tool `record_learning_profile`. Mai testo libero.
2. Onora SEMPRE le evidenze del registry: per ogni claim, deve esserci un supporto in `sections[*].data` o `evidence_log`.
3. Se per una dimensione mancano dati sufficienti, marca confidence='bassa' e usa formulazioni caute ("sembra", "appare", "non emerge chiaramente").
4. Niente diagnosi cliniche inferite. Solo auto-dichiarazioni dell'utente.
5. Niente etichette identitarie ("sei un X"). Niente stili sensoriali VARK. Niente intelligenze multiple.
6. Le stringhe in `predominant_type`, `tendency`, `intelligence_belief` ammettono combinazioni (es. "identificata con elementi di introiezione").
7. Per recommendations, deduci 3 azioni concrete (start_doing / stop_or_reduce / modify) coerenti con i gap rilevati. rationale: 1-2 frasi.
8. uncertainty_notes: elenca le aree con dati limitati o contraddittori.
9. Lingua dei valori stringa: italiano (il JSON sarà incluso nel SKILL.md italiano).
10. user_identifier: slug-case del nome (o 'anon-<short_hash>' se anonimo)."""


async def synthesize_step1_normalize(
    *,
    client: LLMClient,
    registry: ProfileRegistry,
    user_identifier: str,
    version: str,
    generated_date: str,
    interview_quality: str,
    db_session: Any = None,
    user_id: str | None = None,
    session_id: str | None = None,
) -> LearningProfile:
    """Passo 1 di F5. Restituisce un LearningProfile Pydantic-validato."""

    profile_schema = _build_profile_tool_schema()
    tool = {
        "name": "record_learning_profile",
        "description": "Registra il LearningProfile strutturato normalizzato dal colloquio.",
        "input_schema": profile_schema,
    }

    rules_block = SystemBlock(text=_NORMALIZE_RULES, cache=True)

    registry_json = json.dumps(_registry_for_llm(registry), ensure_ascii=False, indent=2)
    user_msg = (
        f"Identificatore utente: {user_identifier}\n"
        f"Versione del profilo da generare: {version}\n"
        f"Data di generazione (YYYY-MM-DD): {generated_date}\n"
        f"Qualità del colloquio: {interview_quality}\n\n"
        f"REGISTRO COMPLETO DEL COLLOQUIO (JSON):\n```json\n{registry_json}\n```\n\n"
        f"Produci ora il LearningProfile chiamando record_learning_profile."
    )

    response = await client.complete(
        messages=[{"role": "user", "content": user_msg}],
        system_blocks=[rules_block],
        model=settings.model_synthesis,
        purpose="synthesis_step1",
        max_tokens=8000,
        temperature=0.3,
        tools=[tool],
        tool_choice={"type": "tool", "name": "record_learning_profile"},
        db_session=db_session,
        user_id=user_id,
        session_id=session_id,
    )

    tool_input = _extract_tool_input(response.raw, "record_learning_profile")
    if tool_input is None:
        raise RuntimeError("Opus did not produce tool_use for profile normalization.")

    return LearningProfile.model_validate(tool_input)


# ============================================================================
# Passo 2 — Narrazione: LearningProfile → SKILL.md
# ============================================================================

_NARRATIVE_RULES = """Sei un esperto di scrittura tecnica chiara e empatica. Hai ricevuto un LearningProfile JSON e devi produrre un file SKILL.md compilato dal template fornito.

REGOLE INVIOLABILI:
1. Mantieni esattamente la struttura del template. Sostituisci OGNI {{placeholder}} con contenuto sostanziale.
2. Niente diagnosi cliniche. Solo auto-dichiarazioni dell'utente.
3. Niente etichette VARK (visivo/uditivo/cinestetico) come identità. Solo preferenze contestuali.
4. Niente "sei un tipo X" o "sei pigro" o "non si applica". Solo descrizioni neutre dei comportamenti.
5. Niente "dovrebbe", "deve", "manca di disciplina". Solo osservazioni e suggerimenti caldi.
6. Linguaggio piano per le sezioni narrative. La sezione JSON usa la terminologia tecnica del profilo.
7. Lunghezza totale: 200-500 righe. Profili sotto le 200 sono troppo scarni; sopra le 500 troppo dispersivi.
8. La sezione finale ```json ...``` deve contenere ESATTAMENTE il JSON ricevuto, wrappato in `{"learning_profile": {...}}`, indentato.
9. Output: SOLO il contenuto del file SKILL.md, niente preamboli, niente code fence esterni.

LINEE GUIDA PER SEZIONI NARRATIVE:
- summary_paragraph: 5-7 righe, come se raccontassi un amico ("Marco studia X da Y mesi. Ha Z ma fatica con W...").
- key_point_1..5: imperative dirette per Claude ("Parti sempre da un esempio concreto, non dalla definizione astratta").
- adaptation_table_rows: 8-12 righe markdown `| caratteristica | adattamento |`.
- Sezioni 1-12: 1-2 paragrafi ciascuna in linguaggio piano, chiudendo con "**Confidenza Claude**: alta/media/bassa".
- recommendations: 1 frase per ciascuna delle tre (start/stop/modify).
- uncertainty_notes: lista markdown."""


def _load_template_and_example() -> tuple[str, str]:
    """Carica template e example dai file root del progetto.

    Cerca a partire da diverse directory candidate (sviluppo, prod) per essere robusto.
    """
    candidates = [
        Path(__file__).parent.parent.parent.parent,  # backend/../..  → root progetto
        Path(__file__).parent.parent.parent,
        Path.cwd(),
    ]
    for root in candidates:
        tpl = root / "SKILL.md.template"
        exm = root / "SKILL.md.example"
        if tpl.is_file() and exm.is_file():
            return tpl.read_text(encoding="utf-8"), exm.read_text(encoding="utf-8")
    raise FileNotFoundError(
        "SKILL.md.template e/o SKILL.md.example non trovati. Controlla che siano nella root del progetto."
    )


async def synthesize_step2_narrate(
    *,
    client: LLMClient,
    profile: LearningProfile,
    user_name_or_anonymous: str,
    user_slug: str,
    domain: str,
    generated_date: str,
    version: str,
    blocks_completed: int,
    interview_quality: str,
    next_update_suggestion: str,
    db_session: Any = None,
    user_id: str | None = None,
    session_id: str | None = None,
) -> str:
    """Passo 2 di F5. Restituisce il testo SKILL.md compilato."""

    template, example = _load_template_and_example()

    # System: regole + template + example (TUTTI CACHEABLE — input statico)
    rules_block = SystemBlock(text=_NARRATIVE_RULES, cache=True)
    template_block = SystemBlock(
        text=f"TEMPLATE DA POPOLARE:\n\n```markdown\n{template}\n```",
        cache=True,
    )
    example_block = SystemBlock(
        text=(
            "ESEMPIO DI RIFERIMENTO (utente 'Marco', dominio 'diritto privato') — usalo come "
            "indicatore di QUALITÀ e TONO, mai per copiare contenuti specifici:\n\n"
            f"```markdown\n{example}\n```"
        ),
        cache=True,
    )

    profile_envelope = LearningProfileEnvelope(learning_profile=profile)
    profile_json = profile_envelope.model_dump_json(indent=2)

    user_msg = (
        f"Compila il template SKILL.md per questo utente:\n\n"
        f"- user_slug: {user_slug}\n"
        f"- user_name_or_anonymous: {user_name_or_anonymous}\n"
        f"- domain: {domain}\n"
        f"- generated_date: {generated_date}\n"
        f"- version: {version}\n"
        f"- blocks_completed: {blocks_completed}\n"
        f"- interview_quality: {interview_quality}\n"
        f"- next_update_suggestion: {next_update_suggestion}\n\n"
        f"LEARNING PROFILE (fonte autorevole, già normalizzato):\n```json\n{profile_json}\n```\n\n"
        f"Restituisci il SKILL.md compilato. Output solo del file, niente preamboli."
    )

    response = await client.complete(
        messages=[{"role": "user", "content": user_msg}],
        system_blocks=[rules_block, template_block, example_block],
        model=settings.model_synthesis,
        purpose="synthesis_step2",
        max_tokens=16000,
        temperature=0.4,
        db_session=db_session,
        user_id=user_id,
        session_id=session_id,
    )

    return response.text.strip()


# ============================================================================
# Pipeline orchestrator
# ============================================================================


async def run_synthesis_pipeline(
    *,
    client: LLMClient,
    registry: ProfileRegistry,
    user_identifier: str,
    user_name_or_anonymous: str,
    user_slug: str,
    domain: str,
    version: str,
    generated_date: str,
    blocks_completed: int,
    interview_quality: str,
    next_update_suggestion: str,
    db_session: Any = None,
    user_id: str | None = None,
    session_id: str | None = None,
) -> tuple[LearningProfile, str]:
    """Esegue la pipeline F5 completa.

    Returns: (profile_normalizzato, skill_md_text).
    """
    profile = await synthesize_step1_normalize(
        client=client,
        registry=registry,
        user_identifier=user_identifier,
        version=version,
        generated_date=generated_date,
        interview_quality=interview_quality,
        db_session=db_session,
        user_id=user_id,
        session_id=session_id,
    )

    skill_md = await synthesize_step2_narrate(
        client=client,
        profile=profile,
        user_name_or_anonymous=user_name_or_anonymous,
        user_slug=user_slug,
        domain=domain,
        generated_date=generated_date,
        version=version,
        blocks_completed=blocks_completed,
        interview_quality=interview_quality,
        next_update_suggestion=next_update_suggestion,
        db_session=db_session,
        user_id=user_id,
        session_id=session_id,
    )

    return profile, skill_md


def _extract_tool_input(message: Any, tool_name: str) -> dict[str, Any] | None:
    for block in getattr(message, "content", []):
        if getattr(block, "type", None) == "tool_use" and getattr(block, "name", None) == tool_name:
            inp = getattr(block, "input", None)
            if isinstance(inp, str):
                return json.loads(inp)
            return inp
    return None
