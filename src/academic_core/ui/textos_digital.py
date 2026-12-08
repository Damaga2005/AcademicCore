# SPDX-License-Identifier: MIT
"""Catálogo de textos de la página «Diseño digital» (DL-13, §16.2).

Las cadenas migradas se piden por clave con :func:`t`; para añadir un idioma basta con
otra entrada en ``TEXTOS`` con las mismas claves (:func:`faltan` dice cuáles le faltan) y
elegirla con :func:`usar`. La lógica no cambia.

**Migración parcial**: están aquí los títulos de las pestañas y los textos del cálculo en
segundo plano y de la accesibilidad del editor añadidos en DL-13. El resto de la página
sigue con literales en el código; ``tests/test_dl13_textos_regional.py`` los cuenta y la
cifra solo puede bajar.
"""

from __future__ import annotations

ES: dict[str, str] = {
    # pestañas de la página
    "pestana.captura": "Captura",
    "pestana.editor": "Editor de circuito",
    "pestana.tabla": "Tabla de verdad",
    "pestana.algebra": "Álgebra",
    "pestana.karnaugh": "Karnaugh y síntesis",
    "pestana.comprobacion": "Comprobación",
    "pestana.paso_a_paso": "Paso a paso",
    "pestana.calculadoras": "Calculadoras",
    "pestana.secuencial": "Secuencial",
    "pestana.intercambio": "Importar / Exportar",
    "pestana.desde_imagen": "Desde imagen",
    "pestana.ejercicios": "Ejercicios y proyectos",
    # cálculo en segundo plano (Álgebra, Karnaugh)
    "calculo.cancelar": "Cancelar",
    "calculo.calculando": "Calculando… (se puede cancelar)",
    "calculo.avance": "Calculando… {que} (se puede cancelar)",
    "calculo.cancelando": "Cancelando…",
    "calculo.cancelado": "Cálculo cancelado.",
    "calculo.simplificacion_cancelada": "Simplificación cancelada.",
    "calculo.error_inesperado": "✘ Error inesperado: {error}",
    "avance.algebra": "{k} pasos del álgebra",
    "avance.qm": "{k} nodos en la búsqueda del mínimo",
    "avance.multisalida": "{k} combinaciones de coberturas revisadas",
    "accesible.cancelar_simplificacion": "Cancelar la simplificación",
    "accesible.cancelar_sintesis": "Cancelar la síntesis",
    "accesible.cancelar_multisalida": "Cancelar la multisalida",
    "accesible.cancelar_realizacion": "Cancelar la realización",
    # editor: descripción textual y valores (§16.1)
    "editor.descripcion.pestana": "Descripción",
    "editor.descripcion.nombre": "Descripción textual del circuito",
    "editor.descripcion.ayuda": ("Cada elemento con sus entradas y salidas y, en vivo, lo que "
                                 "vale cada señal (Ctrl+Mayús+D)"),
    "editor.descripcion.en_vivo": "Modo en vivo: se dice lo que vale cada señal.",
    "editor.leyenda_valores": ("En vivo: 1 es un trazo grueso, 0 uno fino, X raya y punto, Z "
                               "discontinuo; cada cable lleva su valor escrito (Ctrl+Mayús+D: "
                               "descripción en texto)."),
}

TEXTOS: dict[str, dict[str, str]] = {"es": ES}
_actual = "es"


def t(clave: str, **campos) -> str:
    """El texto de ``clave`` en el idioma en uso (con ``campos`` sustituidos). Una clave
    que no existe es un error de programación: ``KeyError``."""
    texto = TEXTOS[_actual][clave]
    return texto.format(**campos) if campos else texto


def usar(idioma: str) -> None:
    """Elige el idioma; tiene que tener todas las claves del español."""
    if idioma not in TEXTOS:
        raise KeyError(f"idioma sin textos: {idioma!r}")
    if faltan(idioma):
        raise KeyError(f"al idioma {idioma!r} le faltan claves: {sorted(faltan(idioma))}")
    global _actual
    _actual = idioma


def idioma() -> str:
    return _actual


def faltan(idioma: str) -> set[str]:
    """Claves del español que no tiene ``idioma``."""
    return set(ES) - set(TEXTOS.get(idioma, {}))


__all__ = ["ES", "TEXTOS", "faltan", "idioma", "t", "usar"]
