"""LLM model listing service."""

from __future__ import annotations

import os
import time
from typing import Any

import httpx

_CACHE_TTL = 300
_cache: dict[str, Any] = {"expires": 0.0, "data": None}


def clear_model_cache() -> None:
    _cache["expires"] = 0.0
    _cache["data"] = None


class AiModelService:
    def __init__(self) -> None:
        self._default_provider = os.getenv("LLM_PROVIDER", "openai")
        self._default_model = os.getenv("LLM_DEFAULT_MODEL", "gpt-4o-mini")

    def is_llm_configured(self) -> bool:
        return bool(self.list_models()["items"])

    def list_models(self) -> dict[str, Any]:
        now = time.time()
        if _cache["data"] and now < _cache["expires"]:
            return _cache["data"]

        items: list[dict[str, str]] = []
        if self._ollama_enabled():
            items.extend(self._fetch_ollama_models())
        if self._openai_enabled():
            items.extend(self._fetch_openai_models())

        items = self._dedupe_items(items)
        default = self._resolve_default(items)
        providers = sorted({item["provider"] for item in items})
        result = {"items": items, "providers": providers, "default": default}
        _cache["expires"] = now + _CACHE_TTL
        _cache["data"] = result
        return result

    def validate_selection(self, provider: str | None, model: str | None) -> tuple[str, str]:
        listing = self.list_models()
        if not listing["items"]:
            raise ValueError("LLM is not configured")

        prov = provider or listing["default"]["provider"]
        mdl = model or listing["default"]["model"]
        allowed = {(item["provider"], item["model"]) for item in listing["items"]}
        if (prov, mdl) in allowed:
            return prov, mdl

        for item in listing["items"]:
            if item["provider"] == prov:
                return prov, item["model"]

        default = listing["default"]
        return default["provider"], default["model"]

    def _ollama_enabled(self) -> bool:
        return bool(os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").strip())

    def _openai_enabled(self) -> bool:
        return bool(os.getenv("OPENAI_API_KEY", "").strip())

    def _resolve_default(self, items: list[dict[str, str]]) -> dict[str, str]:
        if not items:
            return {"provider": self._default_provider, "model": self._default_model}

        preferred = {"provider": self._default_provider, "model": self._default_model}
        if any(i["provider"] == preferred["provider"] and i["model"] == preferred["model"] for i in items):
            return preferred

        for item in items:
            if item["provider"] == self._default_provider:
                return {"provider": item["provider"], "model": item["model"]}

        first = items[0]
        return {"provider": first["provider"], "model": first["model"]}

    @staticmethod
    def _dedupe_items(items: list[dict[str, str]]) -> list[dict[str, str]]:
        seen: set[tuple[str, str]] = set()
        unique: list[dict[str, str]] = []
        for item in items:
            key = (item["provider"], item["model"])
            if key in seen:
                continue
            seen.add(key)
            unique.append(item)
        return unique

    def _fetch_ollama_models(self) -> list[dict[str, str]]:
        base = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
        try:
            resp = httpx.get(f"{base}/api/tags", timeout=10.0)
            resp.raise_for_status()
            data = resp.json()
            items = []
            for m in data.get("models", []):
                name = m.get("name", "")
                if not name or "embed" in name.lower():
                    continue
                items.append({"provider": "ollama", "model": name, "label": name})
            return items
        except Exception:
            fallback = self._default_model if self._default_provider == "ollama" else "llama3.2"
            return [{"provider": "ollama", "model": fallback, "label": f"{fallback} (offline?)"}]

    def _fetch_openai_models(self) -> list[dict[str, str]]:
        try:
            from openai import OpenAI

            client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
            models = client.models.list()
            items = []
            for m in models.data:
                if "embed" in m.id.lower():
                    continue
                items.append({"provider": "openai", "model": m.id, "label": m.id})
            return items[:20] if items else []
        except Exception:
            fallback = self._default_model if self._default_provider == "openai" else "gpt-4o-mini"
            return [{"provider": "openai", "model": fallback, "label": f"{fallback} (offline?)"}]
