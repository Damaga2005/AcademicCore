# SPDX-License-Identifier: MIT
"""Formato canónico ``signals-lab/1`` (SIGNALS_LAB.md Anexo C, §5.2, §27.5).

Extiende la filosofía de ``dsp/report.py`` (``DspDocument``):
- serialización JSON canónica (claves ordenadas, mismos bytes, mismo digest SHA-256);
- validación estricta de identificadores, esquema, profundidad y tamaño;
- redondeo a 12 cifras significativas para números flotantes de vía rápida en el digest;
- no persiste muestras de audio brutas por defecto (solo especificación o hash);
- rechazo cerrado (``SignalsError``) ante esquemas desconocidos o entradas malformadas.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Mapping, Optional, Tuple

from .errors import SignalsError, SignalsStatus, engine_entry

SCHEMA = "signals-lab/1"
ENGINE_VERSION = "sg/1"
_ID_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_.-]{0,63}$")
_MAX_DEPTH = 16
_MAX_JSON_BYTES = 2 * 1024 * 1024  # 2 MiB


def _validate_id(name: str, kind: str) -> None:
    if not isinstance(name, str) or not _ID_RE.match(name):
        raise SignalsError(
            SignalsStatus.INVALID,
            f"Identificador de {kind} inválido: {name!r} (debe cumplir {_ID_RE.pattern})",
        )


def _check_depth(obj: Any, depth: int = 0) -> None:
    if depth > _MAX_DEPTH:
        raise SignalsError(SignalsStatus.INVALID, f"Profundidad JSON superior al máximo permitido ({_MAX_DEPTH})")
    if isinstance(obj, Mapping):
        for v in obj.values():
            _check_depth(v, depth + 1)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            _check_depth(v, depth + 1)


def _canonicalize_value(val: Any) -> Any:
    """Normaliza valores para digest determinista (12 cifras significativas en float)."""
    if isinstance(val, bool) or val is None or isinstance(val, (int, str)):
        return val
    if isinstance(val, float):
        if not math.isfinite(val):
            raise SignalsError(SignalsStatus.INVALID, "No se admiten valores float no finitos en signals-lab/1")
        return float(f"{val:.12g}")
    if isinstance(val, Mapping):
        return {str(k): _canonicalize_value(val[k]) for k in sorted(val.keys(), key=str)}
    if isinstance(val, (list, tuple)):
        return [_canonicalize_value(v) for v in val]
    raise SignalsError(SignalsStatus.INVALID, f"Tipo no serializable en signals-lab/1: {type(val).__name__}")


@dataclass(frozen=True)
class SignalsDocument:
    """Documento canónico de proyecto/experimento ``signals-lab/1``."""

    meta: Dict[str, str] = field(default_factory=lambda: {"autor": "", "asignatura": "SST", "practica": "", "creado": "", "notas": ""})
    seed: int = 20260930
    conventions: Dict[str, Any] = field(
        default_factory=lambda: {"db_of": "amplitude", "window_symmetric": True, "spectrum": "bilateral"}
    )
    signals: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    systems: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    filters: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    readings: Tuple[Dict[str, Any], ...] = ()
    experiments: Tuple[Dict[str, Any], ...] = ()
    results: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    schema: str = SCHEMA
    engine_version: str = ENGINE_VERSION

    def __post_init__(self) -> None:
        if self.schema != SCHEMA:
            raise SignalsError(SignalsStatus.INVALID, f"Esquema desconocido: {self.schema!r} (esperado {SCHEMA!r})")
        if not isinstance(self.seed, int) or isinstance(self.seed, bool):
            raise SignalsError(SignalsStatus.INVALID, "seed debe ser un entero")
        for key in self.signals:
            _validate_id(key, "señal")
        for key in self.systems:
            _validate_id(key, "sistema")
        for key in self.filters:
            _validate_id(key, "filtro")
        for key in self.results:
            _validate_id(key, "resultado")
        for exp in self.experiments:
            if "id" in exp:
                _validate_id(str(exp["id"]), "experimento")

    def to_dict(self, *, strip_raw_samples: bool = True) -> Dict[str, Any]:
        sigs: Dict[str, Any] = {}
        for k, v in sorted(self.signals.items()):
            entry = dict(v)
            if strip_raw_samples and entry.get("samples") is not None:
                entry["samples"] = None
            sigs[k] = entry
        payload = {
            "schema": self.schema,
            "engine_version": self.engine_version,
            "meta": dict(self.meta),
            "seed": self.seed,
            "conventions": dict(self.conventions),
            "signals": sigs,
            "systems": dict(self.systems),
            "filters": dict(self.filters),
            "readings": [dict(r) for r in self.readings],
            "experiments": [dict(e) for e in self.experiments],
            "results": dict(self.results),
        }
        _check_depth(payload)
        return _canonicalize_value(payload)

    def dumps(self, *, indent: Optional[int] = 2, strip_raw_samples: bool = True) -> str:
        payload = self.to_dict(strip_raw_samples=strip_raw_samples)
        if indent is None:
            return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        return json.dumps(payload, sort_keys=True, indent=indent, ensure_ascii=False)

    @property
    def digest(self) -> str:
        canonical = self.dumps(indent=None, strip_raw_samples=True).encode("utf-8")
        return "sha256:" + hashlib.sha256(canonical).hexdigest()

    @classmethod
    @engine_entry
    def loads(cls, raw: str) -> "SignalsDocument":
        if not isinstance(raw, str):
            raise SignalsError(SignalsStatus.INVALID, "El contenido JSON debe ser una cadena")
        if len(raw.encode("utf-8")) > _MAX_JSON_BYTES:
            raise SignalsError(SignalsStatus.INVALID, f"Documento excede el tamaño máximo ({_MAX_JSON_BYTES} bytes)")
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise SignalsError(SignalsStatus.INVALID, f"JSON malformado: {exc}") from exc
        if not isinstance(data, dict):
            raise SignalsError(SignalsStatus.INVALID, "La raíz del documento signals-lab/1 debe ser un objeto JSON")
        _check_depth(data)
        schema = data.get("schema")
        if schema != SCHEMA:
            raise SignalsError(SignalsStatus.INVALID, f"Esquema no soportado: {schema!r}")
        return cls(
            meta=dict(data.get("meta") or {}),
            seed=data.get("seed", 0),
            conventions=dict(data.get("conventions") or {}),
            signals=dict(data.get("signals") or {}),
            systems=dict(data.get("systems") or {}),
            filters=dict(data.get("filters") or {}),
            readings=tuple(data.get("readings") or ()),
            experiments=tuple(data.get("experiments") or ()),
            results=dict(data.get("results") or {}),
            schema=schema,
            engine_version=str(data.get("engine_version") or ENGINE_VERSION),
        )


@engine_entry
def compare_signals_documents(a: SignalsDocument, b: SignalsDocument) -> Dict[str, Any]:
    """Compara dos documentos ``signals-lab/1`` por digest y secciones."""
    if not isinstance(a, SignalsDocument) or not isinstance(b, SignalsDocument):
        raise SignalsError(SignalsStatus.INVALID, "Se requieren dos SignalsDocument")
    da, db = a.to_dict(), b.to_dict()
    diff_keys = sorted(k for k in set(da) | set(db) if da.get(k) != db.get(k))
    return {
        "equal": a.digest == b.digest,
        "digest_a": a.digest,
        "digest_b": b.digest,
        "diff_sections": diff_keys,
    }
