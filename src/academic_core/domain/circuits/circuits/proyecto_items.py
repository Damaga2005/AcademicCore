# SPDX-License-Identifier: MIT
"""CI-15 §18.1: los adjuntos de un proyecto de Circuitos (cuadernos, ejercicios resueltos,
informes y bancos de medida).

Un adjunto es una **copia** inmutable de contenido que ya existe en otra parte (un cuaderno del
tutor, un intento corregido, un informe generado, una sesión `f8n-lab/1`), con su clase, una
referencia estable dentro de la clase, un título y el `sha256` del contenido. `valida` es el
único punto de entrada: cada clase tiene su lector estricto y **ningún contenido se ejecuta**.

El lector del banco de medida (`f8n-lab/1`) pertenece al laboratorio virtual y los motores de este
paquete **no pueden importarlo** (regla de dependencias, `test_n110_dependency_direction`): lo
inyecta la capa de aplicación (`extra`). **Sin ese lector un banco de medida se rehúsa** (falla cerrado).
"""

from __future__ import annotations

import hashlib
import json

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida

CLASES = ("cuaderno", "ejercicio", "informe", "banco_medida", "dibujo")
MAX_ITEMS = 5000
MAX_CONTENIDO = 4 * 1024 * 1024
MAX_REF = 200
MAX_TITULO = 200
ITEM_KEYS = ("kind", "ref", "titulo", "contenido", "sha", "creado")

_CUADERNO_KEYS = {"titulo", "enunciado", "esquema", "nivel", "explicacion", "sello", "resultados",
                  "hipotesis", "convenciones", "notas", "digest_traza", "verificado_cifras"}
_CUADERNO_TEXTOS = ("titulo", "enunciado", "esquema", "nivel", "explicacion", "sello", "notas",
                    "digest_traza")
_EJERCICIO_KEYS = {"digest", "correccion_digest", "plantilla", "nivel", "veredicto", "puntos",
                   "total", "errores", "pasos_fallados"}
_EJERCICIO_TEXTOS = ("digest", "correccion_digest", "plantilla", "veredicto", "puntos", "total")


def sha_de(contenido: str) -> str:
    return hashlib.sha256(contenido.encode("utf-8")).hexdigest()


def _json(contenido: str, que: str) -> dict:
    try:
        d = json.loads(contenido)
    except ValueError:
        raise EntradaInvalida(f"{que}: no es JSON") from None
    if not isinstance(d, dict):
        raise EntradaInvalida(f"{que}: tiene que ser un objeto JSON")
    return d


def _valida_cuaderno(contenido: str) -> None:
    d = _json(contenido, "cuaderno")
    # «diferencias» (CI-14, 2026-11-28: cambio de convención recalculado) es opcional: los
    # cuadernos guardados antes no la llevan
    if set(d) - {"diferencias"} != _CUADERNO_KEYS:
        raise EntradaInvalida("cuaderno: campos distintos de los esperados")
    dif = d.get("diferencias", [])
    if not isinstance(dif, list) or len(dif) > 50 or any(not isinstance(t, str) for t in dif):
        raise EntradaInvalida("cuaderno: «diferencias» tiene que ser una lista de textos")
    if any(not isinstance(d[k], str) for k in _CUADERNO_TEXTOS):
        raise EntradaInvalida("cuaderno: los campos de texto tienen que ser texto")
    if not isinstance(d["verificado_cifras"], bool):
        raise EntradaInvalida("cuaderno: «verificado_cifras» tiene que ser booleano")
    for clave, ancho in (("resultados", 2), ("hipotesis", 2), ("convenciones", 3)):
        v = d[clave]
        if not isinstance(v, list) or any(not isinstance(x, list) or len(x) != ancho
                                          for x in v):
            raise EntradaInvalida(f"cuaderno: «{clave}» mal formado")


