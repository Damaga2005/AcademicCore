# SPDX-License-Identifier: MIT
"""Comprobación de disponibilidad del servidor local Ollama (loopback 127.0.0.1)."""

from __future__ import annotations

import json
import urllib.request


def probe_local_ollama(timeout: float = 0.35) -> tuple[bool, str]:
    """Comprueba si Ollama responde en ``http://127.0.0.1:11434/api/tags``."""
    try:
        with urllib.request.urlopen("http://127.0.0.1:11434/api/tags", timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
        models = [m.get("name", "") for m in data.get("models", []) if isinstance(m, dict)]
        return True, (models[0] if models else "Ollama activo")
    except Exception:  # noqa: BLE001
        return False, ""
