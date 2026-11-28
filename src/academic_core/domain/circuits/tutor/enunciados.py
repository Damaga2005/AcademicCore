# SPDX-License-Identifier: MIT
"""CI-14 (§16.5): variantes de **enunciado** redactadas por el modelo de lenguaje.

«Generar variantes de enunciado (solo texto: los números y la solución los pone el motor).» El
generador de ejercicios (CI-13, ``exercises/templates``) ya fija los datos y las fórmulas; el
modelo solo puede **redactar otra vez** el enunciado. Este módulo decide si una redacción vale:

1. **Cada número** del texto es, **exactamente** (en unidad base), uno de los datos del motor o una
   cifra del enunciado del motor: no
   se admite redondear («4,7 kΩ» no puede pasar a «5 kΩ»), ni números nuevos (una solución, un
   dato inventado, un «el doble»…).
2. **Cada dato** del motor aparece: una variante que pierde un dato es otro ejercicio.
3. Los nombres de componente son los del enunciado o de los datos.
4. No afirma «óptimo/mínimo» (§16.6.5) ni da resultados («la solución es…»).

Si no hay modelo o la redacción no pasa, se usa la **plantilla determinista** (el enunciado del
motor y la lista de datos). Es un verificador de **forma**: no comprueba que la redacción diga lo
mismo que el original (un «en serie» cambiado por «en paralelo» pasa); eso queda declarado.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.circuits.tutor import cifras as CF
from academic_core.domain.circuits.tutor import honestidad as HO

MAX_DATOS = 64
MAX_TEXTO = 4000
_PALABRAS_SOLUCION = ("la solución es", "la respuesta es", "el resultado es", "resulta ser")


class EnunciadoInvalido(ValueError):
    pass


@dataclass(frozen=True)
class Revision:
    ok: bool
    motivo: str = ""


def _base(valor: str) -> Decimal:
    from academic_core.domain.circuits.units import parse_quantity
    try:
        return Decimal(parse_quantity(str(valor).replace(",", ".")).to_base())
    except Exception as e:  # noqa: BLE001 - un dato ilegible del generador es un error del motor
        raise EnunciadoInvalido(f"dato ilegible {valor!r}: {e}") from None


def normaliza_datos(datos: dict) -> dict:
    if not isinstance(datos, dict) or not datos or len(datos) > MAX_DATOS:
        raise EnunciadoInvalido(f"datos: de 1 a {MAX_DATOS} pares nombre → valor")
    return {str(k): _base(v) for k, v in datos.items()}


def plantilla(enunciado: str, datos: dict) -> str:
    """El enunciado del motor con sus datos, tal cual (sin modelo)."""
    lista = "; ".join(f"{k} = {v}" for k, v in datos.items())
    return f"{enunciado.strip()}\nDatos: {lista}."


def revisa(texto: str, enunciado: str, datos: dict) -> Revision:
    """¿La redacción ``texto`` conserva exactamente los datos del motor y nada más?"""
    if not isinstance(texto, str) or not texto.strip():
        return Revision(False, "texto vacío")
    if len(texto) > MAX_TEXTO:
        return Revision(False, "texto demasiado largo")
    base = normaliza_datos(datos)
    valores = set(base.values())
    # las cifras del propio enunciado del motor («2.º orden», «t = 0») también son del motor
    for c in CF.extrae_cifras(enunciado):
        if c.valor.is_finite():
            valores.add(c.valor)
            if c.crudo is not None and c.unidad is None:
                valores.add(c.crudo)
    leidas = CF.extrae_cifras(texto)
    usados = set()
    for c in leidas:
        cand = {c.valor} | ({c.crudo} if c.crudo is not None and c.unidad is None else set())
        hit = cand & valores
        if not hit:
            return Revision(False, f"número que no es un dato del motor: {c.texto}"
                                   + (f" {c.unidad}" if c.unidad else ""))
        usados |= hit
    falta = [k for k, v in base.items() if v not in usados]
    if falta:
        return Revision(False, "faltan datos del motor: " + ", ".join(falta))
    ctx = CF.Contexto()
    ctx.anade_texto(enunciado)
    for k, v in datos.items():
        ctx.anade_texto(f"{k} = {v}")
    v = CF.verifica(texto, ctx)
    if v.nombres_nuevos:
        return Revision(False, "nombres que no están en el enunciado: " + ", ".join(v.nombres_nuevos))
    if HO.afirmaciones_no_certificadas(texto, False, ctx.nombres):
        return Revision(False, "afirma «óptimo/mínimo» sin certificación")
    bajo = texto.lower()
    if any(p in bajo for p in _PALABRAS_SOLUCION):
        return Revision(False, "la redacción da resultados: el enunciado no lleva la solución")
    return Revision(True)
