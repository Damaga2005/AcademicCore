# SPDX-License-Identifier: MIT
"""F12 LLM provider boundary (infrastructure). Provider-agnostic by design.

``LLMProvider`` is the only contract the application layer depends on;
concrete backends live behind it and the academic domain never imports
one. Adapts the existing Phase-0 ``OllamaBackend`` rather than
duplicating it. No API keys, no cloud provider, no new dependency.
"""

from __future__ import annotations

import json
import socket
import time
import urllib.error
import urllib.parse
from dataclasses import dataclass
from typing import Protocol

from academic_core.engines.ai import OllamaBackend

LLM_SCHEMA = "f12-tutor-response/1"
DEFAULT_TIMEOUT_S = 30.0
MAX_CONTEXT_CHARS = 8000
MAX_RESPONSE_CHARS = 4000
MAX_IMAGE_BYTES = 8 * 1024 * 1024


@dataclass(frozen=True)
class LLMRequest:
    system_policy: str
    context: str
    task: str
    schema_version: str = LLM_SCHEMA
    max_tokens: int = 800
    timeout_s: float = DEFAULT_TIMEOUT_S
    images: tuple = ()          # bytes PNG/JPEG para modelos con visión

    def __post_init__(self) -> None:
        if len(self.context) > MAX_CONTEXT_CHARS:
            raise ValueError("context exceeds max size")
        if sum(len(b) for b in self.images) > MAX_IMAGE_BYTES:
            raise ValueError("images exceed max size")


@dataclass(frozen=True)
class LLMResponse:
    raw_text: str
    provider: str
    model: str
    latency_ms: int
    available: bool = True
    error_code: str = ""  # LLM_UNAVAILABLE | LLM_TIMEOUT | PROVIDER_ERROR


@dataclass(frozen=True)
class ProviderMetadata:
    provider: str
    model: str
    available: bool


class LLMProvider(Protocol):
    def generate(self, request: LLMRequest) -> LLMResponse: ...
    def metadata(self) -> ProviderMetadata: ...


class NullProvider:
    """LLM=OFF. Deterministic, no network, always unavailable."""

    def generate(self, request: LLMRequest) -> LLMResponse:
        return LLMResponse(raw_text="", provider="none", model="",
                            latency_ms=0, available=False,
                            error_code="LLM_UNAVAILABLE")

    def metadata(self) -> ProviderMetadata:
        return ProviderMetadata(provider="none", model="", available=False)


class OllamaProvider:
    """Adapter over the existing OllamaBackend. Zero automatic retries."""

    def __init__(self, host: str = "http://127.0.0.1:11434", model: str = ""):
        self._backend = OllamaBackend(host=host, model=model)

    def generate(self, request: LLMRequest) -> LLMResponse:
        prompt = (f"{request.system_policy}\n\n{request.task}\n\n"
                  f"Respond with a single JSON object matching schema "
                  f"{request.schema_version}. No prose outside the JSON.")
        started = time.monotonic()
        try:
            extra = {"images": tuple(request.images)} if request.images else {}
            text = self._backend.generate(request.context, prompt,
                                          timeout=request.timeout_s, **extra)
        except (socket.timeout, TimeoutError):
            return LLMResponse(raw_text="", provider="ollama",
                                model=self._backend.model, latency_ms=0,
                                available=False, error_code="LLM_TIMEOUT")
        except (urllib.error.URLError, OSError, ValueError,
                json.JSONDecodeError):
            return LLMResponse(raw_text="", provider="ollama",
                                model=self._backend.model, latency_ms=0,
                                available=False, error_code="PROVIDER_ERROR")
        latency_ms = int((time.monotonic() - started) * 1000)
        return LLMResponse(raw_text=text[:MAX_RESPONSE_CHARS], provider="ollama",
                            model=self._backend.model, latency_ms=latency_ms,
                            available=True)

    def metadata(self) -> ProviderMetadata:
        return ProviderMetadata(provider="ollama", model=self._backend.model,
                                available=True)


class LocalReader:
    """El modelo de Ollama que elige entre opciones cerradas (``application.statement_ai``). Sin Ollama, ``ready()`` es ``""`` y nadie llama a nada."""

    #: los probados leyendo enunciados, del que mejor lo hizo al que peor (docs/ux/LECTURA_CON_IA.md)
    TRIED = ("qwen3:4b", "qwen2.5:3b", "qwen2.5:1.5b", "qwen2.5:7b")

    def __init__(self, host: str = "http://127.0.0.1:11434", model: str = ""):
        host = host.strip().rstrip("/") or "127.0.0.1:11434"
        if "://" not in host:                               # OLLAMA_HOST admite «127.0.0.1:11434» y «0.0.0.0»
            host = "http://" + host
        self._backend = OllamaBackend(host=host.replace("//0.0.0.0", "//127.0.0.1"), model=model)
        self._wanted = model
        name = urllib.parse.urlsplit(self._backend.host).hostname or ""
        self._here = name in ("localhost", "127.0.0.1", "::1")     # Ajustes promete que el enunciado no sale del equipo

    def ready(self) -> str:
        """El modelo que se va a usar, o ``""`` si no está Ollama o no tiene ninguno de los probados. Pregunta a Ollama: fuera del hilo de la interfaz."""
        if not self._here:
            return ""
        try:
            names = self._backend.list_models()
        except (OSError, ValueError, KeyError, TypeError):
            return ""
        for name in (self._wanted,) if self._wanted else self.TRIED:
            if name in names or f"{name}:latest" in names:
                self._backend.model = name
                return name
        return ""

    def choose(self, system: str, message: str, schema: dict) -> dict:
        """Lo elegido, o ``{}`` si contesta algo que no es una elección. Si no contesta (se ha quedado sin memoria, tarda demasiado), ``OSError``."""
        try:
            return self._backend.choose(system, message, schema)
        except (ValueError, KeyError, TypeError):
            return {}
