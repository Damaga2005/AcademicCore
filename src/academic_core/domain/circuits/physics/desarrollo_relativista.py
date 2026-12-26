# SPDX-License-Identifier: MIT
"""Fórmulas de colisiones y desintegraciones relativistas (ver ``desarrollo.py``).

Las energías se llevan en julios y los momentos en kg·m/s. El camino es siempre el mismo: lo que se conserva en el
laboratorio, la energía disponible en el centro de masas, el reparto entre los productos y la vuelta al laboratorio.
"""

from __future__ import annotations

from .desarrollo import Ley

_KG = r"kg\cdot m/s"
_C = {"c": "c|=c|m/s"}


def _reposo(m: str) -> str:
    return rf"\left(«{m}»·«c»^{{2}}\right)^{{2}}"


def _entrada(raiz: str = "sqrt_s_J") -> tuple[dict[str, str], list[tuple[str, str, str]]]:
    """Proyectil con energía total E sobre un blanco en reposo: lo que se conserva y el centro de masas."""
    return _C | {
        "a": "m_{a}|masa_proyectil_kg|kg", "b": "m_{b}|masa_blanco_kg|kg", "E": "E_{a}|energia_proyectil_total_J|J", "p": f"p||{_KG}", "T": "E||J", "R": rf"\sqrt{{s}}|{raiz}|J",
        "B": r"\beta||", "G": r"\gamma||",
    }, [
        ("Se conservan la energía y el momento", "p", rf"\frac{{\sqrt{{«E»^{{2}} - {_reposo('a')}}}}}{{«c»}}"), ("", "T", "«E» + «b»·«c»^{2}"),
        ("Energía en el centro de masas", "R", r"\sqrt{«T»^{2} - \left(«p»·«c»\right)^{2}}"),
    ]


_VUELTA = [("Velocidad del centro de masas", "B", r"\frac{«p»·«c»}{«T»}"), ("", "G", r"\frac{1}{\sqrt{1 - «B»^{2}}}")]


def _reparto(m1: str, m2: str) -> list[tuple[str, str, str]]:
    return [("Reparto en el centro de masas", "x", rf"\frac{{«R»^{{2}} + {_reposo(m1)} - {_reposo(m2)}}}{{2·«R»}}"), ("", "y", "«R» - «x»"), ("", "q", rf"\frac{{\sqrt{{«x»^{{2}} - {_reposo(m1)}}}}}{{«c»}}")]


def _dos_cuerpos(m1: str, m2: str, sobra: bool):
    s, lineas = _entrada()
    s |= {
        "u": "m_{1}|masa_producto1_kg|kg", "v": "m_{2}|masa_producto2_kg|kg", "x": "E_{1}^{*}||J", "y": "E_{2}^{*}||J", "q": f"p^{{*}}|momento_cm_magnitud_kg_m_s|{_KG}", "t": r"\theta|angulo_cm_rad|rad",
        "Q": "Q|energia_disponible_cm_J|J", "X": "E_{1}|energia_producto1_lab_J|J", "Y": "E_{2}|energia_producto2_lab_J|J", "k": f"p_{{1x}}|momento_producto1_x_kg_m_s|{_KG}", "l": f"p_{{1z}}|momento_producto1_z_kg_m_s|{_KG}",
        "m": f"p_{{2x}}|momento_producto2_x_kg_m_s|{_KG}", "n": f"p_{{2z}}|momento_producto2_z_kg_m_s|{_KG}",
    }
    if sobra:
        lineas = [*lineas, ("Energía que queda para moverse, tras crear las masas", "Q", r"«R» - \left(«u» + «v»\right)·«c»^{2}")]
    return s, [
        *lineas, *_reparto(m1, m2), *_VUELTA,
        ("Vuelta al laboratorio", "X", r"«G»·\left(«x» + «B»·«q»·«c»·\cos\left(«t»\right)\right)"), ("", "Y", r"«G»·\left(«y» - «B»·«q»·«c»·\cos\left(«t»\right)\right)"),
        ("Momentos: solo cambia la componente a lo largo del choque", "k", r"«G»·\left(«q»·\cos\left(«t»\right) + \frac{«B»·«x»}{«c»}\right)"), ("", "l", r"«q»·\sin\left(«t»\right)"),
        ("", "m", r"«G»·\left(\frac{«B»·«y»}{«c»} - «q»·\cos\left(«t»\right)\right)"), ("", "n", r"-«q»·\sin\left(«t»\right)"),
    ]


