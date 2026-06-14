"""Endpoint di configurazione lato client.

Espone solo la validazione della API key dell'utente (BYOK): il client invia la
propria key nell'header e verifica che sia valida prima di iniziare un colloquio.
La key non viene mai salvata né loggata.
"""

import logging

from anthropic import AsyncAnthropic, AuthenticationError, PermissionDeniedError
from fastapi import APIRouter, Header
from pydantic import BaseModel

from app.core.settings import settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/config", tags=["config"])


class ValidateKeyResponse(BaseModel):
    valid: bool
    detail: str | None = None


@router.post("/validate-key", response_model=ValidateKeyResponse)
async def validate_key(
    x_anthropic_api_key: str | None = Header(default=None),
) -> ValidateKeyResponse:
    """Verifica che la key dell'utente sia valida con una chiamata minima.

    La key non viene salvata né loggata.
    """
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
