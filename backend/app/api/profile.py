"""Endpoint per generazione e gestione versioni del profilo SKILL.md."""

from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import DbSession, UserLlmClientDep
from app.db.models import ProfileVersion
from app.llm.client import LLMClient
from app.schemas.api import (
    ProfileGenerateResponse,
    ProfilePreviewResponse,
    ProfileVersionSummary,
    UpdateRequest,
)
from app.services.graph_builder import GraphResponse, build_graph
from app.services.profile_service import generate_profile_skill_md
from app.services.session_repo import get_active_session, load_registry

router = APIRouter(prefix="/api/profile", tags=["profile"])


@router.get("/{user_id}/graph", response_model=GraphResponse)
async def get_profile_graph(user_id: str, db: AsyncSession = DbSession) -> GraphResponse:
    """Restituisce una rappresentazione a grafo del registry corrente,
    pronta per il frontend 3D. La densità del grafo riflette i dati estratti."""
    session = await get_active_session(db, user_id)
    if not session:
        from app.db.models import InterviewSession

        stmt = (
            select(InterviewSession)
            .where(InterviewSession.user_id == user_id)
            .order_by(desc(InterviewSession.started_at))
            .limit(1)
        )
        result = await db.execute(stmt)
        session = result.scalar_one_or_none()
        if not session:
            raise HTTPException(status_code=404, detail="No session found for this user.")

    registry = load_registry(session)
    return build_graph(registry)


@router.get("/{user_id}/preview", response_model=ProfilePreviewResponse)
async def preview_registry(user_id: str, db: AsyncSession = DbSession) -> ProfilePreviewResponse:
    session = await get_active_session(db, user_id)
    if not session:
        # potrebbe esistere una versione passata; cerchiamo l'ultima sessione completa
        from app.db.models import InterviewSession

        stmt = (
            select(InterviewSession)
            .where(InterviewSession.user_id == user_id)
            .order_by(desc(InterviewSession.started_at))
            .limit(1)
        )
        result = await db.execute(stmt)
        session = result.scalar_one_or_none()
        if not session:
            raise HTTPException(status_code=404, detail="No session found for this user.")

    registry = load_registry(session)
    return ProfilePreviewResponse(
        registry=registry.model_dump(mode="json", exclude_none=True),
        blocks_completed=registry.blocks_completed,
    )


@router.post("/{user_id}/generate", response_model=ProfileGenerateResponse)
async def generate(
    user_id: str,
    db: AsyncSession = DbSession,
    client: LLMClient = UserLlmClientDep,
) -> ProfileGenerateResponse:
    """Genera lo SKILL.md a partire dal registry corrente. Funziona anche su
    profili parziali (blocco 1-4 completati): la qualità sarà 'bassa' o 'media'."""
    from app.db.models import InterviewSession

    stmt = (
        select(InterviewSession)
        .where(InterviewSession.user_id == user_id)
        .order_by(desc(InterviewSession.started_at))
        .limit(1)
    )
    result = await db.execute(stmt)
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="No session found for this user.")

    version = await generate_profile_skill_md(
        db=db, client=client, session=session, is_major_update=False
    )
    await db.flush()
    return ProfileGenerateResponse(
        version=version.version,
        skill_md_path=version.skill_md_path,
        interview_quality=version.interview_quality,
        cost_usd=version.total_cost_usd,
    )


@router.get("/{user_id}/download")
async def download_latest(user_id: str, db: AsyncSession = DbSession):
    stmt = (
        select(ProfileVersion)
        .where(ProfileVersion.user_id == user_id)
        .order_by(desc(ProfileVersion.generated_at))
        .limit(1)
    )
    result = await db.execute(stmt)
    version = result.scalar_one_or_none()
    if not version:
        raise HTTPException(status_code=404, detail="No profile generated for this user yet.")

    path = Path(version.skill_md_path)
    if not path.is_file():
        raise HTTPException(status_code=410, detail="File missing on disk (storage drift).")

    return FileResponse(
        path=path,
        media_type="text/markdown",
        filename=f"SKILL-{version.version}.md",
    )


@router.get("/{user_id}/versions", response_model=list[ProfileVersionSummary])
async def list_versions(
    user_id: str, db: AsyncSession = DbSession
) -> list[ProfileVersionSummary]:
    stmt = (
        select(ProfileVersion)
        .where(ProfileVersion.user_id == user_id)
        .order_by(desc(ProfileVersion.generated_at))
    )
    result = await db.execute(stmt)
    versions = result.scalars().all()
    return [
        ProfileVersionSummary(
            version_id=v.version_id,
            version=v.version,
            generated_at=v.generated_at,
            blocks_completed=v.blocks_completed,
        )
        for v in versions
    ]


@router.post("/{user_id}/update", response_model=ProfileGenerateResponse)
async def update_profile(
    user_id: str,
    payload: UpdateRequest,
    db: AsyncSession = DbSession,
    client: LLMClient = UserLlmClientDep,
) -> ProfileGenerateResponse:
    """Aggiornamento del profilo.

    MVP semplificato: payload.sections_to_redo è metadato (loggato) ma la rigenerazione
    opera sul registry corrente. is_major_update=True se sections_to_redo è vuoto (= rifacimento).

    Per un vero re-do per-sezione servirebbe la ripresa del colloquio limitata a quelle
    sezioni: lo lascio fuori dall'MVP per non scopare oltre la specifica.
    """
    from app.db.models import InterviewSession

    stmt = (
        select(InterviewSession)
        .where(InterviewSession.user_id == user_id)
        .order_by(desc(InterviewSession.started_at))
        .limit(1)
    )
    result = await db.execute(stmt)
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="No session found for this user.")

    is_major = not payload.sections_to_redo
    version = await generate_profile_skill_md(
        db=db, client=client, session=session, is_major_update=is_major
    )
    await db.flush()
    return ProfileGenerateResponse(
        version=version.version,
        skill_md_path=version.skill_md_path,
        interview_quality=version.interview_quality,
        cost_usd=version.total_cost_usd,
    )
