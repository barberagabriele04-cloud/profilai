"""Request/response DTOs per gli endpoint FastAPI."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.enums import Block


class ApiModel(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)


class SessionCreateResponse(ApiModel):
    user_id: str
    created_at: datetime


class SessionStateResponse(ApiModel):
    user_id: str
    has_active_interview: bool
    current_block: Block | None = None
    current_section: str | None = None
    blocks_completed: int
    domain: str | None = None
    last_active_at: datetime | None = None


class InterviewStartResponse(ApiModel):
    session_id: str
    block: Block
    assistant_message: str
    is_resumption: bool


class MessageRequest(ApiModel):
    content: str = Field(..., min_length=1, max_length=8000)


class MessageResponse(ApiModel):
    assistant_message: str
    turn_number: int
    block: Block
    section: str | None
    block_completed: bool = False
    mini_summary: str | None = None
    """Presente quando il blocco corrente è appena stato chiuso."""
    next_choice_prompt: str | None = None
    """Il prompt 'continua/pausa/fermati' a fine blocco."""
    interview_completed: bool = False
    """True quando il Blocco 5 è chiuso → la sessione non accetta più /message.
    La UI deve passare alla generazione del profilo."""


class PauseResponse(ApiModel):
    state_summary_markdown: str
    """Il 'Riassunto di stato' formattato, da copiare in una nuova chat."""


class ProfilePreviewResponse(ApiModel):
    registry: dict[str, Any]
    blocks_completed: int


class ProfileGenerateResponse(ApiModel):
    version: str
    skill_md_path: str
    interview_quality: str
    cost_usd: float


class ProfileVersionSummary(ApiModel):
    version_id: str
    version: str
    generated_at: datetime
    blocks_completed: int


class UpdateRequest(ApiModel):
    sections_to_redo: list[str] = Field(default_factory=list)
    """Lista di section_id da rifare. Vuota = aggiornamento completo (major bump)."""