def _creacion():
    s, lineas = _entrada("")
    s |= {
        "u": "m_{1}|masa_producto1_kg|kg", "v": "m_{2}|masa_producto2_kg|kg", "x": "E_{1}^{*}|energia_producto1_cm_J|J", "y": "E_{2}^{*}|energia_producto2_cm_J|J", "q": f"p^{{*}}|momento_cm_producto_kg_m_s|{_KG}",
        "Q": "Q|energia_disponible_cm_J|J", "X": "E_{1}|energia_producto1_lab_J|J", "Y": "E_{2}|energia_producto2_lab_J|J", "V": "v_{1}|velocidad_producto1_lab_m_s|m/s", "W": "v_{2}|velocidad_producto2_lab_m_s|m/s",
    }
    return s, [
        *lineas, ("Energía que queda para moverse, tras crear las masas", "Q", r"«R» - \left(«u» + «v»\right)·«c»^{2}"), *_reparto("u", "v"), *_VUELTA,
        ("Vuelta al laboratorio", "X", r"«G»·\left(«x» + «B»·«q»·«c»\right)"), ("", "Y", r"«G»·\left(«y» - «B»·«q»·«c»\right)"),
        ("Velocidades", "V", r"«c»·\frac{«q»·«c» + «B»·«x»}{«x» + «B»·«q»·«c»}"), ("", "W", r"«c»·\frac{«B»·«y» - «q»·«c»}{«y» - «B»·«q»·«c»}"),
    ]


_DOS_S, _DOS = _dos_cuerpos("a", "b", False)
_CREA_S, _CREA = _dos_cuerpos("u", "v", True)
_CRE_S, _CRE = _creacion()


def _suma(terminos: list[str]) -> str:
    return " + ".join(terminos) or "0"


def _energia(m: str, p: str) -> str:
    return r"\sqrt{\left(" + _suma([f"«{p}{e}»^{{2}}" for e in "xyz"]) + rf"\right)·«c»^{{2}} + {_reposo(m)}}}"


def _varios(d):
    """Estado final dado en el centro de masas: que cierre y la vuelta al laboratorio del primero."""
    s, lineas = _entrada()
    n = len(d["masas_productos_kg"])
    s |= {"S": r"\sum E^{*}|sqrt_s_J|J", "X": "E_{1}|energia_producto1_lab_J|J", "P": f"p_{{x}}|momento_x_total_lab_kg_m_s|{_KG}", "Z": r"\sum E|suma_energias_lab_J|J"}
    for i in range(n):
        s |= {f"m{i}": f"m_{{{i + 1}}}|masas_productos_kg.{i}|kg", f"e{i}": f"E_{{{i + 1}}}^{{*}}||J"} | {f"p{i}{e}": f"p_{{{i + 1}{e}}}^{{*}}|momentos_cm_kg_m_s.{i}.{k}|{_KG}" for k, e in enumerate("xyz")}
    return s, [
        *lineas, *(("Energía de cada producto" if not i else "", f"e{i}", _energia(f"m{i}", f"p{i}")) for i in range(n)), ("Juntas tienen que dar √s", "S", _suma([f"«e{i}»" for i in range(n)])),
        *_VUELTA, ("Vuelta al laboratorio", "X", "«G»·\\left(«e0» + «B»·«p0x»·«c»\\right)"), ("Con momento total nulo en el centro de masas", "Z", "«G»·«R»"), ("", "P", r"\frac{«G»·«B»·«R»}{«c»}"),
    ]


