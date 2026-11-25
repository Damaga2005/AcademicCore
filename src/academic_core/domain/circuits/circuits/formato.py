# SPDX-License-Identifier: MIT
"""CI-15 §18.3 y §19.1: reglas comunes de los ficheros de Circuitos.

* **Versionado de formato**: `migra` comprueba `format`, rechaza con mensaje seguro una
  versión mayor desconocida o un `schema` que no es un entero ≥ 1, y aplica en orden las
  migraciones de las versiones menores (devolviendo qué pasos aplicó y el texto original,
  para que quien guarda haga la **copia de seguridad previa**). Hoy solo existe el `schema`
  1 de cada formato: el registro de migraciones está **vacío** y la ruta de migración solo
  está probada con registros sintéticos, no con un fichero antiguo real.
* **Determinismo**: `json_canonico` (claves ordenadas, separadores fijos, ASCII puro) y
  `digest_de`: los mismos datos dan siempre los mismos bytes y el mismo `sha256`.
* **Entrada hostil**: `lee_json_limitado` rechaza lo que supera `MAX_CIRCUIT_FILE_BYTES`, los
  `NaN`/`Infinity`, lo demasiado profundo y lo que no es un objeto.
* **Salida**: `nombre_fichero_seguro` (sin rutas, sin caracteres de control, sin nombres
  reservados de Windows).

Todo falla con `EntradaInvalida` y un mensaje sin rutas ni trazas.
"""

from __future__ import annotations

import copy
import hashlib
import json
import re
import unicodedata
from dataclasses import dataclass, field

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.errors import limite_superado

#: Tope del texto de un fichero importado (bytes UTF-8); §19.1 y §19.2 («20 MB»).
#: 20 MiB cumple el spec con cualquiera de las dos lecturas de «MB». Es el **único** tope de
#: tamaño de fichero importado de Circuitos: SPICE, `.lib`, ejercicios B.2 y biblioteca de
#: componentes lo leen de aquí (CI-16 E7, 2026-11-23; antes había 16 MiB, 20 MiB, 2 MiB y 1 MB).
MAX_CIRCUIT_FILE_BYTES = 20 * 1024 * 1024
MAX_PROFUNDIDAD_JSON = 64
#: CI-16 E1 (§19.2): componentes de un esquema en el editor (lo comprueba el repositorio al guardar)
MAX_COMPONENTES_ESQUEMA = 5000
MAX_NOMBRE = 80


def valida_nombre(nombre, que: str = "nombre") -> str:
    """El nombre limpio de un proyecto o circuito, o `ValueError`."""
    if not isinstance(nombre, str):
        raise ValueError(f"{que}: tiene que ser texto")
    n = nombre.strip()
    if not n:
        raise ValueError(f"{que}: no puede estar vacío")
    if len(n) > MAX_NOMBRE:
        raise ValueError(f"{que}: más de {MAX_NOMBRE} caracteres")
    if any(not ch.isprintable() for ch in n):
        raise ValueError(f"{que}: caracteres de control")
    return n


@dataclass(frozen=True)
class Migracion:
    """Resultado de `migra`: el documento al `schema` actual y lo que hizo falta."""

    doc: dict
    schema_original: int
    pasos: tuple = field(default_factory=tuple)      # (de, a) por cada paso aplicado

    @property
    def migrado(self) -> bool:
        return bool(self.pasos)


def json_canonico(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                      allow_nan=False)


def digest_de(obj) -> str:
    return "sha256:" + hashlib.sha256(json_canonico(obj).encode("ascii")).hexdigest()


def _profundidad(v, nivel=0) -> int:
    if nivel > MAX_PROFUNDIDAD_JSON:
        return nivel
    if isinstance(v, dict):
        return max([_profundidad(x, nivel + 1) for x in v.values()] or [nivel + 1])
    if isinstance(v, list):
        return max([_profundidad(x, nivel + 1) for x in v] or [nivel + 1])
    return nivel + 1


def _constante_no_finita(nombre):
    raise EntradaInvalida("JSON: números no finitos (NaN/Infinity) no se aceptan")


