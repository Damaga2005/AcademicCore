# SPDX-License-Identifier: MIT
"""CI-4 §7.3: asistente de nuevo componente (datos → `LibItem` validada → banco).

Tres pasos, los mismos en la UI y aquí (la UI solo pide los textos):

1. **Tipo** (`TIPOS`): la plantilla trae los parámetros del motor que ese
   tipo necesita, con los valores de la pieza de aula como punto de partida
   (para que no falte ninguno; el alumno los cambia).
2. **Datos**: nombre, categoría, procedencia y su referencia, valor o
   parámetros, límites (Vmax, Imax, Pmax) y notas. `crea_item` aplica la
   regla de §7.3 (`LibItem.valida`): una pieza de «hoja de datos» sin su
   referencia no se crea. Una pieza de «usuario» es física por defecto pero
   **sin verificar** (la UI lo avisa al colocarla).
3. **Banco** (`banco_caracterizacion.caracteriza_item`): las curvas de
   continua con el motor que la simulará, antes de guardarla.

No hay «modelo docente» desde el asistente: esa procedencia es la de las
piezas de serie del laboratorio.
"""

from __future__ import annotations

import re

from academic_core.domain.circuits.circuits.biblioteca_componentes import (
    CATEGORIAS,
    LIMITES,
    SERIE_AULA,
    LibItem,
)
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida

#: tipos que el asistente sabe crear → (pieza de aula de partida, categoría por defecto)
TIPOS = {"R": ("aula.R", "Pasivos"), "C": ("aula.C", "Pasivos"), "L": ("aula.L", "Pasivos"),
         "D": ("aula.D", "Diodos"), "Q": ("aula.Q.npn", "BJT"), "M": ("aula.M.n", "MOSFET"),
         "J": ("aula.J.n", "JFET")}
PROCEDENCIAS_ASISTENTE = ("usuario", "hoja de datos")
#: opciones de las claves de texto
POLARIDADES = {"Q": ("NPN", "PNP"), "M": ("NMOS", "PMOS"), "J": ("NCHAN", "PCHAN")}


def plantilla(tipo: str) -> dict:
    """Paso 1: los campos que pide el tipo con su valor de partida."""
    t = str(tipo or "").upper()
    if t not in TIPOS:
        raise EntradaInvalida(f"el asistente crea {', '.join(TIPOS)}; {tipo!r} no")
    base = SERIE_AULA.item(TIPOS[t][0])
    return {"kind": t, "category": TIPOS[t][1], "value_default": base.value_default,
            "params_default": dict(base.params_default),
            "polaridades": POLARIDADES.get(t, ())}


def _slug(texto: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "_", texto).strip("_").lower()


def crea_item(tipo: str, nombre: str, *, categoria: str = "", procedencia: str = "usuario",
              referencia: str = "", valor: str = "", parametros: dict | None = None,
              limites: dict | None = None, notas: str = "", tolerancia: str = "") -> LibItem:
    """Paso 2: la pieza validada; falla cerrado con **todos** los motivos."""
    p = plantilla(tipo)
    t = p["kind"]
    if procedencia not in PROCEDENCIAS_ASISTENTE:
        raise EntradaInvalida(f"procedencia {procedencia!r}: el asistente crea piezas de "
                              f"{' o '.join(PROCEDENCIAS_ASISTENTE)}")
    nombre = str(nombre or "").strip()
    if not nombre:
        raise EntradaInvalida("la pieza necesita un nombre")
    params = {k: str(v).strip() for k, v in (parametros or {}).items() if str(v).strip()}
    faltan = sorted(set(p["params_default"]) - set(params))
    if faltan:
        raise EntradaInvalida(f"faltan parámetros del motor: {', '.join(faltan)}")
    sobran = sorted(set(params) - set(p["params_default"]))
    if sobran:
        raise EntradaInvalida(f"parámetros que el motor no tiene para {t}: {', '.join(sobran)}")
    pol = params.get("polarity")
    if pol is not None and pol.upper() not in p["polaridades"]:
        raise EntradaInvalida(f"polaridad {pol!r}: es {' o '.join(p['polaridades'])}")
    if pol is not None:
        params["polarity"] = pol.upper()
    lim = {k: str(v).strip() for k, v in (limites or {}).items() if str(v).strip()}
    raras = sorted(set(lim) - set(LIMITES))
    if raras:
        raise EntradaInvalida(f"límites desconocidos: {', '.join(raras)}")
    if p["value_default"] and not str(valor or "").strip():
        raise EntradaInvalida(f"una {t} necesita su valor")
    item = LibItem(
        id=f"usr.{t.lower()}.{_slug(nombre) or 'pieza'}", kind=t, name=nombre,
        category=categoria or p["category"], provenance=procedencia,
        value_default=str(valor or "").strip() if p["value_default"] else "",
        params_default=params, tolerances={"value": tolerancia} if tolerancia else {},
        limits=lim, datasheet_ref=str(referencia or "").strip(), notes=str(notas or "").strip(),
        tags=("asistente",))
    if item.category not in CATEGORIAS:
        raise EntradaInvalida(f"categoría {item.category!r} desconocida")
    fallos = item.valida()
    if fallos:
        raise EntradaInvalida("; ".join(fallos))
    return item


__all__ = ["POLARIDADES", "PROCEDENCIAS_ASISTENTE", "TIPOS", "crea_item", "plantilla"]
