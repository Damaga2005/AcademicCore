# SPDX-License-Identifier: MIT
"""CI-15 §18.1/§18.2: el proyecto de Circuitos como un fichero `circuits-project/1`.

Contiene, de un proyecto: sus circuitos (netlist canónica `*@`, notas y bloques) con su
historial de versiones, las bibliotecas de bloques y de componentes del usuario, los
cálculos con digest y los resultados de análisis con su digest, y los adjuntos del proyecto
(cuadernos, ejercicios resueltos, informes y bancos de medida; `proyecto_items`). El campo `digest` es el
`sha256` del contenido canónico sin él: **leer comprueba que el fichero no se ha alterado ni
truncado** (un fallo = rechazo entero).

`lee` **valida todo antes de que nadie escriba nada**: formato y `schema`, límites de
tamaño y de cantidad, nombres, que cada netlist y cada biblioteca se pueda leer con sus
lectores estrictos y que el sha de cada resultado case. Los datos importados son datos: no se
ejecuta nada.

Límites declarados: los cálculos y los resultados van por digest (clave global): al importar
a la misma base, los que ya existen no se duplican ni se reasignan (el llamador recibe la
cuenta). Los adjuntos viajan como copias dentro del fichero (clave opcional `items`: un
fichero sin adjuntos no la lleva y sus bytes y su digest no cambian). Los cuadernos y los
intentos que **no** se han adjuntado a un proyecto son por alumno y no viajan.
"""

from __future__ import annotations

import hashlib
import json

from academic_core.domain.circuits.circuit import Circuit
from academic_core.domain.circuits.circuits import formato as F
from academic_core.domain.circuits.circuits import proyecto_items as PI
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida

FORMATO_PROYECTO = "circuits-project/1"
SCHEMA_PROYECTO = 1
MAX_CIRCUITOS = 2000
MAX_VERSIONES_POR_CIRCUITO = 200
MAX_VERSIONES_TOTAL = 20000
MAX_CALCULOS = 50000
MAX_RESULTADOS = 20000
MAX_TEXTO = 8 * 1024 * 1024            # una netlist, un payload, una biblioteca

_PROJECT_KEYS = ("name", "subject_id", "topic_id", "description")
_CIRCUIT_KEYS = ("name", "netlist", "notes", "bloques", "versions")
_VERSION_KEYS = ("label", "timestamp", "netlist", "notes", "bloques")
_CALC_KEYS = ("digest", "circuit", "name", "equation", "inputs", "value", "unit", "engine",
              "timestamp")
_RESULT_KEYS = ("digest", "circuit", "analisis", "circuit_hash", "payload", "payload_sha",
                "creado")


def _cadenas(d, claves, donde, opcionales=()):
    if not isinstance(d, dict):
        raise EntradaInvalida(f"{donde}: no es un objeto")
    extra = set(d) - set(claves)
    if extra:
        raise EntradaInvalida(f"{donde}: campo desconocido {sorted(extra)[0][:20]!r}")
    for k in claves:
        if k in opcionales and k not in d:
            continue
        v = d.get(k)
        if not isinstance(v, str):
            raise EntradaInvalida(f"{donde}: «{k}» tiene que ser texto")
        if len(v) > MAX_TEXTO:
            raise EntradaInvalida(f"{donde}: «{k}» demasiado largo")


def construye(proyecto: dict, circuitos: list, block_library: str, component_library: str,
              calculos: list, resultados: list, items: list | None = None) -> str:
    """El texto del fichero (JSON canónico con su digest)."""
    doc = {"format": FORMATO_PROYECTO, "schema": SCHEMA_PROYECTO,
           "project": {k: str(proyecto.get(k, "")) for k in _PROJECT_KEYS},
           "circuits": [
               {"name": c["name"], "netlist": c["netlist"], "notes": c.get("notes", "") or "",
                "bloques": c.get("bloques", "[]") or "[]",
                "versions": [{k: (v.get(k, "") or "") for k in _VERSION_KEYS}
                             for v in c.get("versions", [])]}
               for c in sorted(circuitos, key=lambda c: c["name"])],
           "block_library": block_library or "[]",
           "component_library": component_library or "",
           "calculations": [{k: str(c[k]) for k in _CALC_KEYS}
                            for c in sorted(calculos, key=lambda c: c["digest"])],
           "results": [{k: str(r[k]) for k in _RESULT_KEYS}
                       for r in sorted(resultados, key=lambda r: r["digest"])]}
    if items:
        doc["items"] = [{k: str(i[k]) for k in PI.ITEM_KEYS}
                        for i in sorted(items, key=lambda i: (i["kind"], i["ref"]))]
    doc["digest"] = F.digest_de(doc)
    return F.json_canonico(doc) + "\n"


