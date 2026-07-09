"""Tests for AiModelService."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from app.agent.ai_model_service import AiModelService, clear_model_cache


@pytest.fixture(autouse=True)
def _clear_cache():
    clear_model_cache()
    yield
    clear_model_cache()


def test_list_models_includes_both_providers(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    monkeypatch.setenv("LLM_DEFAULT_MODEL", "gpt-4o-mini")
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://ollama:11434")

    mock_resp = MagicMock()
    mock_resp.raise_for_status = MagicMock()
    mock_resp.json.return_value = {"models": [{"name": "qwen3:8b"}, {"name": "nomic-embed-text"}]}

    openai_models = MagicMock()
    openai_models.data = [MagicMock(id="gpt-4o-mini"), MagicMock(id="text-embedding-3-small")]

    with (
        patch("app.agent.ai_model_service.httpx.get", return_value=mock_resp),
        patch("openai.OpenAI") as openai_cls,
    ):
        openai_cls.return_value.models.list.return_value = openai_models
        result = AiModelService().list_models()

    providers = {item["provider"] for item in result["items"]}
    assert providers == {"ollama", "openai"}
    assert result["providers"] == ["ollama", "openai"]
    assert any(item["model"] == "qwen3:8b" for item in result["items"])
    assert any(item["model"] == "gpt-4o-mini" for item in result["items"])
    assert all("embed" not in item["model"] for item in result["items"])


def test_list_models_openai_only_when_no_ollama_url(monkeypatch):
    monkeypatch.delenv("OLLAMA_BASE_URL", raising=False)
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")

    openai_models = MagicMock()
    openai_models.data = [MagicMock(id="gpt-4o-mini")]

    with patch("openai.OpenAI") as openai_cls:
        openai_cls.return_value.models.list.return_value = openai_models
        # OLLAMA_BASE_URL defaults to localhost — disable by empty override in service
        with patch.object(AiModelService, "_ollama_enabled", return_value=False):
            result = AiModelService().list_models()

    assert result["providers"] == ["openai"]
