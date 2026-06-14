"""Test della dependency BYOK (Bring Your Own Key).

Verifica che il web server:
- in mock mode non richieda alcuna key,
- in modalità reale richieda la key dell'utente nell'header,
- non usi mai una key propria del server.
"""

import pytest
from fastapi import HTTPException

from app.api.deps import user_llm_client
from app.llm.client import LLMClient, set_mock_mode


@pytest.fixture
def real_mode():
    set_mock_mode(False)
    yield
    set_mock_mode(False)


@pytest.fixture
def mock_mode():
    set_mock_mode(True)
    yield
    set_mock_mode(False)


def test_mock_mode_returns_mock_client_without_key(mock_mode):
    from app.llm.fake_client import MockLLMClient

    client = user_llm_client(x_anthropic_api_key=None)
    assert isinstance(client, MockLLMClient)


def test_real_mode_without_key_raises_401(real_mode):
    with pytest.raises(HTTPException) as exc:
        user_llm_client(x_anthropic_api_key=None)
    assert exc.value.status_code == 401


def test_real_mode_with_blank_key_raises_401(real_mode):
    with pytest.raises(HTTPException) as exc:
        user_llm_client(x_anthropic_api_key="   ")
    assert exc.value.status_code == 401


def test_real_mode_with_key_builds_llm_client(real_mode):
    client = user_llm_client(x_anthropic_api_key="sk-ant-test-userkey")
    assert isinstance(client, LLMClient)
