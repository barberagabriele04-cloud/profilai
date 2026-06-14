"""Endpoint per leggere/cambiare la modalità del backend (mock vs API reale) a runtime.

Permette al frontend di scegliere dalla landing se usare:
  - mock=true  → MockLLMClient (risposte canned, costo $0)
  - mock=false → AsyncAnthropic reale (richiede ANTHROPIC_API_KEY valida)

Il valore default al boot è preso da settings.mock_llm (env MOCK_LLM).
La modifica via POST è in-memory: si perde al restart del server.
"""

from fastapi import APIRouter
from pydantic import BaseModel

from app.llm.client import get_mock_mode, set_mock_mode

router = APIRouter(prefix="/api/config", tags=["config"])


class ModeResponse(BaseModel):
    mock: bool


class ModeRequest(BaseModel):
    mock: bool


@router.get("/mode", response_model=ModeResponse)
async def read_mode() -> ModeResponse:
    return ModeResponse(mock=get_mock_mode())


@router.post("/mode", response_model=ModeResponse)
async def write_mode(payload: ModeRequest) -> ModeResponse:
    set_mock_mode(payload.mock)
    return ModeResponse(mock=get_mock_mode())
