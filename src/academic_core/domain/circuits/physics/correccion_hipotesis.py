# SPDX-License-Identifier: MIT
"""Hipótesis físicas que el alumno escribe, contrastadas con los datos del problema.

Lista cerrada de afirmaciones. Cada una se juzga solo si los datos del enunciado la deciden; si no,
se dice que no se comprueba. No interpreta razonamientos.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Any

from academic_core.domain.circuits.physics import areas

_ROZAMIENTO = ("mu", "mu_e", "coeficiente_rozamiento_estatico", "coeficiente_rozamiento_cinetico")
_VISCOSO = ("b", "zeta", "amortiguamiento_relativo")
_OPS_VISCOSAS = ("friccion_viscosa_1d", "oscilador_amortiguado", "oscilador_forzado_estacionario",
                 "transmisibilidad_vibracion", "aislamiento_vibraciones_transmisibilidad")
_RESTITUCION = ("e", "coeficiente_restitucion_e")
_PROCESOS = {"isotermo": r"isoterm|temperatura (?:es )?constante", "isobaro": r"isobar|presion (?:es )?constante",
             "isocoro": r"isocor|volumen (?:es )?constante", "adiabatico": r"adiabatic|sin intercambio de calor"}


def _plano(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texto.lower()) if not unicodedata.combining(c))


def _datos(entrada: dict[str, Any], claves: tuple[str, ...]) -> list[tuple[str, float]]:
    return [(k, entrada[k]) for k in claves
            if k in entrada and isinstance(entrada[k], (int, float)) and not isinstance(entrada[k], bool)]


def _es(valor: float) -> str:
    return f"{valor:g}".replace(".", ",")


def _rozamiento(dice_que_hay: bool, operacion: str, entrada: dict[str, Any]):
    datos = _datos(entrada, _ROZAMIENTO)
    if not datos:
        if operacion == "cuna_sin_rozamiento":
            return (not dice_que_hay), "La cuña de este problema es sin rozamiento."
        return None, "El enunciado no da un coeficiente de rozamiento: no lo compruebo."
    con = [(k, v) for k, v in datos if v > 0]
    hay = bool(con)
    detalle = (f"El enunciado da un coeficiente de rozamiento {_es(con[0][1])}." if hay
               else "El coeficiente de rozamiento del enunciado es 0.")
    return hay == dice_que_hay, detalle


def _viscoso(operacion: str, entrada: dict[str, Any]):
    datos = _datos(entrada, _VISCOSO) if operacion in _OPS_VISCOSAS else []
    if not datos:
        return None, "Los datos no dicen nada del amortiguamiento: no lo compruebo."
    con = [(k, v) for k, v in datos if v > 0]
    return (not con), (f"El enunciado da amortiguamiento {con[0][0]} = {_es(con[0][1])}." if con
                       else "El amortiguamiento del enunciado es 0.")


def _choque(esperado: str, entrada: dict[str, Any]):
    datos = _datos(entrada, _RESTITUCION)
    if not datos:
        return None, "El enunciado no da el coeficiente de restitución: no lo compruebo."
    e = datos[0][1]
    cumple = {"elastico": e == 1, "inelastico": e < 1, "perfectamente": e == 0}[esperado]
    return cumple, f"El coeficiente de restitución del enunciado es {_es(e)}."


def juzgar(linea: str, operacion: str, entrada: dict[str, Any]) -> tuple[bool | None, str, str] | None:
    """(veredicto, comentario, trozo) de la primera hipótesis reconocida; ``None`` si no hay ninguna.

    Veredicto ``None``: se reconoce la afirmación pero los datos no la deciden.
    """
    texto = _plano(linea)
    #: (patrón, juicio); el primero que aparece manda, así que las negaciones van delante
    reglas = (
        (r"(?:sin|no hay|despreci\w+ (?:el )?|no existe)\s*(?:el )?rozamiento viscoso|"
         r"sin amortiguamiento|sin resistencia del aire|despreci\w+ la resistencia del aire",
         lambda: _viscoso(operacion, entrada)),
        (r"sin (?:rozamiento|friccion)|no hay (?:rozamiento|friccion)|"
         r"despreci\w+ (?:el rozamiento|la friccion)", lambda: _rozamiento(False, operacion, entrada)),
        (r"(?:con|hay|existe) (?:rozamiento|friccion)", lambda: _rozamiento(True, operacion, entrada)),
        (r"no se conserva la energia (?:cinetica|mecanica)", lambda: _choque("inelastico", entrada)),
        (r"se conserva la energia (?:cinetica|mecanica)|la energia (?:cinetica|mecanica) se conserva",
         lambda: _choque("elastico", entrada)),
        (r"(?:perfectamente|totalmente|completamente) inelastico", lambda: _choque("perfectamente", entrada)),
        (r"inelastico", lambda: _choque("inelastico", entrada)),
        (r"(?:choque|colision) (?:es )?elastic[oa]", lambda: _choque("elastico", entrada)),
    )
    for patron, juicio in reglas:
        m = re.search(patron, texto)
        if m:
            veredicto, comentario = juicio()
            return veredicto, comentario, linea[m.start():m.end()]
    for proceso, patron in _PROCESOS.items():
        m = re.search(patron, texto)
        if m and "proceso" in entrada:
            real = str(entrada["proceso"]).lower()
            real_ = "adiabatico" if real == "isoentropico" else real
            return proceso == real_, f"El proceso del enunciado es {real}.", linea[m.start():m.end()]
    m = re.search(r"no relativista|(?:aproximacion|limite|formula) clasic[oa]", texto)
    if m and areas.area_de_operacion(operacion) == "9.12.5":
        return False, "Este problema pide el cálculo relativista.", linea[m.start():m.end()]
    return None
