# SPDX-License-Identifier: MIT
"""Esquemas de ondas electromagnéticas planas: tríada E, H, k y sus valores."""

from __future__ import annotations

import math

from academic_core.domain.circuits.physics.esquemas_lienzo import (
    AZUL, GRIS, MORADO, NARANJA, NEGRO, ROJO, VERDE, Esquema, Lienzo, numero)

_AMPLITUD_E = ("E0_V_m", "amplitud_E0_V_m", "H_pico_A_m", "E_pic_V_m", "Ex_V_m")
_MAGNITUDES = (("amplitud_E0_V_m", "E0", "V/m"), ("E0_V_m", "E0", "V/m"), ("E_pico_V_m", "E pico", "V/m"),
               ("H0_A_m", "H0", "A/m"), ("amplitud_H0_A_m", "H0", "A/m"), ("amplitud_B0_T", "B0", "T"),
               ("B0_T", "B0", "T"), ("k_modulo_rad_m", "k", "rad/m"), ("numero_onda_k_rad_m", "k", "rad/m"),
               ("k_rad_m", "k", "rad/m"), ("k0_rad_m", "k0", "rad/m"), ("frecuencia_hz", "f", "Hz"),
               ("frequencia_Hz", "f", "Hz"), ("frecuencia_MHz", "f", "MHz"), ("longitud_onda_m", "λ", "m"),
               ("longitud_ona_m", "λ", "m"), ("lambda_0_m", "λ0", "m"), ("velocidad_fase_m_s", "v", "m/s"),
               ("impedancia_intrinseca_ohm", "η", "Ω"), ("impedancia_onda_Ohm", "η", "Ω"), ("eta_Ohm", "η", "Ω"),
               ("densidad_potencia_media_W_m2", "S media", "W/m²"), ("potencia_media_W_m2", "S media", "W/m²"),
               ("vector_poynting_mitja_W_m2", "S media", "W/m²"), ("intensitat_W_m2", "I", "W/m²"),
               ("indice_refraccion", "n", ""), ("alpha_atenuacion_Np_m", "α", "Np/m"),
               ("constante_atenuacion_1_m", "α", "1/m"), ("beta_fase_rad_m", "β", "rad/m"))


def _ejes(lienzo, cx, cy) -> None:
    lienzo.flecha(cx, cy, cx + 500, cy, NEGRO, "k", nombre="k")
    lienzo.flecha(cx, cy, cx, cy - 130, ROJO, "E", nombre="E")
    lienzo.flecha(cx, cy, cx - 62, cy + 62, AZUL, nombre="H")
    lienzo.texto(cx - 68, cy + 76, "H", AZUL, ancla="end")


def _onda(lienzo, cx, cy, atenua=0.0) -> None:
    """E vertical y H en el plano inclinado, en fase y perpendiculares entre sí."""
    def amp(t):
        return math.exp(-atenua * t) * math.sin(2 * math.pi * 2.5 * t)

    ts = [i / 200 for i in range(201)]
    lienzo.curva([(cx + 470 * t, cy - 100 * amp(t)) for t in ts], ROJO, 2, nombre="onda E")
    lienzo.curva([(cx + 470 * t - 45 * amp(t), cy + 45 * amp(t)) for t in ts], AZUL, 2, nombre="onda H")
    if atenua:
        lienzo.curva([(cx + 470 * t, cy - 100 * math.exp(-atenua * t)) for t in ts], GRIS, 1, True,
                     nombre="envolvente")


