# SPDX-License-Identifier: MIT
"""Resolución conjunta de **foto del esquema + enunciado** en Circuitos.

1. Extrae la topología del esquema (nodos y referencias, con o sin valores) desde la foto
   mediante ``infrastructure/circuits_foto_esquema.py`` (OpenCV + Tesseract local).
2. Fusiona los valores y las preguntas del enunciado mediante ``circuit_desk.from_statement``
   (o usa los valores de la foto si el enunciado no se aporta).
3. Resuelve el circuito con el motor exacto (``circuit_desk.study`` + ``circuit_desk.answer``).
"""

from __future__ import annotations

from dataclasses import dataclass

from academic_core.application import circuit_desk as D
from academic_core.infrastructure import circuits_foto_esquema as CF


@dataclass(frozen=True)
class ResultadoFotoCircuito:
    netlist: str
    esquema: CF.EsquemaFoto
    hechos: D.Facts
    preguntas: tuple[str, ...]
    respuestas: tuple[D.Answer, ...]
    lectura: tuple[str, ...]
    avisos: tuple[str, ...]


def resolver_foto_y_enunciado(imagen_bytes: bytes, enunciado: str = "") -> ResultadoFotoCircuito:
    """Lee la foto del esquema, fusiona el enunciado (si se da) y resuelve las incógnitas."""
    esquema = CF.leer_esquema_imagen(imagen_bytes)
    avisos = list(esquema.avisos)
    texto_enunciado = enunciado.strip()

    if texto_enunciado:
        # Si la foto ya traía valores pero el enunciado también los da, dejamos solo la topología
        # en las referencias que el enunciado menciona para que from_statement los rellene limpiamente.
        wiring_base = "\n".join(f"{c.ref} {' '.join(c.nodos)}" + (f" {c.valor}" if c.valor and c.ref[0] in ("Q", "M", "D") else "") for c in esquema.componentes)
        try:
            fused = D.from_statement(texto_enunciado, wiring_base)
        except ValueError:
            # Si el enunciado solo pregunta sin dar todos los valores, conservar los valores leídos en la foto
            fused = D.from_statement(texto_enunciado, esquema.netlist)
        netlist = fused["text"]
        preguntas = tuple(fused["asks"])
        lectura = tuple(fused["read"])
    else:
        netlist = esquema.netlist
        lectura = ()
        preguntas = ()

    hechos = D.study(netlist)
    if hechos.error:
        raise CF.EsquemaFotoError(f"el circuito reconocido no se pudo resolver: {hechos.error}")

    if not preguntas and hechos.exit:
        preguntas = (f"V({hechos.exit})",)

    respuestas = tuple(D.answer(netlist, p) for p in preguntas)
    return ResultadoFotoCircuito(
        netlist=netlist,
        esquema=esquema,
        hechos=hechos,
        preguntas=preguntas,
        respuestas=respuestas,
        lectura=lectura,
        avisos=tuple(avisos),
    )


def _extraer_enunciado_de_captura(imagen_bytes: bytes) -> str:
    """Extrae las frases del enunciado de una captura única que contiene texto + esquema."""
    import re

    from academic_core.application import statement_ocr as O
    from academic_core.infrastructure import vision as V

    bruto = V.texto_documento(imagen_bytes)
    limpio = O.normalizar_texto_cientifico(bruto)
    lineas = []
    for ln in limpio.splitlines():
        s = ln.strip()
        if not s:
            continue
        if len(s.split()) >= 3 or re.search(r"[=?¿]|calcul|hall|determin|tensi[oó]n|corriente|potencia", s, re.I):
            lineas.append(s)
    return " ".join(lineas).strip()


def resolver_captura_examen(imagen_bytes: bytes) -> ResultadoFotoCircuito:
    """Resuelve una **única captura de examen** que incluye el texto del enunciado y la figura del circuito."""
    enunciado = _extraer_enunciado_de_captura(imagen_bytes)
    try:
        return resolver_foto_y_enunciado(imagen_bytes, enunciado)
    except Exception:
        return resolver_foto_y_enunciado(imagen_bytes, "")


def anotar_esquema_png(imagen_bytes: bytes, esquema: CF.EsquemaFoto) -> bytes:
    """Devuelve la vista previa PNG anotada con las cajas y nodos reconocidos."""
    return CF.anotar_esquema_png(imagen_bytes, esquema)


__all__ = ["ResultadoFotoCircuito", "anotar_esquema_png", "resolver_captura_examen", "resolver_foto_y_enunciado"]