def lee(texto, migraciones: dict | None = None, validadores: dict | None = None) -> dict:
    """El proyecto validado de un fichero `circuits-project/1`; `EntradaInvalida` si no.

    `validadores` son los lectores de adjuntos que inyecta la aplicación (ver `proyecto_items`).
    """
    from academic_core.domain.circuits.circuits.biblioteca_componentes import ComponentLibrary
    from academic_core.domain.circuits.circuits.bloques import biblioteca_de_json
    crudo = F.lee_json_limitado(texto)
    mig = F.migra(crudo, FORMATO_PROYECTO, SCHEMA_PROYECTO, migraciones)
    doc = mig.doc
    if not mig.migrado:                  # un documento migrado ya no casa con su digest original
        declarado = doc.get("digest")
        sin = {k: v for k, v in doc.items() if k != "digest"}
        if not isinstance(declarado, str) or declarado != F.digest_de(sin):
            raise EntradaInvalida("el fichero del proyecto no casa con su huella: está "
                                  "alterado o incompleto")
    extra = set(doc) - {"format", "schema", "project", "circuits", "block_library",
                        "component_library", "calculations", "results", "digest", "items"}
    if extra:
        raise EntradaInvalida(f"campo desconocido {sorted(extra)[0][:20]!r}")
    _cadenas(doc.get("project"), _PROJECT_KEYS, "proyecto")
    try:
        F.valida_nombre(doc["project"]["name"], "nombre del proyecto")
    except ValueError as exc:
        raise EntradaInvalida(str(exc)) from None
    for clave in ("block_library", "component_library"):
        if not isinstance(doc.get(clave), str):
            raise EntradaInvalida(f"«{clave}» tiene que ser texto")
        if len(doc[clave]) > MAX_TEXTO:
            raise EntradaInvalida(f"«{clave}» demasiado largo")
    circuitos = doc.get("circuits")
    if not isinstance(circuitos, list) or len(circuitos) > MAX_CIRCUITOS:
        raise EntradaInvalida(f"de 0 a {MAX_CIRCUITOS} circuitos")
    nombres, total_v = set(), 0
    for c in circuitos:
        _cadenas({k: v for k, v in c.items() if k != "versions"} if isinstance(c, dict) else c,
                 ("name", "netlist", "notes", "bloques"), "circuito")
        if not isinstance(c.get("versions"), list):
            raise EntradaInvalida("circuito: «versions» tiene que ser una lista")
        if set(c) != set(_CIRCUIT_KEYS):
            raise EntradaInvalida("circuito: campos distintos de los esperados")
        try:
            F.valida_nombre(c["name"], "nombre del circuito")
        except ValueError as exc:
            raise EntradaInvalida(str(exc)) from None
        if c["name"] in nombres:
            raise EntradaInvalida(f"circuito repetido: {c['name'][:30]!r}")
        nombres.add(c["name"])
        if len(c["versions"]) > MAX_VERSIONES_POR_CIRCUITO:
            raise EntradaInvalida(f"más de {MAX_VERSIONES_POR_CIRCUITO} versiones en un circuito")
        total_v += len(c["versions"])
        if total_v > MAX_VERSIONES_TOTAL:
            raise EntradaInvalida(f"más de {MAX_VERSIONES_TOTAL} versiones")
        _leer_circuito(c["netlist"], c["bloques"], c["name"], biblioteca_de_json)
        for v in c["versions"]:
            _cadenas(v, _VERSION_KEYS, "versión")
            _leer_circuito(v["netlist"], v["bloques"], c["name"], biblioteca_de_json)
    try:
        if doc["block_library"].strip():
            biblioteca_de_json(doc["block_library"])
        if doc["component_library"].strip():
            ComponentLibrary.from_json(doc["component_library"])
    except EntradaInvalida:
        raise
    except Exception as exc:  # noqa: BLE001 — el lector estricto explica; sin rutas ni trazas
        raise EntradaInvalida(f"biblioteca ilegible: {str(exc)[:80]}") from None
    calculos = doc.get("calculations")
    if not isinstance(calculos, list) or len(calculos) > MAX_CALCULOS:
        raise EntradaInvalida(f"de 0 a {MAX_CALCULOS} cálculos")
    for c in calculos:
        _cadenas(c, _CALC_KEYS, "cálculo")
        if c["circuit"] and c["circuit"] not in nombres:
            raise EntradaInvalida("un cálculo apunta a un circuito que no está en el fichero")
    resultados = doc.get("results")
    if not isinstance(resultados, list) or len(resultados) > MAX_RESULTADOS:
        raise EntradaInvalida(f"de 0 a {MAX_RESULTADOS} resultados")
    for r in resultados:
        _cadenas(r, _RESULT_KEYS, "resultado")
        if r["circuit"] not in nombres:
            raise EntradaInvalida("un resultado apunta a un circuito que no está en el fichero")
        if hashlib.sha256(r["payload"].encode()).hexdigest() != r["payload_sha"]:
            raise EntradaInvalida("un resultado no casa con su huella")
        try:
            json.loads(r["analisis"]); json.loads(r["payload"])
        except ValueError:
            raise EntradaInvalida("un resultado trae JSON roto") from None
    doc["items"] = PI.valida_lista(doc.get("items", []), validadores)
    return doc


def _leer_circuito(netlist: str, bloques: str, nombre: str, biblioteca_de_json) -> None:
    try:
        Circuit.from_storage(netlist, nombre)
        biblioteca_de_json(bloques or "[]")
    except EntradaInvalida:
        raise
    except Exception as exc:  # noqa: BLE001 — sin rutas ni trazas hacia la interfaz
        raise EntradaInvalida(f"circuito {nombre[:30]!r} ilegible: {str(exc)[:80]}") from None


__all__ = ["FORMATO_PROYECTO", "SCHEMA_PROYECTO", "MAX_CIRCUITOS", "construye", "lee"]
