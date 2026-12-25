# SPDX-License-Identifier: MIT
"""La ecuación completa de una onda armónica, y(x, t) = A·sen(ωt ∓ kx + φ), a partir de lo que se cuenta de ella.

La fase φ sale de decir cómo está un punto en un instante: su elongación y si va hacia arriba o hacia abajo. Con la elongación sola hay dos
fases posibles; el sentido en que se mueve el punto decide cuál es. Con x y t se añade cómo está otro punto en otro instante.
"""

from __future__ import annotations

import math
from fractions import Fraction
from typing import Any

from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.domain.circuits.physics.contraste import contraste
from academic_core.domain.circuits.physics.contrato import error, falta, num, req
from academic_core.domain.circuits.physics.leer_onda import OndaLeida, leer_onda

_SUBE, _BAJA = "sube", "baja"
_CERCA = 1e-9


def _hay(entrada: dict[str, Any], clave: str) -> bool:
    return entrada.get(clave) is not None


def _positivo(entrada: dict[str, Any], clave: str, nombre: str) -> float | None:
    if not _hay(entrada, clave):
        return None
    x = num(entrada, clave)
    if x <= 0:
        raise error("BAD_INPUT", f"{nombre} tiene que ser mayor que cero")
    return x


def _uno(nombre: str, *valores: float | None) -> float | None:
    """El valor que dan varios datos que dicen lo mismo; si no casan, se dice."""
    hay = [v for v in valores if v is not None]
    if hay and max(hay) - min(hay) > 2e-3 * max(hay):
        raise error("BAD_INPUT", f"los datos no casan entre sí: dan dos valores distintos de {nombre}")
    return hay[0] if hay else None