def _valida_ejercicio(contenido: str) -> None:
    d = _json(contenido, "ejercicio")
    if set(d) != _EJERCICIO_KEYS:
        raise EntradaInvalida("ejercicio: campos distintos de los esperados")
    if any(not isinstance(d[k], str) for k in _EJERCICIO_TEXTOS):
        raise EntradaInvalida("ejercicio: los campos de texto tienen que ser texto")
    if not isinstance(d["nivel"], int) or isinstance(d["nivel"], bool):
        raise EntradaInvalida("ejercicio: «nivel» tiene que ser entero")
    for clave in ("errores", "pasos_fallados"):
        v = d[clave]
        if not isinstance(v, list) or any(not isinstance(x, str) for x in v):
            raise EntradaInvalida(f"ejercicio: «{clave}» tiene que ser una lista de texto")


def _valida_informe(contenido: str) -> None:
    if not contenido.strip():
        raise EntradaInvalida("informe: vacío")
    if "\x00" in contenido:
        raise EntradaInvalida("informe: contiene bytes nulos")


_VALIDADORES = {"cuaderno": _valida_cuaderno, "ejercicio": _valida_ejercicio,
                "informe": _valida_informe}


def valida(kind, ref, titulo, contenido, extra=None) -> dict:
    """Un adjunto validado (sin `creado`): `{kind, ref, titulo, contenido, sha}`.

    `extra` es `{clase: lector}` con los lectores que el dominio no puede importar
    (`banco_medida` y `dibujo`); un lector lanza `EntradaInvalida` si el contenido no vale.
    """
    if kind not in CLASES:
        raise EntradaInvalida(f"clase de adjunto desconocida: {str(kind)[:20]!r}")
    for nombre, v, lim in (("referencia", ref, MAX_REF), ("título", titulo, MAX_TITULO)):
        if not isinstance(v, str) or len(v) > lim or any(ord(c) < 32 for c in v):
            raise EntradaInvalida(f"{nombre}: texto de hasta {lim} caracteres sin controles")
    if not ref.strip():
        raise EntradaInvalida("referencia: vacía")
    if not isinstance(contenido, str):
        raise EntradaInvalida("contenido: tiene que ser texto")
    if len(contenido.encode("utf-8")) > MAX_CONTENIDO:
        raise EntradaInvalida(f"contenido: más de {MAX_CONTENIDO} bytes")
    lector = {**_VALIDADORES, **(extra or {})}.get(kind)
    if lector is None:
        raise EntradaInvalida(f"{kind}: no hay lector para validar este adjunto")
    lector(contenido)
    return {"kind": kind, "ref": ref, "titulo": titulo, "contenido": contenido,
            "sha": sha_de(contenido)}


def valida_lista(items, extra=None) -> list:
    """Valida los adjuntos de un fichero: formas, sha y unicidad `(kind, ref)`."""
    if not isinstance(items, list) or len(items) > MAX_ITEMS:
        raise EntradaInvalida(f"de 0 a {MAX_ITEMS} adjuntos")
    vistos, salida = set(), []
    for it in items:
        if not isinstance(it, dict) or set(it) != set(ITEM_KEYS):
            raise EntradaInvalida("adjunto: campos distintos de los esperados")
        if not isinstance(it["creado"], str) or len(it["creado"]) > 64:
            raise EntradaInvalida("adjunto: «creado» mal formado")
        if not isinstance(it["sha"], str):
            raise EntradaInvalida("adjunto: «sha» tiene que ser texto")
        ok = valida(it["kind"], it["ref"], it["titulo"], it["contenido"], extra)
        if ok["sha"] != it["sha"]:
            raise EntradaInvalida("un adjunto no casa con su huella")
        clave = (ok["kind"], ok["ref"])
        if clave in vistos:
            raise EntradaInvalida(f"adjunto repetido: {ok['ref'][:30]!r}")
        vistos.add(clave)
        salida.append({**ok, "creado": it["creado"]})
    return salida


__all__ = ["CLASES", "ITEM_KEYS", "MAX_ITEMS", "sha_de", "valida", "valida_lista"]
