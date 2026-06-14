"""Servizio per la generazione del SKILL.md e gestione delle versioni.

Responsabilità:
- Orchestrare la pipeline F5 (synthesis step1 + step2)
- Validare il SKILL.md generato; in caso di errori, chiamata di correzione mirata
- Calcolare la prossima versione (1.0 → 1.1 per update parziale, → 2.0 per rifacimento)
- Persistere il file su disco e una ProfileVersion crittata in DB
"""

from __future__ import annotations

import logging
import re
import uuid
from datetime import UTC, date, datetime
from pathlib import Path

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.settings import settings
from app.db.models import InterviewSession, ProfileVersion
from app.llm.budget import current_session_cost
from app.llm.client import LLMClient, SystemBlock
from app.llm.skill_validator import ValidationReport, validate_skill_md
from app.llm.synthesis import run_synthesis_pipeline
from app.schemas.enums import InterviewQuality
from app.schemas.registry import ProfileRegistry
from app.services.session_repo import load_registry
from app.utils.crypto import encrypt_str

logger = logging.getLogger(__name__)


VALIDATION_FIX_MAX_RETRIES = 2


def _slugify(name: str) -> str:
    s = name.lower().strip()
    s = re.sub(r"[^a-z0-9]+", "-", s)
    s = re.sub(r"-+", "-", s).strip("-")
    return s or "anon"


def _infer_interview_quality(registry: ProfileRegistry) -> InterviewQuality:
    evidence_count = len(registry.evidence_log)
    sections_with_data = sum(1 for s in registry.sections.values() if s.data)
    if evidence_count >= 15 and sections_with_data >= 10:
        return "alta"
    if evidence_count >= 6 and sections_with_data >= 6:
        return "media"
    return "bassa"


def _suggest_next_update(registry: ProfileRegistry) -> str:
    if registry.blocks_completed < 5:
        return "completare i blocchi mancanti e rigenerare"
    return "tra 3-6 mesi, o quando cambia il contesto di studio"


async def _next_version(db: AsyncSession, user_id: str, major: bool = False) -> str:
    """Calcola la prossima versione: 1.0 → 1.1 (minor) o 1.0 → 2.0 (major)."""
    stmt = (
        select(ProfileVersion.version)
        .where(ProfileVersion.user_id == user_id)
        .order_by(desc(ProfileVersion.generated_at))
        .limit(1)
    )
    result = await db.execute(stmt)
    latest = result.scalar_one_or_none()
    if latest is None:
        return "1.0"
    try:
        major_v, minor_v = (int(x) for x in latest.split("."))
    except ValueError:
        return "1.0"
    if major:
        return f"{major_v + 1}.0"
    return f"{major_v}.{minor_v + 1}"


async def _maybe_fix_validation(
    *,
    client: LLMClient,
    initial_skill_md: str,
    report: ValidationReport,
    db_session: AsyncSession,
    user_id: str,
    session_id: str,
) -> str:
    """Chiamata di correzione mirata: passa il file e le violazioni al modello.

    NON chiama l'intera pipeline di nuovo (caro): manda solo le issues e chiede una versione corretta.
    """
    fix_prompt = report.fix_prompt()
    system = SystemBlock(
        text=(
            "Sei un correttore di file SKILL.md. Ricevi un file con problemi specifici di validazione "
            "e produci una versione corretta che risolve SOLO i problemi indicati, senza alterare il resto. "
            "Output: solo il file SKILL.md corretto, niente preamboli, niente code fence esterni."
        ),
        cache=False,
    )
    user_msg = (
        f"FILE ATTUALE:\n```markdown\n{initial_skill_md}\n```\n\n"
        f"PROBLEMI DA CORREGGERE:\n{fix_prompt}"
    )
    response = await client.complete(
        messages=[{"role": "user", "content": user_msg}],
        system_blocks=[system],
        model=settings.model_synthesis,
        purpose="validation_fix",
        max_tokens=16000,
        temperature=0.2,
        db_session=db_session,
        user_id=user_id,
        session_id=session_id,
    )
    return response.text.strip()


async def generate_profile_skill_md(
    *,
    db: AsyncSession,
    client: LLMClient,
    session: InterviewSession,
    user_name_or_anonymous: str = "un utente anonimo",
    is_major_update: bool = False,
) -> ProfileVersion:
    """Esegue F5 pipeline + validazione + persistenza."""

    registry = load_registry(session)

    version = await _next_version(db, session.user_id, major=is_major_update)
    generated_date = date.today().isoformat()
    interview_quality = _infer_interview_quality(registry)
    next_update_suggestion = _suggest_next_update(registry)

    domain = registry.domain or "non specificato"
    user_slug = _slugify(
        user_name_or_anonymous if user_name_or_anonymous != "un utente anonimo"
        else f"anon-{session.user_id[:8]}"
    )

    profile, skill_md = await run_synthesis_pipeline(
        client=client,
        registry=registry,
        user_identifier=user_slug,
        user_name_or_anonymous=user_name_or_anonymous,
        user_slug=user_slug,
        domain=domain,
        version=version,
        generated_date=generated_date,
        blocks_completed=registry.blocks_completed,
        interview_quality=interview_quality,
        next_update_suggestion=next_update_suggestion,
        db_session=db,
        user_id=session.user_id,
        session_id=session.session_id,
    )

    # Validation + retry
    for attempt in range(VALIDATION_FIX_MAX_RETRIES + 1):
        report = validate_skill_md(skill_md)
        if report.ok:
            break
        if attempt >= VALIDATION_FIX_MAX_RETRIES:
            logger.warning(
                "SKILL.md validation failed after %d fix attempts: %s",
                VALIDATION_FIX_MAX_RETRIES,
                [i.code for i in report.issues],
            )
            break
        logger.info("SKILL.md validation issues (attempt %d): %s", attempt + 1, [i.code for i in report.issues])
        skill_md = await _maybe_fix_validation(
            client=client,
            initial_skill_md=skill_md,
            report=report,
            db_session=db,
            user_id=session.user_id,
            session_id=session.session_id,
        )

    # Persist file
    skill_dir = settings.storage_path / f"profilo-apprendimento-{user_slug}"
    skill_dir.mkdir(parents=True, exist_ok=True)
    skill_path = skill_dir / "SKILL.md"
    skill_path.write_text(skill_md, encoding="utf-8")

    # Save version
    total_cost = await current_session_cost(db, session.session_id)
    version_row = ProfileVersion(
        version_id=str(uuid.uuid4()),
        user_id=session.user_id,
        version=version,
        skill_md_path=str(skill_path),
        profile_json_encrypted=encrypt_str(profile.model_dump_json()),
        blocks_completed=registry.blocks_completed,
        interview_quality=interview_quality,
        generated_at=datetime.now(UTC),
        total_cost_usd=total_cost,
    )
    db.add(version_row)
    await db.flush()

    return version_row
