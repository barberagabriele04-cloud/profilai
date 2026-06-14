"""Endpoint GDPR: cancellazione completa + export dati personali."""

import json
import shutil
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import DbSession
from app.db.models import ApiCallLog, InterviewSession, ProfileVersion, User
from app.services.session_repo import load_registry
from app.utils.crypto import decrypt_str

router = APIRouter(prefix="/api/users", tags=["users"])


@router.delete("/{user_id}")
async def delete_user(user_id: str, db: AsyncSession = DbSession) -> dict:
    """Cancellazione totale GDPR: profili in DB + file SKILL.md su disco + telemetria.

    Le rows in api_call_log sono linkate a user_id ma NON contengono PII di colloquio
    (solo metadata di chiamata API): le cancelliamo comunque per principio.
    """
    user = await db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    # Rimuovi file dal filesystem
    stmt = select(ProfileVersion).where(ProfileVersion.user_id == user_id)
    versions = (await db.execute(stmt)).scalars().all()
    deleted_files = []
    for v in versions:
        path = Path(v.skill_md_path)
        if path.is_file():
            path.unlink()
            deleted_files.append(str(path))
        # rimuovi la cartella se vuota
        if path.parent.is_dir() and not any(path.parent.iterdir()):
            shutil.rmtree(path.parent)

    # api_call_log: cancellazione esplicita (foreign key non c'è, è soft-link su user_id)
    from sqlalchemy import delete

    await db.execute(delete(ApiCallLog).where(ApiCallLog.user_id == user_id))

    # User cascadea su sessions e profile_versions
    await db.delete(user)
    await db.flush()

    return {
        "status": "deleted",
        "user_id": user_id,
        "files_removed": deleted_files,
    }


@router.get("/{user_id}/export")
async def export_user_data(user_id: str, db: AsyncSession = DbSession) -> JSONResponse:
    """Export GDPR-compliant: tutti i dati personali in JSON.

    Include: profilo, registry, log telemetria. Non include i file SKILL.md su disco
    perché il loro contenuto deriva dal profile_json esportato.
    """
    user = await db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    # Sessions
    stmt = select(InterviewSession).where(InterviewSession.user_id == user_id)
    sessions = (await db.execute(stmt)).scalars().all()
    sessions_export = []
    for s in sessions:
        sessions_export.append(
            {
                "session_id": s.session_id,
                "started_at": s.started_at.isoformat() if s.started_at else None,
                "completed_at": s.completed_at.isoformat() if s.completed_at else None,
                "current_block": s.current_block,
                "blocks_completed": s.blocks_completed,
                "domain": s.domain,
                "registry": load_registry(s).model_dump(mode="json", exclude_none=True),
                "conversation_log": s.conversation_log,
                "conversation_summary": s.conversation_summary,
            }
        )

    # Profile versions
    stmt = select(ProfileVersion).where(ProfileVersion.user_id == user_id)
    versions = (await db.execute(stmt)).scalars().all()
    versions_export = []
    for v in versions:
        versions_export.append(
            {
                "version_id": v.version_id,
                "version": v.version,
                "generated_at": v.generated_at.isoformat(),
                "blocks_completed": v.blocks_completed,
                "interview_quality": v.interview_quality,
                "total_cost_usd": v.total_cost_usd,
                "profile_json": json.loads(decrypt_str(v.profile_json_encrypted)),
            }
        )

    # API call log (telemetria)
    stmt = select(ApiCallLog).where(ApiCallLog.user_id == user_id)
    calls = (await db.execute(stmt)).scalars().all()
    calls_export = [
        {
            "purpose": c.purpose,
            "model": c.model,
            "input_tokens": c.input_tokens,
            "output_tokens": c.output_tokens,
            "cache_read_tokens": c.cache_read_tokens,
            "cache_write_tokens": c.cache_write_tokens,
            "cost_usd": c.cost_usd,
            "created_at": c.created_at.isoformat(),
        }
        for c in calls
    ]

    return JSONResponse(
        content={
            "user_id": user_id,
            "created_at": user.created_at.isoformat() if user.created_at else None,
            "sessions": sessions_export,
            "profile_versions": versions_export,
            "api_call_log": calls_export,
        },
        headers={"Content-Disposition": f'attachment; filename="profilai-export-{user_id}.json"'},
    )