def lee_json_limitado(texto, max_bytes: int = MAX_CIRCUIT_FILE_BYTES) -> dict:
    """El objeto JSON de ``texto`` (str o bytes UTF-8) con los límites de §19.1."""
    if isinstance(texto, (bytes, bytearray)):
        if len(texto) > max_bytes:
            raise limite_superado(EntradaInvalida(f"el fichero supera {max_bytes} bytes"))
        try:
            texto = bytes(texto).decode("utf-8-sig")
        except UnicodeDecodeError:
            raise EntradaInvalida("el fichero no es texto UTF-8") from None
    elif not isinstance(texto, str):
        raise EntradaInvalida("el contenido tiene que ser texto")
    elif len(texto.encode("utf-8", "replace")) > max_bytes:
        raise limite_superado(EntradaInvalida(f"el fichero supera {max_bytes} bytes"))
    texto = texto.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    try:
        doc = json.loads(texto, parse_constant=_constante_no_finita)
    except EntradaInvalida:
        raise
    except RecursionError:
        raise limite_superado(EntradaInvalida(
            f"JSON demasiado anidado (más de {MAX_PROFUNDIDAD_JSON} niveles)")) from None
    except ValueError:
        raise EntradaInvalida("JSON roto") from None
    if not isinstance(doc, dict):
        raise EntradaInvalida("el documento tiene que ser un objeto JSON")
    if _profundidad(doc) > MAX_PROFUNDIDAD_JSON:
        raise limite_superado(EntradaInvalida(
            f"JSON demasiado anidado (más de {MAX_PROFUNDIDAD_JSON} niveles)"))
    return doc


def migra(doc: dict, formato: str, schema_actual: int, migraciones: dict | None = None,
          ) -> Migracion:
    """Lleva ``doc`` al ``schema_actual``; ``migraciones[v]`` convierte la versión v en la v+1."""
    migraciones = migraciones or {}
    if doc.get("format") != formato:
        raise EntradaInvalida(f"formato {str(doc.get('format'))[:30]!r}; se esperaba {formato!r}")
    schema = doc.get("schema")
    if isinstance(schema, bool) or not isinstance(schema, int) or schema < 1:
        raise EntradaInvalida(f"schema {str(schema)[:12]!r} no válido")
    if schema > schema_actual:
        raise EntradaInvalida(f"el fichero es de una versión más nueva ({schema}) que la "
                              f"de este programa ({schema_actual}): actualiza el programa")
    nuevo = copy.deepcopy(doc)
    pasos = []
    for v in range(schema, schema_actual):
        paso = migraciones.get(v)
        if paso is None:
            raise EntradaInvalida(f"no hay migración del schema {v} al {v + 1}")
        nuevo = paso(nuevo)
        if not isinstance(nuevo, dict):
            raise EntradaInvalida(f"la migración {v}→{v + 1} no devolvió un objeto")
        nuevo["schema"] = v + 1
        pasos.append((v, v + 1))
    return Migracion(nuevo, schema, tuple(pasos))


_RESERVADOS = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)),
               *(f"LPT{i}" for i in range(1, 10))}
_PROHIBIDOS = re.compile(r'[<>:"/\\|?*\x00-\x1f\x7f]')


def nombre_fichero_seguro(nombre: str, extension: str = "", defecto: str = "circuito") -> str:
    """Un nombre de fichero sin rutas ni caracteres de control, de a lo sumo 100 caracteres."""
    base = unicodedata.normalize("NFC", str(nombre or ""))
    base = re.sub(r"\.{2,}", "_", _PROHIBIDOS.sub("_", base)).strip(" .")
    if base.upper().split(".")[0] in _RESERVADOS:
        base = "_" + base
    base = base[:100].rstrip(" .") or defecto
    ext = re.sub(r"[^A-Za-z0-9]", "", str(extension))[:10]
    return f"{base}.{ext}" if ext else base


__all__ = ["MAX_CIRCUIT_FILE_BYTES", "MAX_PROFUNDIDAD_JSON", "MAX_NOMBRE", "valida_nombre", "Migracion", "json_canonico",
           "digest_de", "lee_json_limitado", "migra", "nombre_fichero_seguro"]
