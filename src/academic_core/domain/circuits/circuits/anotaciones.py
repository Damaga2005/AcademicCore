# SPDX-License-Identifier: MIT
"""CI-7 ola 38 (§8.9.3): anotaciones de las gráficas — Mp, Q, picos y líneas
de especificación.

Todo sale de la **traza** (muestras ``(x, y)``), como el resto de lecturas de
CI-7. Tres anotaciones, cada una con su convención declarada:

* :func:`pico_resonancia` (Bode, ``y`` en dB, ``x`` = frecuencia > 0): el
  **máximo** de la curva, su exceso sobre el valor de la primera muestra
  (``Mp`` en dB, el «pico de resonancia») y el ``Q`` que dan los puntos de
  **−3 dB respecto al pico** (``Q = f_pico/Δf``, ancho de banda de potencia
  mitad). Solo hay resonancia si el máximo **no** está en un extremo de la
  traza y ``Mp > 0``; si falta un cruce de −3 dB, el pico se da sin ``Q``. El
  ``Q`` de la traza es una **estimación** (exacta solo para ``Q ≫ 1``): se dice.
* :func:`sobreimpulso` (respuesta temporal): ``Mp % = (máx − y_final) /
  |y_final − y_inicial|·100`` con ``y_inicial`` la primera muestra y
  ``y_final`` la **última** (se supone régimen alcanzado: si no lo está, el
  número no es el sobreimpulso del sistema; se avisa si la traza aún se mueve
  en su último 5 %).
* :func:`comprueba` (líneas de especificación): ¿la curva cumple
  ``y ≥ nivel`` (``"min"``) o ``y ≤ nivel`` (``"max"``) en ``[x_lo, x_hi]``?
  Devuelve el **peor punto** y el margen (positivo = cumple). Entre muestras
  la curva es la recta (en ``x`` lineal o en ``log₁₀ x``, según ``log_x``), así
  que el peor punto es siempre una muestra o un extremo del tramo.

Aritmética ``Decimal`` con 50 cifras; ``float`` se rechaza (P1 del contrato).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal, localcontext

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.cursores import _dec, _muestras
from academic_core.domain.circuits.circuits.cursores_log import _valor_log
from academic_core.domain.circuits.circuits.cursores import _valor as _valor_lin

_PRECISION = 50


@dataclass(frozen=True)
class PicoResonancia:
    f_pico: Decimal
    y_pico: Decimal
    mp_db: Decimal                 # y_pico − y(primera muestra)
    q: object = None               # Decimal | None
    f_baja: object = None          # −3 dB respecto al pico, por debajo
    f_alta: object = None
    avisos: tuple = field(default_factory=tuple)


def _cruce_log(xs, ys, nivel, indice, paso):
    """Primer cruce de ``nivel`` desde ``indice`` en dirección ``paso`` (±1),
    interpolado en log₁₀ x; ``None`` si no hay."""
    i = indice
    while 0 <= i + paso < len(xs):
        a, b = i, i + paso
        ya, yb = ys[a], ys[b]
        if (ya >= nivel > yb) or (ya > nivel >= yb):
            t = (nivel - ya) / (yb - ya)
            la, lb = xs[a].log10(), xs[b].log10()
            return Decimal(10) ** (la + t * (lb - la))
        i += paso
    return None


def pico_resonancia(puntos_db) -> PicoResonancia | None:
    """El pico de resonancia de una curva en dB contra frecuencia, o ``None``."""
    xs, ys = _muestras(puntos_db)
    for i, x in enumerate(xs):
        if x <= 0:
            raise EntradaInvalida(f"abscisa de la muestra {i}: la frecuencia tiene que ser > 0")
    if len(xs) < 3:
        return None
    imax = max(range(len(ys)), key=lambda i: (ys[i], -i))      # primera ocurrencia
    if imax in (0, len(xs) - 1):
        return None
    mp = ys[imax] - ys[0]
    if mp <= 0:
        return None
    avisos = []
    with localcontext() as ctx:
        ctx.prec = _PRECISION
        nivel = ys[imax] - Decimal(3)
        f_baja = _cruce_log(xs, ys, nivel, imax, -1)
        f_alta = _cruce_log(xs, ys, nivel, imax, +1)
        q = None
        if f_baja is not None and f_alta is not None and f_alta > f_baja:
            q = xs[imax] / (f_alta - f_baja)
            avisos.append("Q estimado con los puntos de −3 dB respecto al pico "
                          "(exacto solo para Q ≫ 1)")
        else:
            avisos.append("sin Q: la curva no baja 3 dB por los dos lados del pico")
    return PicoResonancia(xs[imax], ys[imax], mp, q, f_baja, f_alta, tuple(avisos))


@dataclass(frozen=True)
class Sobreimpulso:
    mp_pct: Decimal
    t_pico: Decimal
    y_pico: Decimal
    y_inicial: Decimal
    y_final: Decimal
    avisos: tuple = field(default_factory=tuple)


def sobreimpulso(puntos) -> Sobreimpulso | None:
    """``Mp %`` de una respuesta temporal, o ``None`` si no hay escalón
    (``y_final == y_inicial``) o no hay muestras."""
    xs, ys = _muestras(puntos)
    if len(xs) < 3:
        return None
    y0, yf = ys[0], ys[-1]
    if yf == y0:
        return None
    sentido = 1 if yf > y0 else -1
    # pico en el sentido del escalón
    imax = max(range(len(ys)), key=lambda i: (sentido * ys[i], -i))
    with localcontext() as ctx:
        ctx.prec = _PRECISION
        exceso = sentido * (ys[imax] - yf)
        mp = max(Decimal(0), exceso) / abs(yf - y0) * 100
    avisos = []
    cola = max(1, len(ys) // 20)
    rango = abs(yf - y0)
    if any(abs(y - yf) > rango / 100 for y in ys[-cola:]):
        avisos.append("la traza aún se mueve en su último 5 %: el valor final "
                      "podría no ser el de régimen")
    return Sobreimpulso(mp, xs[imax], ys[imax], y0, yf, tuple(avisos))


@dataclass(frozen=True)
class ResultadoSpec:
    cumple: bool
    peor_x: object = None          # Decimal | None (tramo vacío)
    peor_y: object = None
    margen: object = None          # >0 cumple; <0 incumple (en unidades de y)
    violaciones: int = 0           # muestras del tramo que incumplen
    avisos: tuple = field(default_factory=tuple)


def comprueba(puntos, tipo: str, nivel, x_lo=None, x_hi=None, *,
              log_x: bool = False) -> ResultadoSpec:
    """¿Cumple la traza ``y ≥ nivel`` (``"min"``) o ``y ≤ nivel`` (``"max"``)
    en ``[x_lo, x_hi]``? Falla cerrado: un tramo que no corta la traza no se
    da por cumplido (``cumple=False`` con aviso)."""
    if tipo not in ("min", "max"):
        raise EntradaInvalida("tipo de especificación: «min» (y ≥ nivel) o «max» (y ≤ nivel)")
    xs, ys = _muestras(puntos)
    n = _dec(nivel, "nivel")
    if log_x:
        for i, x in enumerate(xs):
            if x <= 0:
                raise EntradaInvalida(f"abscisa de la muestra {i}: en escala log tiene que ser > 0")
    if not xs:
        return ResultadoSpec(False, avisos=("no hay traza",))
    a = xs[0] if x_lo is None else _dec(x_lo, "x_lo")
    b = xs[-1] if x_hi is None else _dec(x_hi, "x_hi")
    if a > b:
        a, b = b, a
    a, b = max(a, xs[0]), min(b, xs[-1])
    if a > b:
        return ResultadoSpec(False, avisos=("el tramo no corta la traza: no se puede comprobar",))
    valor = _valor_log if log_x else _valor_lin
    candidatos = [(a, valor(xs, ys, a))]
    candidatos += [(x, y) for x, y in zip(xs, ys) if a < x < b]
    if b > a:
        candidatos.append((b, valor(xs, ys, b)))
    signo = 1 if tipo == "min" else -1
    # margen de cada candidato: >0 cumple
    margenes = [(signo * (y - n), x, y) for x, y in candidatos]
    peor = min(margenes, key=lambda m: m[0])
    violaciones = sum(1 for m in margenes if m[0] < 0)
    return ResultadoSpec(peor[0] >= 0, peor[1], peor[2], peor[0], violaciones)