def _laboratorio(d):
    """Todo dado en el laboratorio: energía invariante, velocidad del centro de masas y energías vistas desde él."""
    ini, fin = len(d["masas_iniciales_kg"]), len(d["masas_finales_kg"])
    s = _C | {"T": "E|energia_total_J|J", "R": r"\sqrt{s}|sqrt_s_J|J", "Q": "Q|Q_J|J", "B": r"\beta|beta_cm|", "G": r"\gamma|gamma_cm|"}
    s |= {f"P{e}": f"p_{{{e}}}||{_KG}" for e in "xyz"} | {f"b{e}": rf"\beta_{{{e}}}|beta_cm_{e}|" for e in "xyz"}
    for letra, prima, clave, n in (("i", "", "iniciales", ini), ("f", "'", "finales", fin)):
        for i in range(n):
            s |= {f"m{letra}{i}": f"m{prima}_{{{i + 1}}}|masas_{clave}_kg.{i}|kg", f"e{letra}{i}": f"E{prima}_{{{i + 1}}}||J"}
            s |= {f"{letra}{i}{e}": f"p{prima}_{{{i + 1}{e}}}|momentos_{clave}_kg_m_s.{i}.{k}|{_KG}" for k, e in enumerate("xyz")}
    s |= {f"k{i}": f"E_{{{i + 1}}}^{{*}}|energia_cm_producto{i + 1}_J|J" for i in range(fin)}
    return s, [
        *(("Energía de cada partícula antes" if not i else "", f"ei{i}", _energia(f"mi{i}", f"i{i}")) for i in range(ini)), ("Energía y momento totales", "T", _suma([f"«ei{i}»" for i in range(ini)])),
        *(("", f"P{e}", _suma([f"«i{i}{e}»" for i in range(ini)])) for e in "xyz"),
        ("Energía en el centro de masas", "R", r"\sqrt{«T»^{2} - \left(«Px»^{2} + «Py»^{2} + «Pz»^{2}\right)·«c»^{2}}"),
        ("Masa que se vuelve energía de movimiento", "Q", "«T» - " + (r"\left(" + _suma([f"«mf{i}»" for i in range(fin)]) + r"\right)") + "·«c»^{2}"),
        *(("Velocidad del centro de masas" if e == "x" else "", f"b{e}", rf"\frac{{«P{e}»·«c»}}{{«T»}}") for e in "xyz"), ("", "B", r"\sqrt{«bx»^{2} + «by»^{2} + «bz»^{2}}"), ("", "G", r"\frac{«T»}{«R»}"),
        *(("Energía de cada producto, en el laboratorio" if not i else "", f"ef{i}", _energia(f"mf{i}", f"f{i}")) for i in range(fin)),
        *(("La misma, vista desde el centro de masas" if not i else "", f"k{i}", rf"«G»·\left(«ef{i}» - \left(" + _suma([f"«b{e}»·«f{i}{e}»" for e in "xyz"]) + r"\right)·«c»\right)") for i in range(fin)),
    ]


def _momento(letra: str, indice: str, clave: str) -> dict[str, str]:
    return {f"{letra}{e}": f"p_{{{indice}{e}}}|momento_{clave}_{e}_kg_m_s|{_KG}" for e in "xyz"}


_CASCADA = _C | _momento("a", "1", "producto1") | _momento("b", "2", "producto2") | _momento("d", "3", "producto3") | _momento("x", "X", "intermedio") | {
    **{f"p{e}": f"p_{{{e}}}|momento_padre_kg_m_s.{k}|{_KG}" for k, e in enumerate("xyz")}, "M": "M|masa_padre_kg|kg", "m": "m_{1}|masa_producto1_kg|kg", "X": "m_{X}|masa_intermedia_kg|kg", "n": "m_{2}|masa_producto2_kg|kg",
    "o": "m_{3}|masa_producto3_kg|kg", "u": "E_{1}^{*}||J", "v": f"p_{{1}}^{{*}}||{_KG}", "w": "E_{2}^{*}||J", "z": f"p_{{2}}^{{*}}||{_KG}", "E": "E||J", "A": "E_{1}|energia_producto1_lab_J|J", "I": "E_{X}|energia_intermedia_lab_J|J",
    "B": "E_{2}|energia_producto2_lab_J|J", "D": "E_{3}|energia_producto3_lab_J|J", "S": "s_{23}|invariante_p2p3_J2|J^{2}",
}