def _valores(lienzo, v, y=345.0) -> list[str]:
    escritos, vistos = [], set()
    for clave, rotulo, unidad in _MAGNITUDES:
        if clave in v and rotulo not in vistos and isinstance(v[clave], (int, float)):
            vistos.add(rotulo)
            escritos.append(f"{rotulo} = {numero(v[clave], unidad)}")
    for i, texto in enumerate(escritos[:8]):
        lienzo.fijo(20 + 160 * (i % 4), y + 20 * (i // 4), texto, NEGRO, 12)
    return escritos


def _unitario(a):
    m = math.sqrt(sum(c * c for c in a))
    return [c / m for c in a] if m > 1e-300 else None


def _cruz(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def _direcciones(entrada, v):
    """(k, E, H) unitarios en los ejes del problema; None en lo que el problema no fija."""
    k = next((v[c] for c in ("direccion_k", "u_k", "u_p") if c in v and isinstance(v[c], list)), None)
    if k is None and "direccion_propagacion" in entrada:
        k = entrada["direccion_propagacion"]
    if k is None and "k_y" in entrada:
        k = [0.0, float(entrada["k_y"]), 0.0]
    k = _unitario(k) if k is not None else None
    if k is None:
        return None, None, None
    e = next((v[c] for c in ("direccion_E", "u_E", "u_e") if c in v), None)
    if e is None:  # fasor: la parte real (t = 0) y, si es nula, la imaginaria
        for claves in (("Ex_re", "Ey_re", "Ez_re"), ("Ex_im", "Ey_im", "Ez_im"), ("Ex_V_m", "Ey_V_m", "Ez_V_m")):
            origen = dict(entrada, **v)
            if any(c in origen for c in claves):
                cand = [float(origen[c]) if c in origen else 0.0 for c in claves]
                if _unitario(cand):
                    e = cand
                    break
    if e is None and "Hx_re" in v:  # E = η H × k
        for sufijo in ("re", "im"):
            h = [v[f"H{c}_{sufijo}"] for c in "xyz"]
            if _unitario(h):
                e = _cruz(h, k)
                break
    e = _unitario(e) if e is not None else None
    return k, e, (_unitario(_cruz(k, e)) if e is not None else None)


def _onda_en_ejes(lienzo, k, e, h) -> None:
    """La onda dibujada en perspectiva sobre los ejes x, y, z del problema."""
    cx, cy = 300.0, 205.0

    def proy(p):
        return cx + p[1] - 0.6 * p[0], cy - p[2] + 0.45 * p[0]

    for eje, nombre in (((1, 0, 0), "x"), ((0, 1, 0), "y"), ((0, 0, 1), "z")):
        lienzo.linea(cx, cy, *proy([c * 130 for c in eje]), color=GRIS, grosor=1, nombre=nombre)
        lienzo.texto(*proy([c * 142 for c in eje]), nombre, GRIS)
    lienzo.flecha(cx, cy, *proy([c * 150 for c in k]), NEGRO, "k", nombre="k")
    for d, largo, color, rotulo in ((e, 62, ROJO, "E"), (h, 50, AZUL, "H")):
        if d is None:
            continue
        lienzo.curva([proy([k[i] * 140 * t + d[i] * largo * math.sin(4 * math.pi * t) for i in range(3)])
                      for t in (n / 120 for n in range(121))], color, 1.8, nombre=f"onda {rotulo}")
        lienzo.flecha(cx, cy, *proy([c * 75 for c in d]), color, rotulo, nombre=rotulo)


def onda_plana(entrada, v) -> Esquema | None:
    lienzo = Lienzo()
    k, e, h = _direcciones(entrada, v)
    if k is None:
        cx, cy = 90.0, 190.0
        _ejes(lienzo, cx, cy)
        _onda(lienzo, cx, cy)
        nota = "El problema no fija la dirección: orientación de ejemplo."
    else:
        _onda_en_ejes(lienzo, k, e, h)
        nota = ("Direcciones en los ejes del problema (perspectiva)." if e is not None
                else "Dirección de propagación en los ejes del problema; el problema no fija E.")
    escritos = _valores(lienzo, v)
    if not escritos:
        return None
    hacia = "" if k is None else "k = (" + "; ".join(numero(round(c, 3)) for c in k) + "). "
    return lienzo.esquema("Onda electromagnética plana", hacia + "E y H perpendiculares entre sí y a la "
                          "propagación: " + "; ".join(escritos[:4]) + ".", nota)


def onda_con_perdidas(entrada, v) -> Esquema | None:
    lienzo = Lienzo()
    cx, cy = 90.0, 190.0
    _ejes(lienzo, cx, cy)
    _onda(lienzo, cx, cy, 2.2)
    escritos = _valores(lienzo, v)
    if not escritos:
        return None
    lienzo.texto(560, 60, "la amplitud decae", GRIS, ancla="end")
    return lienzo.esquema("Onda en un medio con pérdidas", "La onda se amortigua al avanzar: "
                          + "; ".join(escritos[:4]) + ".",
                          "Ritmo de caída ilustrativo, no a escala; en un conductor E y H no van en fase.")


def interfaz_oblicua(entrada, v) -> Esquema | None:
    if entrada["tipo_medio_2"] != "dielectrico":
        return None
    ti = v["angulo_incidencia_deg"]
    n1, n2 = v["n1"], v["n2"]
    total = bool(v["es_reflexio_total"])
    lienzo, cx, cy, R = Lienzo(), 320.0, 220.0, 160.0
    lienzo.rect(20, cy, 600, 170, "#e3eefb", "#e3eefb")
    lienzo.linea(20, cy, 620, cy, NEGRO, 2.5)
    lienzo.linea(cx, 45, cx, 395, GRIS, 1, True)
    a = math.radians(ti)
    lienzo.flecha(cx - R * math.sin(a), cy - R * math.cos(a), cx, cy, NARANJA, nombre="incidente")
    lienzo.flecha(cx, cy, cx + R * math.sin(a), cy - R * math.cos(a), MORADO, nombre="reflejado")
    lienzo.arco(cx, cy, 45, 90, 90 + ti, NARANJA, numero(ti, "°"))
    if not total:
        tt = v["angulo_refraccion_deg"]
        b = math.radians(tt)
        lienzo.flecha(cx, cy, cx + R * math.sin(b), cy + R * math.cos(b), AZUL, nombre="refractado")
        lienzo.arco(cx, cy, 55, 270, 270 + tt, AZUL, numero(tt, "°"))
    else:
        lienzo.flecha(cx, cy + 8, cx + 170, cy + 8, VERDE, nombre="evanescente")
        lienzo.texto(cx + 180, cy + 26, "onda evanescente", VERDE)
    lienzo.texto(30, cy - 10, f"n₁ = {numero(n1)}")
    lienzo.texto(30, cy + 24, f"n₂ = {numero(n2)}")
    return lienzo.esquema("Incidencia oblicua", f"Incidencia a {numero(ti, '°')} de n={numero(n1)} a "
                          f"n={numero(n2)}: " + ("reflexión total." if total else "se refleja y se refracta."),
                          "Ángulos a escala.")


def guia_rectangular(entrada, v) -> Esquema | None:
    if "dimension_a_m" not in v or entrada["modo_operacion"] != "TE10":
        return None
    a, b = v["dimension_a_m"], v["dimension_b_m"]
    k = min(420 / a, 250 / b)
    w, h = a * k, b * k
    x0, y0 = 320 - w / 2, 200 - h / 2
    lienzo = Lienzo()
    lienzo.rect(x0, y0, w, h, "#f4f4f4", NEGRO, 4, nombre="guía")
    for i in range(1, 12):
        x = x0 + w * i / 12
        largo = 0.44 * h * math.sin(math.pi * i / 12)
        lienzo.flecha(x, y0 + h / 2 + largo, x, y0 + h / 2 - largo, ROJO, grosor=1.4, nombre="E")
    lienzo.texto(320, y0 + h + 24, f"a = {numero(a, 'm')}", NEGRO, ancla="middle")
    lienzo.texto(x0 - 10, 204, f"b = {numero(b, 'm')}", NEGRO, ancla="end")
    lienzo.texto(320, 45, f"modo {entrada['modo_operacion']} a {numero(v['frecuencia_GHz'], 'GHz')}", ROJO,
                 ancla="middle")
    return lienzo.esquema("Guía rectangular", f"Sección de {numero(a, 'm')} × {numero(b, 'm')} con el campo del "
                          "modo TE10: máximo en el centro y nulo en las paredes.",
                          "Sección a escala; se dibuja el patrón del modo TE10.")


def radar(entrada, v) -> Esquema:
    H, t1, t2 = entrada["H_torre_m"], math.radians(entrada["theta1_deg"]), entrada["theta2_deg"]
    ha, L = v["H_avio_m"], v["L_distancia_horitzontal_m"]
    lienzo = Lienzo()
    k = min(440 / max(abs(L), 1e-9), 270 / max(ha, H, 1e-9))
    base, xt = 340.0, 90.0
    xa = xt + abs(L) * k
    lienzo.linea(20, base, 620, base, NEGRO, 3, nombre="suelo")
    lienzo.linea(xt, base, xt, base - H * k, GRIS, 6, nombre="torre")
    lienzo.circulo(xa, base - ha * k, 7, ROJO, ROJO, nombre="avión")
    lienzo.linea(xt, base - H * k, xa, base - ha * k, AZUL, 2, nombre="directo")
    xr = xt + (xa - xt) * H / (H + ha)
    lienzo.curva([(xt, base - H * k), (xr, base), (xa, base - ha * k)], NARANJA, 2, nombre="reflejado")
    lienzo.texto(xt - 8, base - H * k, f"torre {numero(H, 'm')}", GRIS, ancla="end")
    lienzo.texto(xa, base - ha * k - 14, f"avión a {numero(ha, 'm')}", ROJO, ancla="middle")
    lienzo.texto((xt + xa) / 2, base + 24, f"L = {numero(L, 'm')}", NEGRO, ancla="middle")
    lienzo.texto(620, 45, f"ángulos {numero(math.degrees(t1), '°')} y {numero(t2, '°')}", GRIS, ancla="end")
    return lienzo.esquema("Radar: rayo directo y reflejado", f"Avión a {numero(ha, 'm')} de altura y "
                          f"{numero(L, 'm')} de distancia horizontal.",
                          "Alturas y distancia a escala; el rayo reflejado rebota en el suelo.")
