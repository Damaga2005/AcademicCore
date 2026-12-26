# SPDX-License-Identifier: MIT
"""Fórmulas de errores de medida y estadística (ver ``desarrollo.py``)."""

from __future__ import annotations

from collections.abc import Mapping

from .desarrollo import Ley


def _muestras(d: Mapping):
    n = len(d.get("muestras") or [])
    s = {"N": "N|numero_muestras_N|", "m": r"\overline{x}|media_muestral|", "s": "s|desviacion_estandar_s|", "e": r"s_{\overline{x}}|error_estandar_media|"}
    s |= {f"x{i}": f"x_{{{i + 1}}}|muestras.{i}|" for i in range(n)}
    lineas = [("Media", "", r"\overline{x}\;=\;\frac{1}{N}\sum x_{i}"), ("Dispersión de las medidas", "", r"s\;=\;\sqrt{\frac{\sum\left(x_{i} - \overline{x}\right)^{2}}{N - 1}}"), ("Error de la media", "e", r"\frac{«s»}{\sqrt{«N»}}")]
    if n <= 10:                                             # con más, la cuenta escrita no cabe en una línea
        lineas[0:2] = [lineas[0], ("", "m", rf"\frac{{{' + '.join(f'«x{i}»' for i in range(n))}}}{{«N»}}"), lineas[1],
                       ("", "s", r"\sqrt{\frac{" + " + ".join(rf"\left(«x{i}» - «m»\right)^{{2}}" for i in range(n)) + "}{«N» - 1}}")]
    return s, lineas


_ERR = {
    "a": "a|a|", "b": "b|b|", "x": r"\Delta a|delta_a|", "y": r"\Delta b|delta_b|", "n": "n|n|", "r": "r|resultado|", "d": r"\Delta r|incertidumbre_absoluta|", "g": r"\sigma_{r}|incertidumbre_gaussiana|",
    "p": r"\varepsilon|error_relativo_porcentaje|\%",
}
_SUMA = [("Caso peor: se suman los errores", "d", "«x» + «y»"), ("Errores independientes", "g", r"\sqrt{«x»^{2} + «y»^{2}}")]
_PRODUCTO = [("Caso peor: se suman los errores relativos", "d", r"\left|«r»\right|·\left(\frac{«x»}{\left|«a»\right|} + \frac{«y»}{\left|«b»\right|}\right)"),
             ("Errores independientes", "g", r"\left|«r»\right|·\sqrt{\left(\frac{«x»}{«a»}\right)^{2} + \left(\frac{«y»}{«b»}\right)^{2}}")]
_RELATIVO = ("Error relativo", "p", r"100·\frac{«d»}{\left|«r»\right|}")

def _calibracion(d: Mapping):
    n = len(d["referencias"])
    s = {"b": "b|sesgo_medio|", "c": "c|correccion_recomendada|", "u": "u_{A}|incertidumbre_tipoA|", "N": "N|numero_comparaciones_N|"}
    s |= {f"r{i}": f"r_{{{i + 1}}}|referencias.{i}|" for i in range(n)} | {f"l{i}": f"l_{{{i + 1}}}|lecturas.{i}|" for i in range(n)} | {f"e{i}": f"e_{{{i + 1}}}||" for i in range(n)}
    if n > 8:
        return s, [("Lo que hay que corregir", "c", "-«b»")]
    return s, [
        *(("Error de cada lectura" if not i else "", f"e{i}", f"«l{i}» - «r{i}»") for i in range(n)), ("Sesgo: el error medio, y su corrección", "b", rf"\frac{{{' + '.join(f'«e{i}»' for i in range(n))}}}{{«N»}}"), ("", "c", "-«b»"),
        ("Incertidumbre de tipo A", "u", r"\sqrt{\frac{" + " + ".join(rf"\left(«e{i}» - «b»\right)^{{2}}" for i in range(n)) + r"}{«N»·\left(«N» - 1\right)}}"),
    ]


LEYES: list[Ley] = [
    *(Ley("propagacion_errores", _ERR, [("Resultado", "r", f), *errores, _RELATIVO], {"operacion": op}) for op, f, errores in (
        ("suma", "«a» + «b»", _SUMA), ("resta", "«a» - «b»", _SUMA), ("producto", "«a»·«b»", _PRODUCTO), ("cociente", r"\frac{«a»}{«b»}", _PRODUCTO),
        ("potencia", "«a»^{«n»}", [("El exponente multiplica al error relativo", "d", r"\left|«n»\right|·\frac{«x»}{\left|«a»\right|}·\left|«r»\right|")]))),
    Ley("estadistica_experimental", {}, (), segun=_muestras),
    Ley("regresion_experimental", {"a": "a|pendiente|", "b": "b|intercepto|", "x": "x|x_evaluacion|", "y": "y|prediccion_en_x|"}, [
        ("Mínimos cuadrados", "", r"a\;=\;\frac{\sum\left(x_{i} - \overline{x}\right)\left(y_{i} - \overline{y}\right)}{\sum\left(x_{i} - \overline{x}\right)^{2}},\quad b\;=\;\overline{y} - a\,\overline{x}"),
        ("", "y", "«a»·«x» + «b»")]),
    Ley("calibracion_instrumento", {}, (), segun=_calibracion),
]

__all__ = ["LEYES"]
