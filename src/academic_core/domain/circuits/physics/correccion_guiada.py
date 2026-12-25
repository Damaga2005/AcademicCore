# SPDX-License-Identifier: MIT
"""Corrección paso a paso: el desarrollo del motor, con el estado de cada paso y pistas graduadas."""

from __future__ import annotations

import dataclasses
import math
import re
from typing import Any

from academic_core.domain.circuits.physics import correccion_escrita as escrita
from academic_core.domain.circuits.physics import correccion_unidades as unidades
from academic_core.domain.circuits.physics import simbolos_nombres as simbolos
from academic_core.domain.circuits.physics.calculadoras import calcular

BIEN, MAL, ARRASTRE, PENDIENTE = "bien", "mal", "arrastre", "pendiente"
_ESTADO = {escrita.BIEN: BIEN, escrita.MAL: MAL, escrita.ARRASTRE: ARRASTRE}
NIVELES_DE_PISTA = 3


@dataclasses.dataclass(frozen=True)
class PasoGuiado:
    numero: int
    nombre: str  # como se enseña
    estado: str
    linea: int | None  # línea del alumno que lo trata
    formula: str
    valor: float
    unidad: str
    comentario: str = ""

    def pista(self, nivel: int) -> str:
        """1: qué calcular. 2: con qué fórmula. 3: cuánto da."""
        texto = f"Calcula {self.nombre}."
        if nivel >= 2:
            texto += f" Usa {self.nombre} = {self.formula}." if self.formula else " No sale de una sola fórmula."
        if nivel >= 3:
            texto += f" Da {self.valor:.5g}".replace(".", ",") + (f" {self.unidad}" if self.unidad else "") + "."
        return texto


@dataclasses.dataclass(frozen=True)
class Guia:
    pasos: tuple[PasoGuiado, ...]
    siguiente: PasoGuiado | None
    correccion: escrita.CorreccionEscrita | None

    @property
    def hechos(self) -> int:
        return sum(p.estado == BIEN for p in self.pasos)


_FUNCIONES = frozenset("pi sqrt sin cos tan ln log log10 exp atan atan2 asin acos abs radians degrees hypot".split())


def _formula(expresion: str) -> str:
    """La expresión del motor con los nombres legibles; vacía si es un número suelto."""
    try:
        float(expresion)
        return ""
    except ValueError:
        pass
    expresion = expresion.replace("math.log(", "ln(").replace("math.", "")
    if re.search(r"[\[\]{}=]|\bfor\b|\bif\b", expresion) or set(re.findall(r"([A-Za-z_]\w*)\(", expresion)) - _FUNCIONES:
        return ""                                        # instrucciones del programa, no una fórmula
    return re.sub(r"[A-Za-z_]\w*", lambda m: m[0] if m[0] in _FUNCIONES else simbolos.texto(m[0]),
                  expresion).replace("**", "^").replace("*", "·")


def _se_llaman_igual(paso: str, resultado: str) -> bool:
    """Que dos números coincidan no basta: «v0x» y la posición tras un segundo pueden valer lo mismo."""
    palabras = [p for p in paso.lower().split("_") if len(p) >= 4]
    return paso == "x" or any(p in resultado.lower() for p in palabras)


def guiar(operacion: str, entrada: dict[str, Any], texto: str = "",
          tolerancia_relativa: float = 1e-3) -> Guia:
    """Estado de cada paso del desarrollo según lo escrito; sin texto, todos pendientes."""
    resultado = calcular({"operacion": operacion, "entrada": entrada})
    referencia = escrita._referencia_completa(operacion, entrada, resultado)
    pedidos = {n for n, _, _ in escrita._por_presentar(referencia, resultado)}
    pedidos |= {c for _, c, _ in escrita._por_presentar(referencia, resultado)}
    pasos: dict[str, dict[str, Any]] = {}
    dicho: dict[str, str] = {}
    igual_que: dict[str, str] = {}  # resultado que repite el valor de un paso → ese paso
    for p in referencia:
        nombre = p["nombre"].split("#")[0]
        if p["comprueba"] or ("suelto" in p and nombre not in pedidos):
            continue
        if "suelto" in p:
            gemelo = next((n for n, q in pasos.items()
                           if "suelto" not in q and math.isclose(q["valor"], p["valor"], rel_tol=1e-9)), None)
            if gemelo is not None:
                igual_que[nombre] = gemelo
                if simbolos.propios(nombre) and not simbolos.propios(gemelo) and _se_llaman_igual(gemelo, nombre):
                    dicho[gemelo] = simbolos.texto(nombre)      # el paso es ese resultado: con el nombre que se enseña
                continue
        pasos[nombre] = p  # en los bucles vale la última vuelta
    correccion = escrita.corregir_texto(operacion, entrada, texto, tolerancia_relativa) if texto.strip() else None
    dichos: dict[str, tuple[int, escrita.LineaCorregida]] = {}
    for n, linea in enumerate(correccion.lineas if correccion else (), 1):
        if linea.nombre and linea.marca in _ESTADO:
            dichos[igual_que[linea.nombre] if linea.nombre in igual_que else linea.nombre] = (n, linea)
    salida = []
    for i, (nombre, p) in enumerate(pasos.items(), 1):
        n, linea = dichos[nombre] if nombre in dichos else (None, None)
        unidad = p["unidad"] if "suelto" in p and p["unidad"] else \
            unidades.unidad_de(nombre, p["valor"], resultado.valores, resultado.unidades)
        salida.append(PasoGuiado(i, dicho[nombre] if nombre in dicho else simbolos.texto(nombre), _ESTADO[linea.marca] if linea else PENDIENTE, n,
                                 _formula(p["expresion"]), float(p["valor"]),
                                 "" if unidad in (None, "1", "adimensional") else unidad,
                                 linea.comentario if linea else ""))
    return Guia(tuple(salida), _siguiente(salida), correccion)


def _siguiente(pasos: list[PasoGuiado]) -> PasoGuiado | None:
    """Primero lo que está mal; si no, lo que sigue a lo último bien hecho."""
    for p in pasos:
        if p.estado == MAL:
            return p
    ultimo = max((p.numero for p in pasos if p.estado in (BIEN, ARRASTRE)), default=0)
    pendientes = [p for p in pasos if p.estado == PENDIENTE]
    if not ultimo:
        return pendientes[0] if pendientes else None
    return next((p for p in pendientes if p.numero > ultimo), None)
