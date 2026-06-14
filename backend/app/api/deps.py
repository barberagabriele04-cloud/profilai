"""FastAPI dependencies condivise."""

from collections.abc import AsyncGenerator

from fastapi import Depends, Header, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_session
from app.llm.client import LLMClient


async def db_session() -> AsyncGenerator[AsyncSession, None]:
    async for s in get_session():
        yield s


def user_llm_client(
    x_anthropic_api_key: str | None = Header(default=None),
) -> LLMClient:
    """Costruisce il client LLM per la richiesta corrente (BYOK).

    Ogni utente invia la propria key Anthropic nell'header `X-Anthropic-Api-Key`.
    La key non viene mai persistita né loggata. Se manca → HTTP 401.

    Il web server non usa mai una key propria (settings/.env) per le chiamate
    degli utenti: ogni utente paga con la propria key.
    """
    key = (x_anthropic_api_key or "").strip()
    if not key:
        raise HTTPException(
            status_code=401,
            detail="API key Anthropic richiesta. Inserisci la tua key per cominciare.",
        )
    return LLMClient(api_key=key)


DbSession = Depends(db_session)
UserLlmClientDep = Depends(user_llm_client)
