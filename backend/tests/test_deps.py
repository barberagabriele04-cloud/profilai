"""Test della dependency BYOK (Bring Your Own Key).

Il web server è solo-API: ogni chiamata richiede la key dell'utente nell'header,
e il server non usa mai una key propria.
"""

import pytest
from fastapi import HTTPException

from app.api.deps import user_llm_client
from app.llm.client import LLMClient


def test_without_key_raises_401():
    with pytest.raises(HTTPException) as exc:
        user_llm_client(x_anthropic_api_key=None)
    assert exc.value.status_code == 401


def test_blank_key_raises_401():
    with pytest.raises(HTTPException) as exc:
        user_llm_client(x_anthropic_api_key="   ")
    assert exc.value.status_code == 401


def test_with_key_builds_llm_client():
    client = user_llm_client(x_anthropic_api_key="sk-ant-test-userkey")
    assert isinstance(client, LLMClient)
