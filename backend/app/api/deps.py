"""FastAPI dependencies condivise."""

from collections.abc import AsyncGenerator

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_session
from app.llm.client import LLMClient, get_llm_client


async def db_session() -> AsyncGenerator[AsyncSession, None]:
    async for s in get_session():
        yield s


def llm_client() -> LLMClient:
    return get_llm_client()


DbSession = Depends(db_session)
LlmClientDep = Depends(llm_client)