def _numero(x: float) -> str:
    base, _, exp = f"{x:.4g}".replace("-", "−").replace(".", ",").partition("e")
    return base if not exp else f"{base}·10" + str(int(exp.replace("−", "-"))).translate(str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹"))


def _con_pi(x: float, latex: bool = False) -> str:
    """«500π», «5π/6», y si no es una fracción sencilla de π, con decimales."""
    f = Fraction(x / math.pi).limit_denominator(24)
    if not f or abs(float(f) * math.pi - x) > _CERCA * abs(x):
        return _tex(x) if latex else _numero(x)
    arriba = ("−" if f < 0 and not latex else "-" if f < 0 else "") + ("" if abs(f.numerator) == 1 else str(abs(f.numerator))) + (r"\pi" if latex else "π")
    if f.denominator == 1:
        return arriba
    return (("-" if f < 0 else "") + rf"\frac{{{arriba.lstrip('-')}}}{{{f.denominator}}}") if latex else f"{arriba}/{f.denominator}"


def _tex(x: float) -> str:
    base, _, exp = f"{x:.4g}".partition("e")
    return base.replace(".", "{,}") + (rf"\cdot 10^{{{int(exp)}}}" if exp else "")


def _suma(x: float, letra: str, latex: bool = False) -> str:
    """« − 8π·x»: el término con su signo delante."""
    menos = "-" if latex else "−"
    if letra and abs(abs(x) - 1) < _CERCA:                   # «− x», no «− 1·x»
        return f" {menos if x < 0 else '+'} {letra}"
    return f" {menos if x < 0 else '+'} {_con_pi(abs(x), latex)}" + ((r"\," if latex else "·") + letra if letra else "")


_VALE = {"m": 1.0, "dm": 0.1, "cm": 0.01, "mm": 1e-3, "s": 1.0, "ms": 1e-3}


def onda_escrita(entrada: dict[str, Any]) -> OndaLeida:
    """La ecuación que se da ya escrita, con las unidades en que se ha dicho que van y, x y t."""
    vale = []
    for clave in ("unidad_y", "unidad_x", "unidad_t"):
        unidad = str(entrada[clave]) if _hay(entrada, clave) else "s" if clave == "unidad_t" else "m"
        if unidad not in _VALE or (unidad in ("s", "ms")) != (clave == "unidad_t"):
            raise error("BAD_INPUT", f"«{unidad}» no es una unidad de {clave[-1]}")
        vale.append(_VALE[unidad])
    return leer_onda(str(req(entrada, "ecuacion")), *vale)


def con_un_punto(entrada: dict[str, Any]) -> dict[str, Any]:
    """Los datos como en las otras formas de entrada: si la ecuación viene escrita, cómo está el origen en t = 0."""
    if not _hay(entrada, "ecuacion"):
        return entrada
    o = onda_escrita(entrada)
    return {**{k: v for k, v in entrada.items() if k not in ("ecuacion", "unidad_y", "unidad_x", "unidad_t")}, "sentido": o.hacia, "amplitud_m": o.amplitud, "frecuencia_angular_omega_rad_s": o.pulsacion, "numero_onda_k_rad_m": o.numero_onda,
            "x0_m": 0.0, "t0_s": 0.0, "elongacion_0_m": o.amplitud * math.sin(o.fase), "se_mueve": _SUBE if math.cos(o.fase) >= 0 else _BAJA}


def ecuacion_de_onda(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Amplitud, pulsación, número de onda y fase inicial; y con ellas, la elongación, la velocidad y la aceleración de un punto."""
    escrita = onda_escrita(entrada) if _hay(entrada, "ecuacion") else None
    texto = str(entrada["ecuacion"]) if escrita else ""
    entrada = con_un_punto(entrada)
    sentido = str(req(entrada, "sentido"))
    if sentido not in ("+x", "-x"):
        raise error("BAD_INPUT", f"sentido «{sentido}» desconocido: +x o -x")
    va = str(req(entrada, "se_mueve"))
    if va not in (_SUBE, _BAJA):
        raise error("BAD_INPUT", f"«{va}» no dice hacia dónde se mueve el punto: {_SUBE} o {_BAJA}")

    f, T, w = (_positivo(entrada, k, n) for k, n in (("frecuencia_hz", "la frecuencia"), ("periodo_s", "el periodo"), ("frecuencia_angular_omega_rad_s", "la frecuencia angular")))
    w = _uno("la frecuencia angular", w, 2 * math.pi * f if f else None, 2 * math.pi / T if T else None)
    lam, k = (_positivo(entrada, c, n) for c, n in (("longitud_onda_m", "la longitud de onda"), ("numero_onda_k_rad_m", "el número de onda")))
    k = _uno("el número de onda", k, 2 * math.pi / lam if lam else None)
    v = _positivo(entrada, "velocidad_propagacion_m_s", "la velocidad de la onda")
    if w is None and k is not None and v is not None:
        w = k * v
    if k is None and w is not None and v is not None:
        k = w / v
    if w is None or k is None:
        raise falta("dos de estas tres cosas: frecuencia (o periodo), longitud de onda y velocidad de la onda")
    if v is not None:
        _uno("la velocidad de la onda", v, w / k)
    rapidez = _positivo(entrada, "velocidad_transversal_maxima_m_s", "la velocidad máxima de un punto")
    A = _uno("la amplitud", _positivo(entrada, "amplitud_m", "la amplitud"), rapidez / w if rapidez else None)
    if A is None:
        raise falta("amplitud_m", "velocidad_transversal_maxima_m_s")

    x0, t0, y0 = num(entrada, "x0_m"), num(entrada, "t0_s"), num(entrada, "elongacion_0_m")
    if abs(y0) > A * (1 + _CERCA):
        raise error("DOMAIN", "un punto no puede apartarse más que la amplitud: la elongación dada es mayor que ella")
    y0 = max(-A, min(A, y0))
    lado = -1.0 if sentido == "+x" else 1.0                  # hacia +x, el término de x resta
    angulo = math.asin(y0 / A)
    if va == _BAJA:
        angulo = math.pi - angulo
    fase = math.remainder(angulo - w * t0 - lado * k * x0, 2 * math.pi)
    if fase <= -math.pi + _CERCA:
        fase = math.pi
    if abs(fase) < _CERCA:
        fase = 0.0
    if escrita:                                              # la que lleva puesta, sin pasar por el arco seno
        fase = escrita.fase

    def y(x: float, t: float) -> float:
        return A * math.sin(w * t + lado * k * x + fase)

    def linea(latex: bool) -> str:
        if latex:
            return rf"y(x,t) = {_tex(A)}\,\sin\left({_con_pi(w, True)}\,t{_suma(lado * k, 'x', True)}" + (_suma(fase, "", True) if fase else "") + r"\right)"
        return f"y(x, t) = {_numero(A)}·sen({_con_pi(w)}·t{_suma(lado * k, 'x')}" + (_suma(fase, "") if fase else "") + ")"

    extremo = abs(abs(y0) - A) <= _CERCA * A
    if escrita:
        traza.add(kind="metodo", rule="onda.comparar", label="Comparar con la forma general", before=texto.strip(), after=linea(False),
                  why="Se compara con y = A·sen(ωt ∓ kx + φ): lo que multiplica al seno es A, lo que multiplica a t es ω y lo que multiplica a x es k. Un coseno es un seno adelantado π/2, y sen θ = sen(π − θ)", latex=linea(True))
    traza.add(kind="metodo", rule="onda.parametros", label="Pulsación y número de onda", before="", after=f"ω = {_con_pi(w)} rad/s, k = {_con_pi(k)} rad/m, A = {_numero(A)} m",
              why="ω = 2πf = 2π/T, k = 2π/λ y v = ω/k" + (". La amplitud sale de la velocidad máxima, v = ω·A" if rapidez and not _hay(entrada, "amplitud_m") else ""),
              latex=rf"\omega = {_con_pi(w, True)}\ \mathrm{{rad/s}},\quad k = {_con_pi(k, True)}\ \mathrm{{rad/m}},\quad A = {_tex(A)}\ \mathrm{{m}}")
    if not escrita:
        traza.add(kind="metodo", rule="onda.fase", label="Fase inicial", before=f"y({_numero(x0)}, {_numero(t0)}) = {_numero(y0)} m", after=f"φ = {_con_pi(fase)} rad",
              why="En ese punto y ese instante está en un extremo: solo hay una fase posible" if extremo else f"Con esa elongación hay dos fases posibles; como el punto {va}, la velocidad ωA·cos(…) es {'positiva' if va == _SUBE else 'negativa'} y queda una",
              latex=rf"{_tex(y0)} = {_tex(A)}\,\sin\left({_con_pi(w * t0 + lado * k * x0, True) if w * t0 + lado * k * x0 else '0'} + \varphi\right)\ \Rightarrow\ \varphi = {_con_pi(fase, True) if fase else '0'}\ \mathrm{{rad}}")
    traza.add(kind="metodo", rule="onda.ecuacion", label="Ecuación de la onda", before="", after=linea(False), why=f"Va hacia {'+x' if lado < 0 else '−x'}: el término de x {'resta' if lado < 0 else 'suma'}. En unidades del SI", latex=linea(True))

    valores: dict[str, Any] = {"ecuacion_de_la_onda": linea(False), "fase_inicial_rad": fase}
    unidades = {"fase_inicial_rad": "rad"}
    for clave, valor, unidad in (("amplitud_m", A, "m"), ("frecuencia_hz", f or w / (2 * math.pi), "Hz"), ("periodo_s", T or 2 * math.pi / w, "s"), ("frecuencia_angular_omega_rad_s", w, "rad/s"), ("numero_onda_k_rad_m", k, "rad/m"),
                                 ("longitud_onda_m", lam or 2 * math.pi / k, "m"), ("velocidad_propagacion_m_s", v or w / k, "m/s"), ("velocidad_transversal_maxima_m_s", rapidez or w * A, "m/s"), ("aceleracion_transversal_maxima_m_s2", w * w * A, "m/s²")):
        valores[clave], unidades[clave] = valor, unidad
    # segunda cuenta: la curva ya escrita, mirada en el punto dado y derivada con diferencias
    paso = 1e-4 / w
    pendiente = (y(x0, t0 + paso) - y(x0, t0 - paso)) / (2 * paso)
    esperada = math.copysign(w * math.sqrt(max(A * A - y0 * y0, 0.0)), 1 if va == _SUBE else -1)
    pares = [(y(x0, t0), y0, A), (pendiente, esperada, w * A), ((y(x0, t0 + paso) - 2 * y(x0, t0) + y(x0, t0 - paso)) / paso**2 * 1e-3, -w * w * y0 * 1e-3, w * w * A), (y(x0 - lado * w / k * 0.37 / w, t0 + 0.37 / w), y0, A)]       # la forma avanza con la velocidad de la onda
    if escrita:
        valores["sentido_de_la_onda"] = "hacia +x" if lado < 0 else "hacia −x"
        pares += [(y(i * 0.37 / k, i * 0.23 / w), escrita.altura(i * 0.37 / k, i * 0.23 / w), A) for i in range(1, 6)]
    for clave, sale, por, que in (("separacion_m", "desfase_entre_dos_puntos_rad", k, "Δφ = k·Δx: dos puntos en el mismo instante"), ("intervalo_s", "desfase_entre_dos_instantes_rad", w, "Δφ = ω·Δt: el mismo punto en dos instantes")):
        if (cuanto := _positivo(entrada, clave, "la separación" if por == k else "el intervalo de tiempo")) is not None:
            valores[sale], unidades[sale] = por * cuanto, "rad"
            traza.add(kind="metodo", rule="onda.desfase", label="Diferencia de fase", before="", after=f"Δφ = {_con_pi(por * cuanto)} rad", why=que, latex=rf"\Delta\varphi = {_con_pi(por, True)}\cdot {_tex(cuanto)} = {_con_pi(por * cuanto, True)}\ \mathrm{{rad}}")
    if (desfase := _positivo(entrada, "desfase_pedido_rad", "la diferencia de fase")) is not None:
        valores["separacion_de_ese_desfase_m"], unidades["separacion_de_ese_desfase_m"] = desfase / k, "m"
        traza.add(kind="metodo", rule="onda.desfase", label="Distancia entre los dos puntos", before="", after=f"Δx = {_numero(desfase / k)} m", why="Δx = Δφ/k, la más corta", latex=rf"\Delta x = \frac{{{_con_pi(desfase, True)}}}{{{_con_pi(k, True)}}} = {_tex(desfase / k)}\ \mathrm{{m}}")
    if _hay(entrada, "x_posicion_m") or _hay(entrada, "t_tiempo_s"):
        x, t = num(entrada, "x_posicion_m"), num(entrada, "t_tiempo_s")
        seno, coseno = (0.0 if abs(z) < 1e-12 else z for z in (math.sin(w * t + lado * k * x + fase), math.cos(w * t + lado * k * x + fase)))      # sin π no da 0 justo con decimales
        alli, rapidez_alli = A * seno, w * A * coseno
        for clave, valor, unidad in (("elongacion_y_m", alli, "m"), ("velocidad_transversal_m_s", rapidez_alli, "m/s"), ("aceleracion_transversal_m_s2", -w * w * alli if alli else 0.0, "m/s²")):
            valores[clave], unidades[clave] = valor, unidad
        pares.append((rapidez_alli, (y(x, t + paso) - y(x, t - paso)) / (2 * paso), w * A))
        traza.add(kind="metodo", rule="onda.punto", label="En el punto y el instante pedidos", before=f"x = {_numero(x)} m, t = {_numero(t)} s", after=f"y = {_numero(alli)} m, v = {_numero(rapidez_alli)} m/s",
                  why="Se ponen x y t en la ecuación; la velocidad del punto es la derivada de y respecto al tiempo", latex=rf"y = {_tex(alli)}\ \mathrm{{m}},\quad \frac{{\partial y}}{{\partial t}} = {_tex(rapidez_alli)}\ \mathrm{{m/s}}")
    return {"valores": valores, "unidades": unidades,
            "sello": contraste(*(("la ecuación en la forma general", "da en varios puntos e instantes lo mismo que la escrita, y la forma avanza a la velocidad de la onda") if escrita
                                else ("la ecuación, puesta en el punto dado", "da la elongación pedida, el punto se mueve hacia donde se dijo y la forma avanza a la velocidad de la onda")), *pares, rel=1e-6),
            "hipotesis": (("onda armónica que no pierde amplitud", "supuesta"),)}


__all__ = ["con_un_punto", "ecuacion_de_onda", "onda_escrita"]
