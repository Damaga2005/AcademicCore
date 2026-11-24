# SPDX-License-Identifier: MIT
"""CI-7 ola 40 (§8.9.3): anotaciones y líneas de especificación en las vistas
que la ola 38 dejó sin ellas (espectro, barrido, I-V, trazador, Nyquist y
Smith).

La ola 38 hizo :func:`anotaciones.comprueba` (``y ≥ nivel`` / ``y ≤ nivel`` en
un tramo) para curvas ``y(x)``. Aquí se añade lo que esas vistas necesitan y
que no es una curva ``y(x)`` única:

* :func:`pico_dominante` (espectro): la muestra de mayor ``y`` con ``x > 0``
  (la componente continua, ``f = 0``, no cuenta: se declara). En un empate,
  la primera. Es el máximo de las **muestras**, no un pico interpolado entre
  bins.
* :func:`extremos` (barrido, I-V): máximo y mínimo de las muestras, con su
  abscisa (primera ocurrencia).
* :func:`comprueba_familia` (trazador): la misma regla que ``comprueba`` sobre
  **cada** curva de una familia. Tres veredictos: ``"CUMPLE"`` (todas las
  curvas se comprobaron y cumplen), ``"NO CUMPLE"`` (alguna curva comprobada
  incumple) y ``"SIN VERIFICAR"`` (ninguna incumple, pero alguna no se pudo
  comprobar porque el tramo no la corta, o no hay curvas). Falla cerrado: lo
  que no se comprueba no se da por cumplido.
* :func:`margen_modulo` (Nyquist): la distancia **mínima** del punto crítico
  ``−1`` a la trayectoria, tomada como la poligonal que se dibuja (distancia
  punto-segmento exacta, no solo a las muestras). ``Ms = 1/d`` es el pico de
  la sensibilidad ``|1/(1 + L)|`` **sobre la poligonal**; con ``d = 0`` la
  curva pasa por ``−1`` y ``Ms`` no existe. Especificación ``d ≥ d_min``.
  Solo tiene sentido si la curva es la de la **ganancia de lazo** ``L(jω)``
  (como el ``−1`` de la vista): se dice en el aviso. La distancia real a la
  curva continua puede ser **menor** que la de la poligonal entre muestras
  (la cuerda corta por fuera de un arco): la cota se declara.
* :func:`comprueba_roe` (Smith): ``|Γ|`` máximo de la carga y su trayectoria,
  ``ROE = (1 + |Γ|)/(1 − |Γ|)`` y la especificación ``ROE ≤ S``, que equivale
  a ``|Γ| ≤ (S − 1)/(S + 1)``. Con ``|Γ| ≥ 1`` la ROE no es finita. ``|Γ|`` no
  cambia al pasar de la carta Z a la Y (``Γ_Y = −Γ``).

Aritmética ``Decimal`` con 50 cifras; ``float`` se rechaza (P1 del contrato).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal, localcontext

from academic_core.domain.circuits.circuits.anotaciones import ResultadoSpec, comprueba
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.cursores import _dec

_PRECISION = 50
_EMPATE_RELATIVO = Decimal("1e-30")   # |Γ|² iguales salvo redondeo (comprueba_roe)


def _pares(puntos, nombre: str = "muestra") -> tuple:
    """Pares ``(x, y)`` en ``Decimal`` sin exigir orden (para curvas 2D)."""
    salida = []
    for i, punto in enumerate(puntos):
        try:
            x, y = punto
        except (TypeError, ValueError) as exc:
            raise EntradaInvalida(f"{nombre} {i}: tiene que ser un par (x, y)") from exc
        salida.append((_dec(x, f"x de la {nombre} {i}"), _dec(y, f"y de la {nombre} {i}")))
    return tuple(salida)


# ── picos y extremos ────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Pico:
    x: Decimal
    y: Decimal
    avisos: tuple = field(default_factory=tuple)


def pico_dominante(puntos) -> Pico | None:
    """La muestra de mayor ``y`` con ``x > 0`` (primera en un empate), o
    ``None`` si no hay ninguna con ``x > 0``."""
    pares = _pares(puntos)
    candidatos = [(i, x, y) for i, (x, y) in enumerate(pares) if x > 0]
    if not candidatos:
        return None
    i, x, y = max(candidatos, key=lambda c: (c[2], -c[0]))
    avisos = []
    if any(x0 == 0 for x0, _ in pares):
        avisos.append("la componente continua (f = 0) no cuenta como pico")
    return Pico(x, y, tuple(avisos))


@dataclass(frozen=True)
class Extremos:
    x_max: Decimal
    y_max: Decimal
    x_min: Decimal
    y_min: Decimal


def extremos(puntos) -> Extremos | None:
    """Máximo y mínimo de las muestras (primera ocurrencia), o ``None``."""
    pares = _pares(puntos)
    if not pares:
        return None
    imax = max(range(len(pares)), key=lambda i: (pares[i][1], -i))
    imin = min(range(len(pares)), key=lambda i: (pares[i][1], i))
    return Extremos(pares[imax][0], pares[imax][1], pares[imin][0], pares[imin][1])


# ── especificación sobre una familia de curvas ──────────────────────────────


@dataclass(frozen=True)
class ResultadoFamilia:
    veredicto: str                       # "CUMPLE" | "NO CUMPLE" | "SIN VERIFICAR"
    peor_curva: object = None            # nombre de la curva del peor punto
    peor: object = None                  # ResultadoSpec del peor punto
    por_curva: tuple = ()                # ((nombre, ResultadoSpec), ...)
    sin_comprobar: tuple = ()            # nombres de las curvas que el tramo no corta
    avisos: tuple = field(default_factory=tuple)

    @property
    def cumple(self) -> bool:
        return self.veredicto == "CUMPLE"


def comprueba_familia(familia, tipo: str, nivel, x_lo=None, x_hi=None, *,
                      log_x: bool = False) -> ResultadoFamilia:
    """``comprueba`` sobre cada curva ``(nombre, puntos)`` de ``familia``."""
    por_curva = []
    sin_comprobar = []
    for nombre, puntos in familia:
        res = comprueba(tuple(puntos), tipo, nivel, x_lo, x_hi, log_x=log_x)
        por_curva.append((str(nombre), res))
        if res.peor_x is None:
            sin_comprobar.append(str(nombre))
    comprobadas = [(n, r) for n, r in por_curva if r.peor_x is not None]
    if not por_curva:
        return ResultadoFamilia("SIN VERIFICAR", avisos=("no hay curvas",))
    if not comprobadas:
        return ResultadoFamilia("SIN VERIFICAR", por_curva=tuple(por_curva),
                                sin_comprobar=tuple(sin_comprobar),
                                avisos=("el tramo no corta ninguna curva",))
    peor_n, peor_r = min(comprobadas, key=lambda nr: nr[1].margen)
    avisos = []
    if peor_r.margen < 0:
        veredicto = "NO CUMPLE"
    elif sin_comprobar:
        veredicto = "SIN VERIFICAR"
        avisos.append("sin comprobar (el tramo no las corta): " + ", ".join(sin_comprobar))
    else:
        veredicto = "CUMPLE"
    return ResultadoFamilia(veredicto, peor_n, peor_r, tuple(por_curva),
                            tuple(sin_comprobar), tuple(avisos))


# ── Nyquist: margen de módulo ───────────────────────────────────────────────


@dataclass(frozen=True)
class MargenModulo:
    distancia: Decimal                   # d mínima de −1 a la poligonal
    x: Decimal                           # el punto de la poligonal más cercano
    y: Decimal
    curva: int                           # índice de la curva (0 = ω > 0)
    ms: object = None                    # 1/d (Decimal) o None si d = 0
    cumple: object = None                # None sin especificación
    margen: object = None                # d − d_min
    avisos: tuple = field(default_factory=tuple)


def _mas_cercano(px, py, ax, ay, bx, by):
    """Punto de ``[A, B]`` más cercano a ``P`` y su distancia al cuadrado."""
    dx, dy = bx - ax, by - ay
    l2 = dx * dx + dy * dy
    if l2 == 0:
        t = Decimal(0)
    else:
        t = ((px - ax) * dx + (py - ay) * dy) / l2
        t = min(Decimal(1), max(Decimal(0), t))
    qx, qy = ax + t * dx, ay + t * dy
    return qx, qy, (px - qx) ** 2 + (py - qy) ** 2


AVISO_MARGEN = ("margen de módulo de la poligonal dibujada: vale si la curva es la "
                "ganancia de lazo L(jω); entre muestras la curva real puede pasar "
                "más cerca de −1")


def margen_modulo(curvas, d_min=None, critico=(-1, 0)) -> MargenModulo | None:
    """Distancia mínima de ``critico`` a las poligonales ``curvas`` (cada una
    una secuencia de ``(re, im)``) y, con ``d_min``, si cumple ``d ≥ d_min``.
    ``None`` si ninguna curva tiene puntos."""
    cx, cy = _dec(critico[0], "re del punto crítico"), _dec(critico[1], "im del punto crítico")
    lim = None if d_min is None else _dec(d_min, "d_min")
    if lim is not None and lim < 0:
        raise EntradaInvalida("d_min: la distancia mínima no puede ser negativa")
    mejor = None
    with localcontext() as ctx:
        ctx.prec = _PRECISION
        for k, curva in enumerate(curvas):
            pares = _pares(curva, "punto")
            if not pares:
                continue
            segmentos = zip(pares, pares[1:]) if len(pares) > 1 else [(pares[0], pares[0])]
            for (ax, ay), (bx, by) in segmentos:
                qx, qy, d2 = _mas_cercano(cx, cy, ax, ay, bx, by)
                if mejor is None or d2 < mejor[0]:
                    mejor = (d2, qx, qy, k)
        if mejor is None:
            return None
        d2, qx, qy, k = mejor
        d = d2.sqrt()
        ms = None if d == 0 else 1 / d
        avisos = [AVISO_MARGEN]
        if d == 0:
            avisos.append("la curva pasa por el punto crítico: Ms no es finito")
        cumple = margen = None
        if lim is not None:
            margen = d - lim
            cumple = margen >= 0
    return MargenModulo(d, qx, qy, k, ms, cumple, margen, tuple(avisos))


# ── Smith: ROE máxima ───────────────────────────────────────────────────────


@dataclass(frozen=True)
class ResultadoROE:
    gamma_max: Decimal                   # |Γ| máximo de los puntos
    indice: int                          # el punto del máximo (0 = la carga)
    roe: object = None                   # Decimal o None si |Γ| ≥ 1
    cumple: object = None                # None sin especificación
    gamma_lim: object = None             # (S − 1)/(S + 1)
    margen: object = None                # gamma_lim − |Γ|max  (>0 cumple)
    avisos: tuple = field(default_factory=tuple)


def _re_im(g, i):
    if hasattr(g, "re") and hasattr(g, "im"):
        return _dec(g.re, f"re de Γ {i}"), _dec(g.im, f"im de Γ {i}")
    try:
        re, im = g
    except (TypeError, ValueError) as exc:
        raise EntradaInvalida(f"Γ {i}: tiene que ser un complejo (re, im)") from exc
    return _dec(re, f"re de Γ {i}"), _dec(im, f"im de Γ {i}")


def roe_de(gamma_mod) -> Decimal | None:
    """``(1 + |Γ|)/(1 − |Γ|)``; ``None`` si ``|Γ| ≥ 1``."""
    g = _dec(gamma_mod, "|Γ|")
    if g < 0:
        raise EntradaInvalida("|Γ| no puede ser negativo")
    if g >= 1:
        return None
    with localcontext() as ctx:
        ctx.prec = _PRECISION
        return (1 + g) / (1 - g)


def comprueba_roe(gammas, roe_max=None) -> ResultadoROE | None:
    """``|Γ|`` máximo de ``gammas`` (la carga y su trayectoria) y, con
    ``roe_max`` (≥ 1), si cumple ``ROE ≤ roe_max``. ``None`` sin puntos."""
    s = None if roe_max is None else _dec(roe_max, "ROE máxima")
    if s is not None and s < 1:
        raise EntradaInvalida("la ROE máxima tiene que ser ≥ 1")
    mejor = None
    with localcontext() as ctx:
        ctx.prec = _PRECISION
        # CI-16 F11: se compara |Γ|² y se saca la raíz una vez (√ es creciente); 10 000
        # raíces en Decimal costaban ~25 ms. Un punto posterior solo gana si supera al
        # mejor en más de una parte en 10³⁰: en una línea sin pérdidas todos los |Γ| son
        # iguales salvo el redondeo, y antes salía como «máximo» un punto cualquiera de
        # la trayectoria (el 748 de 10 000). Ahora sale el primero (la carga). El |Γ|
        # devuelto es el de ese punto: dista del máximo exacto menos de esa parte.
        for i, g in enumerate(gammas):
            re, im = _re_im(g, i)
            m2 = re * re + im * im
            if mejor is None or m2 - mejor[0] > mejor[0] * _EMPATE_RELATIVO:
                mejor = (m2, i)
        if mejor is None:
            return None
        m2, i = mejor
        m = m2.sqrt()
        roe = roe_de(m)
        avisos = []
        if roe is None:
            avisos.append("|Γ| ≥ 1: la ROE no es finita (carga sin parte resistiva positiva)")
        cumple = lim = margen = None
        if s is not None:
            lim = (s - 1) / (s + 1)
            margen = lim - m
            cumple = margen >= 0
    return ResultadoROE(m, i, roe, cumple, lim, margen, tuple(avisos))


__all__ = [
    "AVISO_MARGEN", "Extremos", "MargenModulo", "Pico", "ResultadoFamilia",
    "ResultadoROE", "ResultadoSpec", "comprueba_familia", "comprueba_roe", "extremos",
    "margen_modulo", "pico_dominante", "roe_de",
]
