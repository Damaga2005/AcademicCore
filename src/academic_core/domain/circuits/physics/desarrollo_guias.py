# SPDX-License-Identifier: MIT
"""Fórmulas de las guías de ondas (ver ``desarrollo.py``)."""

from __future__ import annotations

import math
import re

from .desarrollo import Ley

_RECT = {
    "a": "a|dimension_a_m|m", "b": "b|dimension_b_m|m", "f": "f|frecuencia_hz|Hz", "c": "c|c|m/s", "e": r"\varepsilon_{r}|epsilon_r|", "u": r"\mu_{r}|mu_r|", "v": "v||m/s", "z": f"\\eta_{{0}}|={120 * math.pi!r}|\\Omega", "N": r"\eta||\Omega",
    "g": "f_{c}|fc_modo_analizado_GHz|GHz", "F": "F||", "B": r"\beta|beta_rad_m|rad/m", "l": r"\lambda_{g}|lambda_g_m|m", "p": "v_{f}|velocidad_fase_m_s|m/s", "q": "v_{g}|velocidad_grupo_m_s|m/s", "Z": "Z|impedancia_modo_ohm|\\Omega",
    "P": "P|potencia_W|W", "E": "E_{0}|E0_pico_V_m|V/m", "X": "H_{x}|Hx_pico_A_m|A/m", "Y": "H_{y}|Hy_pico_A_m|A/m", "L": "H_{z}|Hz_pico_A_m|A/m", "M": "E_{z}|Ez_pico_V_m|V/m", "k": "k_{x}||rad/m", "h": "k_{y}||rad/m", "S": "S||m^{2}",
}


def _rectangular(d):
    modo = re.fullmatch(r"(TE|TM)(\d)(\d)", str(d["modo_operacion"]).upper())
    if modo is None or "lambda_gA_m" in d or "fc_TM_min_hz" in d:
        return {}, []
    tipo, m, n = modo[1], int(modo[2]), int(modo[3])
    a, b = sorted((d["a_m"], d["b_m"]), reverse=True)
    v = d["c"] / math.sqrt(d["epsilon_r"] * d["mu_r"])
    s = _RECT | {"m": f"m|={m}|", "n": f"n|={n}|"}
    lineas = [
        ("Velocidad e impedancia del relleno", "v", r"\frac{«c»}{\sqrt{«e»·«u»}}"), ("", "N", r"«z»·\sqrt{\frac{«u»}{«e»}}"),
        ("Frecuencia de corte del modo", "g", r"\frac{«v»}{2·10^{9}}·\sqrt{\left(\frac{«m»}{«a»}\right)^{2} + \left(\frac{«n»}{«b»}\right)^{2}}"),
    ]
    if d["frecuencia_hz"] <= v / 2 * math.hypot(m / a, n / b):
        return s, [*lineas, ("Por debajo del corte el modo no se propaga", "", r"f < f_{c}")]
    kx, ky = m / a, n / b
    alto = "k" if kx >= ky else "h"
    uno, otro = ("h", "k") if tipo == "TE" else ("k", "h")        # el campo eléctrico en x va con ky en los TE y con kx en los TM
    if 0 in (m, n):
        seccion = [("", "S", r"\frac{«a»·«b»}{2}")]
    else:
        seccion = [("", "S", rf"\frac{{«a»·«b»}}{{4}}·\frac{{«k»^{{2}} + «h»^{{2}}}}{{«{alto}»^{{2}}}}")]
    potencia = ("Potencia: la integral de |E|² en la sección es S·E₀²", "P", r"\frac{«S»·«E»^{2}}{2·«Z»}") if "E0_pico_V_m" in d else ("Campo máximo: la integral de |E|² en la sección es S·E₀²", "E", r"\sqrt{\frac{2·«Z»·«P»}{«S»}}")
    largo = rf"\frac{{\left(«k»^{{2}} + «h»^{{2}}\right)·«E»}}{{«{alto}»"
    return s, [
        *lineas, ("Lo que frena la guía", "F", r"\sqrt{1 - \left(\frac{«g»·10^{9}}{«f»}\right)^{2}}"), ("", "B", r"\frac{2·\pi·«f»}{«v»}·«F»"), ("", "l", r"\frac{2·\pi}{«B»}"), ("", "p", r"\frac{«v»}{«F»}"), ("", "q", "«v»·«F»"),
        (f"Impedancia de un modo {tipo}", "Z", r"\frac{«N»}{«F»}" if tipo == "TE" else "«N»·«F»"), ("Variación del campo en la sección", "k", r"\frac{«m»·\pi}{«a»}"), ("", "h", r"\frac{«n»·\pi}{«b»}"),
        (potencia[0], "S", seccion[0][2]), ("", *potencia[1:]),
        ("Campo magnético transversal", "X", rf"\frac{{«{otro}»}}{{«{alto}»}}·\frac{{«E»}}{{«Z»}}"), ("", "Y", rf"\frac{{«{uno}»}}{{«{alto}»}}·\frac{{«E»}}{{«Z»}}"),
        ("Campo a lo largo de la guía", "L", largo + r"}·\frac{«v»}{2·\pi·«f»·«N»}") if tipo == "TE" else ("Campo a lo largo de la guía", "M", largo + "·«B»}"),
    ]


LEYES: list[Ley] = [
    Ley("calculadora_guia_ones_rectangular_i_slab", {}, (), {"tipo_guia": "rectangular_metalica"}, _rectangular),
    Ley("guia_canal_efectivo", {
        "n": "n_{1}|n_nucleo|", "m": "n_{2}|n_revestimiento|", "d": "d|espesor_m|m", "l": r"\lambda_{0}|lambda_vacio_m|m", "k": "k_{0}||rad/m", "V": "V|parametro_V|", "u": "u|u_modo_fundamental|", "w": "w||", "N": "n_{ef}|indice_efectivo_TE0|"}, [
        ("Parámetro de la guía", "k", r"\frac{2·\pi}{«l»}"), ("", "V", r"\frac{«k»·«d»}{2}·\sqrt{«n»^{2} - «m»^{2}}"),
        ("El campo casa en los bordes: se busca u probando", "", r"u\tan u\;=\;\sqrt{V^{2} - u^{2}}"), ("", "w", r"\sqrt{«V»^{2} - «u»^{2}}"), ("", "w", r"«u»·\tan\left(«u»\right)"),
        ("Índice efectivo", "N", r"\sqrt{«n»^{2} - \left(\frac{2·«u»}{«k»·«d»}\right)^{2}}"),
    ]),
]

__all__ = ["LEYES"]
