"""Fixture comuni: DB in-memory, fake LLM client."""

from __future__ import annotations

import os
import sys
from collections.abc import AsyncGenerator
from typing import Any
from unittest.mock import AsyncMock

import pytest
import pytest_asyncio


os.environ.setdefault("ANTHROPIC_API_KEY", "test-key")
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")


@pytest.fixture(autouse=True)
def _reset_settings_module(monkeypatch):
    """Forza il reload delle settings per cogliere DATABASE_URL e ANTHROPIC_API_KEY dei test."""
    for mod in list(sys.modules):
        if mod.startswith("app."):
            pass  # non rimuoviamo, ma le env già sono in place al primo import


@pytest_asyncio.fixture
async def db() -> AsyncGenerator[Any, None]:
    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

    from app.db.base import Base
    from app.db import models  # noqa: F401

    engine = create_async_engine("sqlite+aiosqlite:///:memory:", future=True)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    sm = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    async with sm() as session:
        yield session
    await engine.dispose()


class FakeLLMClient:
    """Mock di LLMClient. Restituisce risposte canned su quote di assistant_responses,
    oppure usa la callback get_response per generare risposte dinamiche.
    """

    def __init__(self, get_response=None):
        self.calls: list[dict[str, Any]] = []
        self.get_response = get_response or (lambda **kw: "Risposta di test. Come ti senti?")

    async def complete(self, **kwargs):
        self.calls.append(kwargs)
        purpose = kwargs.get("purpose")
        text = self.get_response(**kwargs) if callable(self.get_response) else self.get_response

        # Mock dell'oggetto LLMResponse + Message + usage
        class _Block:
            def __init__(self, type, **rest):
                self.type = type
                for k, v in rest.items():
                    setattr(self, k, v)

        class _Usage:
            def __init__(self):
                self.input_tokens = 100
                self.output_tokens = 50
                self.cache_read_input_tokens = 500
                self.cache_creation_input_tokens = 0

        class _Msg:
            def __init__(self, content_blocks):
                self.content = content_blocks
                self.usage = _Usage()

        # Se è una chiamata con tool_choice, restituisci un tool_use
        if kwargs.get("tool_choice"):
            tool_name = kwargs["tool_choice"].get("name")
            tool_input = text if isinstance(text, dict) else {"section_id": "0", "data": {}, "confidence": "media", "section_completed": False}
            msg = _Msg([_Block("tool_use", name=tool_name, input=tool_input)])
            text_str = ""
        else:
            msg = _Msg([_Block("text", text=str(text))])
            text_str = str(text)

        from app.llm.client import LLMResponse, LLMUsage

        return LLMResponse(
            text=text_str,
            raw=msg,
            usage=LLMUsage(100, 50, 500, 0, 0.001),
            model=kwargs.get("model", "fake"),
            duration_ms=10,
        )


@pytest.fixture
def fake_llm():
    return FakeLLMClient()
