"""Wrapper attorno all'SDK Anthropic con:
- routing modello per task (interview / extraction / synthesis)
- supporto prompt caching (cache_control ephemeral)
- parsing usage e logging telemetria su api_call_log
- soglia di allerta cumulativa per sessione

API design:
- `LLMClient.complete(messages, system_blocks, model, purpose, ...)` è l'unico entry point
- system_blocks è una list[dict] dove ogni dict ha shape:
    {"text": "...", "cache": True|False}
  Il wrapper si occupa di costruire il formato corretto per Anthropic (lista di
  content blocks, con cache_control={"type": "ephemeral"} sui blocchi marcati).

Riferimento: https://docs.claude.com/en/api/prompt-caching
"""

import logging
import time
from dataclasses import dataclass
from typing import Any

from anthropic import AsyncAnthropic
from anthropic.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.pricing import compute_cost_usd
from app.core.settings import settings
from app.db.models import ApiCallLog

logger = logging.getLogger(__name__)


@dataclass
class SystemBlock:
    text: str
    cache: bool = False


@dataclass
class LLMUsage:
    input_tokens: int
    output_tokens: int
    cache_read_tokens: int
    cache_write_tokens: int
    cost_usd: float


@dataclass
class LLMResponse:
    text: str
    """Concatenazione di tutti i content block di tipo 'text' della risposta."""

    raw: Message
    """Oggetto Message originale per accesso a tool_use, stop_reason, ecc."""

    usage: LLMUsage
    model: str
    duration_ms: int


def _system_payload(blocks: list[SystemBlock]) -> list[dict[str, Any]]:
    """Trasforma la lista di SystemBlock in payload `system` per l'API.

    L'API accetta `system` come stringa o come list[dict]. Per il caching servono
    blocchi separati con cache_control sui blocchi cacheable.
    """
    payload = []
    for b in blocks:
        entry: dict[str, Any] = {"type": "text", "text": b.text}
        if b.cache:
            entry["cache_control"] = {"type": "ephemeral"}
        payload.append(entry)
    return payload


def _extract_text(message: Message) -> str:
    parts = []
    for block in message.content:
        if block.type == "text":
            parts.append(block.text)
    return "".join(parts)


def _parse_usage(message: Message, model: str) -> LLMUsage:
    """Estrae usage dal Message Anthropic e calcola il costo.

    L'usage espone:
    - input_tokens: token nuovi (non da cache)
    - output_tokens
    - cache_read_input_tokens: serviti da cache (10% prezzo)
    - cache_creation_input_tokens: scritti in cache (125% prezzo a 5min)
    """
    u = message.usage
    input_tokens = getattr(u, "input_tokens", 0) or 0
    output_tokens = getattr(u, "output_tokens", 0) or 0
    cache_read = getattr(u, "cache_read_input_tokens", 0) or 0
    cache_write = getattr(u, "cache_creation_input_tokens", 0) or 0

    cost = compute_cost_usd(
        model=model,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        cache_read_tokens=cache_read,
        cache_write_tokens=cache_write,
    )
    return LLMUsage(
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        cache_read_tokens=cache_read,
        cache_write_tokens=cache_write,
        cost_usd=cost,
    )


