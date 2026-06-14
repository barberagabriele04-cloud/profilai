"""Endpoint per leggere/cambiare la modalità del backend (mock vs API reale) a runtime.

Permette al frontend di scegliere dalla landing se usare:
  - mock=true  → MockLLMClient (risposte canned, costo $0)
  - mock=false → AsyncAnthropic reale (richiede ANTHROPIC_API_KEY valida)

Il valore default al boot è preso da settings.mock_llm (env MOCK_LLM).
La modifica via POST è in-memory: si perde al restart del server.
"""

import logging

from anthropic import AsyncAnthropic, AuthenticationError, PermissionDeniedError
from fastapi import APIRouter, Header
from pydantic import BaseModel

from app.core.settings import settings
from app.llm.client import get_mock_mode, set_mock_mode

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/config", tags=["config"])


class ModeResponse(BaseModel):
    mock: bool


class ModeRequest(BaseModel):
    mock: bool


class ValidateKeyResponse(BaseModel):
    valid: bool
    detail: str | None = None


@router.get("/mode", response_model=ModeResponse)
async def read_mode() -> ModeResponse:
    return ModeResponse(mock=get_mock_mode())


@router.post("/mode", response_model=ModeResponse)
async def write_mode(payload: ModeRequest) -> ModeResponse:
    set_mock_mode(payload.mock)
    return ModeResponse(mock=get_mock_mode())


@router.post("/validate-key", response_model=ValidateKeyResponse)
async def validate_key(
    x_anthropic_api_key: str | None = Header(default=None),
) -> ValidateKeyResponse:
    """Verifica che la key dell'utente sia valida con una chiamata minima.

    La key non viene salvata né loggata. In mock mode è sempre valida (non serve).
    """
    if get_mock_mode():
        return ValidateKeyResponse(valid=True, detail="modalità test: nessuna key necessaria")

    key = (x_anthropic_api_key or "").strip()
    if not key:
        return ValidateKeyResponse(valid=False, detail="Nessuna API key fornita.")

    client = AsyncAnthropic(api_key=key)
    try:
        await client.messages.create(
            model=settings.model_extraction,
            max_tokens=1,
            messages=[{"role": "user", "content": "ok"}],
        )
        return ValidateKeyResponse(valid=True)
    except (AuthenticationError, PermissionDeniedError):
        return ValidateKeyResponse(valid=False, detail="API key non valida o senza permessi.")
    except Exception as exc:  # noqa: BLE001 — feedback generico, niente dettagli sensibili
        logger.warning("validate-key error: %s", type(exc).__name__)
        return ValidateKeyResponse(valid=False, detail="Impossibile validare la key ora. Riprova.")