def _en_reposo(madre: str, uno: str, otro: str) -> str:
    return rf"\frac{{\left(«{madre}»^{{2}} + «{uno}»^{{2}} - «{otro}»^{{2}}\right)·«c»^{{2}}}}{{2·«{madre}»}}"


_G1 = {
    "m": "m_{1}|m1_kg|kg", "n": "m_{2}|m2_kg|kg", "v": "v_{1}|v1_m_s|m/s", "w": "v_{2}|v2_m_s|m/s", "a": r"\gamma_{1}||", "b": r"\gamma_{2}||", "E": "E|E_total_J|J", "p": f"p|p_total_kg_m_s|{_KG}", "B": r"\beta|beta_centro_masas|", "V": "V||m/s",
    "s": "u_{1}||m/s", "t": "u_{2}||m/s", "x": "v'_{1}|v1_final_m_s|m/s", "y": "v'_{2}|v2_final_m_s|m/s",
}

LEYES: list[Ley] = [
    Ley("colision_relativista_conservacion", _C | _G1, [
        ("Factor de Lorentz de cada una", "a", r"\frac{1}{\sqrt{1 - \left(\frac{«v»}{«c»}\right)^{2}}}"), ("", "b", r"\frac{1}{\sqrt{1 - \left(\frac{«w»}{«c»}\right)^{2}}}"),
        ("Energía y momento totales", "E", r"\left(«a»·«m» + «b»·«n»\right)·«c»^{2}"), ("", "p", "«a»·«m»·«v» + «b»·«n»·«w»"), ("Velocidad del centro de masas", "B", r"\frac{«p»·«c»}{«E»}"), ("", "V", "«B»·«c»"),
        ("Velocidades vistas desde el centro de masas", "s", r"\frac{«v» - «V»}{1 - \frac{«v»·«V»}{«c»^{2}}}"), ("", "t", r"\frac{«w» - «V»}{1 - \frac{«w»·«V»}{«c»^{2}}}"),
        ("El choque elástico les da la vuelta; se deshace el cambio", "x", r"\frac{«V» - «s»}{1 - \frac{«s»·«V»}{«c»^{2}}}"), ("", "y", r"\frac{«V» - «t»}{1 - \frac{«t»·«V»}{«c»^{2}}}"),
    ]),
    Ley("colision_relativista_creacion", _CRE_S, _CRE),
    Ley("colision_relativista_dinamica", _DOS_S, _DOS),
    Ley("colision_relativista_dinamica_inelastica", _CREA_S, _CREA),
    Ley("colision_relativista_multicuerpo", {}, (), segun=_varios),
    Ley("colision_relativista_multicuerpo_laboratorio", {}, (), segun=_laboratorio),
    Ley("decaimiento_cascada_tres_cuerpos", _CASCADA, [
        ("Primera desintegración, vista desde la partícula madre", "u", _en_reposo("M", "m", "X")), ("", "v", rf"\frac{{\sqrt{{«u»^{{2}} - {_reposo('m')}}}}}{{«c»}}"),
        ("Segunda, vista desde la intermedia", "w", _en_reposo("X", "n", "o")), ("", "z", rf"\frac{{\sqrt{{«w»^{{2}} - {_reposo('n')}}}}}{{«c»}}"),
        ("Los ángulos fijan los momentos en el laboratorio; con ellos, las energías", "", r"E\;=\;\sqrt{\left(p\,c\right)^{2} + \left(m\,c^{2}\right)^{2}}"), ("", "E", _energia("M", "p")), ("", "A", _energia("m", "a")), ("", "I", _energia("X", "x")),
        ("", "B", _energia("n", "b")), ("", "D", _energia("o", "d")), ("Se conserva la energía en cada paso", "I", "«E» - «A»"), ("", "I", "«B» + «D»"), ("La pareja final guarda la masa de la intermedia", "S", _reposo("X")),
    ]),
]

__all__ = ["LEYES"]