class LLMClient:
    def __init__(self, api_key: str | None = None) -> None:
        self._client = AsyncAnthropic(api_key=api_key or settings.anthropic_api_key)

    async def complete(
        self,
        *,
        messages: list[dict[str, Any]],
        system_blocks: list[SystemBlock],
        model: str,
        purpose: str,
        max_tokens: int = 1024,
        temperature: float = 0.7,
        tools: list[dict[str, Any]] | None = None,
        tool_choice: dict[str, Any] | None = None,
        db_session: AsyncSession | None = None,
        user_id: str | None = None,
        session_id: str | None = None,
    ) -> LLMResponse:
        """Esegue una chiamata Messages.

        Logga su api_call_log se `db_session` è fornita.
        """
        kwargs: dict[str, Any] = {
            "model": model,
            "max_tokens": max_tokens,
            "system": _system_payload(system_blocks),
            "messages": messages,
        }
        # Opus 4.7 ha deprecato `temperature` (e altri reasoning models potrebbero seguire).
        # Lo passiamo solo dove è ancora supportato.
        if not model.startswith("claude-opus-4-7"):
            kwargs["temperature"] = temperature
        if tools:
            kwargs["tools"] = tools
        if tool_choice:
            kwargs["tool_choice"] = tool_choice

        t0 = time.perf_counter()
        error_msg: str | None = None
        try:
            message = await self._client.messages.create(**kwargs)
        except Exception as exc:
            error_msg = f"{type(exc).__name__}: {exc}"
            duration_ms = int((time.perf_counter() - t0) * 1000)
            if db_session is not None:
                await _log_call(
                    db_session,
                    user_id=user_id,
                    session_id=session_id,
                    purpose=purpose,
                    model=model,
                    usage=LLMUsage(0, 0, 0, 0, 0.0),
                    duration_ms=duration_ms,
                    error=error_msg,
                )
            logger.exception("LLM call failed (purpose=%s, model=%s)", purpose, model)
            raise

        duration_ms = int((time.perf_counter() - t0) * 1000)
        usage = _parse_usage(message, model)

        if db_session is not None:
            await _log_call(
                db_session,
                user_id=user_id,
                session_id=session_id,
                purpose=purpose,
                model=model,
                usage=usage,
                duration_ms=duration_ms,
                error=None,
            )

        logger.info(
            "LLM call ok purpose=%s model=%s duration_ms=%d "
            "in=%d out=%d cache_r=%d cache_w=%d cost=$%.4f",
            purpose,
            model,
            duration_ms,
            usage.input_tokens,
            usage.output_tokens,
            usage.cache_read_tokens,
            usage.cache_write_tokens,
            usage.cost_usd,
        )

        return LLMResponse(
            text=_extract_text(message),
            raw=message,
            usage=usage,
            model=model,
            duration_ms=duration_ms,
        )


async def _log_call(
    db: AsyncSession,
    *,
    user_id: str | None,
    session_id: str | None,
    purpose: str,
    model: str,
    usage: LLMUsage,
    duration_ms: int,
    error: str | None,
) -> None:
    entry = ApiCallLog(
        user_id=user_id,
        session_id=session_id,
        purpose=purpose,
        model=model,
        input_tokens=usage.input_tokens,
        output_tokens=usage.output_tokens,
        cache_read_tokens=usage.cache_read_tokens,
        cache_write_tokens=usage.cache_write_tokens,
        cost_usd=usage.cost_usd,
        duration_ms=duration_ms,
        error=error,
    )
    db.add(entry)
    await db.flush()


_default_client: LLMClient | None = None
_runtime_mock_override: bool | None = None
"""Override runtime del flag mock_llm (None = usa settings.mock_llm).
Modificato via POST /api/config/mode per cambiare modalità senza riavviare il server."""


def _mock_enabled() -> bool:
    return settings.mock_llm if _runtime_mock_override is None else _runtime_mock_override


def get_mock_mode() -> bool:
    """True se il client attualmente attivo è il MockLLMClient."""
    return _mock_enabled()


def set_mock_mode(enabled: bool) -> None:
    """Cambia la modalità a runtime. Resetta il client cached."""
    global _runtime_mock_override, _default_client
    _runtime_mock_override = enabled
    _default_client = None


def get_llm_client() -> LLMClient:
    global _default_client
    if _default_client is None:
        if _mock_enabled():
            from app.llm.fake_client import MockLLMClient

            logger.warning(
                "Using MockLLMClient (no API calls, $0 cost). Switch via POST /api/config/mode."
            )
            _default_client = MockLLMClient()  # type: ignore[assignment]
        else:
            _default_client = LLMClient()
    return _default_client
