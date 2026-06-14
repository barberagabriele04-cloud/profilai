"""Modelli SQLAlchemy.

Note:
- profile_registry e profile_versions.profile_json sono salvati come LargeBinary
  perché crittografati at-rest (AES-256-GCM, vedi app/utils/crypto.py).
  La serializzazione/decrittazione avviene nello strato services, mai a livello ORM.
- conversation_log è in chiaro: contiene gli ultimi N turni con sliding window e
  viene troncato periodicamente. Resta sensibile ma in chiaro per debug e per
  evitare overhead crypto su ogni turno; alla pausa lunga viene comunque sintetizzato
  e scartato.
"""

from datetime import datetime

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    LargeBinary,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class User(Base):
    __tablename__ = "users"

    user_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    last_active: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    sessions: Mapped[list["InterviewSession"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    profile_versions: Mapped[list["ProfileVersion"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class InterviewSession(Base):
    __tablename__ = "interview_sessions"

    session_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.user_id", ondelete="CASCADE"), index=True
    )

    domain: Mapped[str | None] = mapped_column(String(500), nullable=True)
    current_block: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    current_section: Mapped[str | None] = mapped_column(String(10), nullable=True)
    blocks_completed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    profile_registry_encrypted: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    """ProfileRegistry serializzato (JSON) e crittografato AES-256-GCM."""

    conversation_log: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    """Ultimi N turni in chiaro: list[{role, content, timestamp}]."""

    conversation_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    """Riassunto Haiku dei turni più vecchi del buffer, aggiornato ogni 10 turni."""

    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    last_active_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    user: Mapped[User] = relationship(back_populates="sessions")


class ProfileVersion(Base):
    __tablename__ = "profile_versions"

    version_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.user_id", ondelete="CASCADE"), index=True
    )
    version: Mapped[str] = mapped_column(String(10), nullable=False)
    """es. '1.0', '1.1', '2.0'."""

    skill_md_path: Mapped[str] = mapped_column(String(500), nullable=False)
    profile_json_encrypted: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)

    blocks_completed: Mapped[int] = mapped_column(Integer, nullable=False)
    interview_quality: Mapped[str] = mapped_column(String(10), nullable=False)
    generated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    total_cost_usd: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)

    user: Mapped[User] = relationship(back_populates="profile_versions")


class ApiCallLog(Base):
    """Telemetria per ogni chiamata all'API Anthropic. Mai PII nel payload."""

    __tablename__ = "api_call_log"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str | None] = mapped_column(String(36), index=True, nullable=True)
    session_id: Mapped[str | None] = mapped_column(String(36), index=True, nullable=True)

    purpose: Mapped[str] = mapped_column(String(50), nullable=False)
    """'interview' | 'extraction' | 'synthesis_step1' | 'synthesis_step2' |
    'validation_fix' | 'conversation_summary' | 'regenerate'."""

    model: Mapped[str] = mapped_column(String(60), nullable=False)
    input_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    cache_read_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    cache_write_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    cost_usd: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)

    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
