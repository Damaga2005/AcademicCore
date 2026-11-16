# SPDX-License-Identifier: MIT
"""CI-AN-36: amplitud del oscilador de Wien estabilizada con dos diodos en antiparalelo.

Circuito: puente de Wien con ``R1 = R2 = R`` y ``C1 = C2 = C`` en la entrada no inversora; el
amplificador no inversor tiene ``Rg`` a masa y en la realimentación ``Rf1`` en serie con
``Rf2 ∥ (D ∥ D invertido)``. Con op-amp ideal (sin saturar), la salida es una función **estática**
de ``v+``::

    i = v+/Rg;   v_d/Rf2 + 2·I_s·sinh(v_d/(n·V_T)) = i;   v_out = g(v+) = v+ + i·Rf1 + v_d

Ganancia de pequeña señal ``Av0 = 1 + (Rf1 + Rf2)/Rg`` (tiene que superar 3 para arrancar) y de
gran señal ``Av∞ = 1 + Rf1/Rg`` (tiene que quedar por debajo de 3 para limitar).

Amplitud por **balance armónico** (función descriptiva): con ``v+ = A·sin θ``, la ganancia
equivalente al fundamental es ``N(A) = (4/(π·A))·∫₀^{π/2} g(A sin θ)·sin θ dθ``; el puente da
``β(jω₀) = 1/3`` con fase nula, así que la amplitud de régimen cumple ``N(A) = 3``. ``N`` decrece
con ``A`` (de ``Av0`` a ``Av∞``), por lo que la raíz es única y estable (``dN/dA < 0``).

Es una **aproximación de primer armónico**: supone ``v+`` sinusoidal (el puente filtra los
armónicos de ``v_out``). Se informa la distorsión de ``g(A sin θ)`` (THD de la salida con ``v+``
sinusoidal) como indicador de su validez. Segundo camino interno: la misma integral con el doble
de paneles de Gauss-Legendre (convergencia) y la comprobación de ``N(A) = 3`` y ``dN/dA < 0``.
No modela la saturación del op-amp, su GBW ni su slew, ni la deriva de los diodos con T.
"""

from __future__ import annotations

from decimal import Decimal

from academic_core.domain.circuits.math.trig import decimal_cos, decimal_pi, decimal_sin, decimal_sqrt

from .contrato import EntradaInvalida, con_precision

__all__ = ["amplitud_cuadratura", "amplitud_desfase_diodos", "amplitud_wien_diodos", "salida_estatica"]

_UNO = Decimal(1)
_CERO = Decimal(0)


def _num(x, que: str) -> Decimal:
    try:
        v = Decimal(str(x))
    except Exception as exc:  # noqa: BLE001
        raise EntradaInvalida(f"{que}: no es un número ({x!r})") from exc
    if not v.is_finite():
        raise EntradaInvalida(f"{que}: no es finito")
    return v


def _vd(i: Decimal, rf2: Decimal, is_: Decimal, nvt: Decimal) -> Decimal:
    """Tensión del paralelo Rf2 ∥ diodos con corriente ``i``: raíz única de una función creciente."""
    if i == 0:
        return _CERO
    s = 1 if i > 0 else -1
    a = abs(i)
    h = lambda v: v / rf2 + 2 * is_ * ((v / nvt).exp() - (-v / nvt).exp()) / 2 - a
    lo, hi = _CERO, a * rf2                      # h(0) < 0 ≤ h(a·Rf2)
    v = min(hi, nvt * (a / (2 * is_) + 1).ln())  # arranque: diodo dominante
    for _ in range(200):                         # Newton con salvaguarda de bisección
        fv = h(v)
        if fv > 0:
            hi = v
        else:
            lo = v
        d = _UNO / rf2 + 2 * is_ * ((v / nvt).exp() + (-v / nvt).exp()) / (2 * nvt)
        nuevo = v - fv / d
        if not (lo < nuevo < hi):
            nuevo = (lo + hi) / 2
        if abs(nuevo - v) <= Decimal("1e-40") * max(_UNO, abs(v)):
            v = nuevo
            break
        v = nuevo
    return s * v


def salida_estatica(vp, rg, rf1, rf2, is_="1e-14", n="1", vt="0.025852") -> Decimal:
    """``g(v+)``: la salida del amplificador no inversor con los diodos (op-amp ideal)."""
    vp, rg, rf1, rf2 = (_num(x, q) for x, q in ((vp, "v+"), (rg, "Rg"), (rf1, "Rf1"), (rf2, "Rf2")))
    is_, nvt = _num(is_, "Is"), _num(n, "n") * _num(vt, "VT")
    with con_precision():
        i = vp / rg
        return vp + i * rf1 + _vd(i, rf2, is_, nvt)


def _gauss5():
    r = decimal_sqrt(Decimal(10) / 7)
    x1, x2 = decimal_sqrt(5 - 2 * r) / 3, decimal_sqrt(5 + 2 * r) / 3
    s70 = decimal_sqrt(Decimal(70))
    w0, w1, w2 = Decimal(128) / 225, (322 + 13 * s70) / 900, (322 - 13 * s70) / 900
    return ((_CERO, w0), (x1, w1), (-x1, w1), (x2, w2), (-x2, w2))


def _coef(g, A: Decimal, k: int, paneles: int) -> Decimal:
    """b_k = (4/π)∫₀^{π/2} g(A sin θ)·sin(kθ) dθ (k impar; g impar ⇒ simetría de cuarto de onda)."""
    pi = decimal_pi()
    h = pi / 2 / paneles
    acc = _CERO
    for p in range(paneles):
        c = h * p + h / 2
        for x, w in _gauss5():
            th = c + h / 2 * x
            acc += w * g(A * decimal_sin(th)) * decimal_sin(k * th)
    return 4 / pi * acc * h / 2


def _balance(g, objetivo: Decimal, escala: Decimal, paneles: int) -> tuple:
    """Raíz de ``N(A) = objetivo`` (``N`` monótona decreciente) y sus magnitudes derivadas.

    Devuelve ``(A, b1, [b3, b5, b7, b9], THD, g(A), N(A) con el doble de paneles, dN/dA)``.
    """
    Nf = lambda A, p=paneles: _coef(g, A, 1, p) / A
    lo, hi = escala / 1000, escala
    while Nf(hi) > objetivo:
        lo, hi = hi, hi * 2
        if hi > Decimal("1e6"):
            raise EntradaInvalida("no se encontró la amplitud (¿parámetros extremos?)")
    # regula falsi (Illinois) sobre F(A) = N(A) − objetivo: el intervalo [lo, hi] sigue
    # acotando la raíz en cada paso
    flo, fhi = Nf(lo) - objetivo, Nf(hi) - objetivo
    lado = 0
    A = hi
    for _ in range(60):
        A = (lo * fhi - hi * flo) / (fhi - flo)
        fa = Nf(A) - objetivo
        if abs(fa) <= Decimal("1e-15") * objetivo or (hi - lo) <= Decimal("1e-15") * A:
            break
        if fa > 0:
            lo, flo = A, fa
            if lado == 1:
                fhi /= 2
            lado = 1
        else:
            hi, fhi = A, fa
            if lado == -1:
                flo /= 2
            lado = -1
    b1 = _coef(g, A, 1, paneles)
    armonicos = [_coef(g, A, k, paneles) for k in (3, 5, 7, 9)]
    thd = decimal_sqrt(sum((x * x for x in armonicos), _CERO)) / abs(b1)
    n_doble = _coef(g, A, 1, 2 * paneles) / A
    dA = A * Decimal("1e-6")
    dN = (Nf(A + dA) - Nf(A - dA)) / (2 * dA)
    return A, b1, armonicos, thd, g(A), n_doble, dN


def amplitud_wien_diodos(r, c, rg, rf1, rf2, *, is_="1e-14", n="1", vt="0.025852",
                         paneles: int = 48) -> dict:
    """Amplitud de régimen del Wien con diodos por balance armónico ``N(A) = 3``."""
    R, C, RG, RF1, RF2 = (_num(x, q) for x, q in ((r, "R"), (c, "C"), (rg, "Rg"), (rf1, "Rf1"), (rf2, "Rf2")))
    IS, N, VT = _num(is_, "Is"), _num(n, "n"), _num(vt, "VT")
    if min(R, C, RG, RF2, IS, N, VT) <= 0 or RF1 < 0:
        raise EntradaInvalida("R, C, Rg, Rf2, Is, n y VT positivos; Rf1 ≥ 0")
    if paneles < 4:
        raise EntradaInvalida("al menos 4 paneles")
    av0, avinf = _UNO + (RF1 + RF2) / RG, _UNO + RF1 / RG
    if av0 <= 3:
        raise EntradaInvalida(f"no arranca: Av0 = 1 + (Rf1+Rf2)/Rg = {av0} ≤ 3")
    if avinf >= 3:
        raise EntradaInvalida(f"no limita: Av∞ = 1 + Rf1/Rg = {avinf} ≥ 3 (los diodos no bastan; "
                              "saturaría el op-amp, fuera de este modelo)")
    with con_precision():
        nvt = N * VT
        g = lambda v: v + v / RG * RF1 + _vd(v / RG, RF2, IS, nvt)
        A, b1, armonicos, thd, pico, n_doble, dN = _balance(g, Decimal(3), nvt, paneles)
        ok_conv = abs(n_doble - 3) <= Decimal("1e-12")
        ok_est = dN < 0
        w0 = _UNO / (R * C)
        f0 = w0 / (2 * decimal_pi())
    return {
        "f0": f0,
        "A_vmas": A,
        "Vout_fundamental": b1,
        "Vout_pico": pico,
        "THD_salida": thd,
        "armonicos_salida": tuple(zip((3, 5, 7, 9), armonicos)),
        "Av0": av0,
        "Av_inf": avinf,
        "dN_dA": dN,
        "verificacion": (
            ("arranca y limita", True, f"Av0 = {av0} > 3 > Av∞ = {avinf}"),
            ("N(A) = 3 con el doble de paneles (cuadratura convergida)", ok_conv, f"N = {n_doble}"),
            ("la amplitud es estable (dN/dA < 0)", ok_est, f"dN/dA = {dN} 1/V"),
        ),
        "convencion": ("balance armónico de primer armónico con v+ sinusoidal; op-amp ideal sin "
                       "saturación; diodos de Shockley iguales sin resistencia serie ni capacidad; "
                       "la THD es la de g(A·sin θ), no la de v+ (que el puente filtra); f0 es la "
                       "frecuencia lineal 1/(2πRC): el balance de primer armónico con una no "
                       "linealidad sin memoria no predice el corrimiento de frecuencia por los "
                       "armónicos (en simulación, el periodo real resulta mayor, del orden de la THD)"),
    }


def amplitud_desfase_diodos(r, c, rg, rf1, rf2, *, is_="1e-14", n="1", vt="0.025852",
                            paneles: int = 48) -> dict:
    """Desfase RC (escalera de paso alto de tres etapas, sin aisladores) con amplificador **inversor**
    limitado por diodos: ``|v_out| = i·Rf1 + v_d(i)``, ``i = v_in/Rg``. Amplitud por ``N(A) = 29``.

    La red se supone leída por una entrada de alta impedancia (la del temario, la de
    ``osciladores.disena_desfase_rc``): un amplificador inversor con su ``Rg`` conectado a la
    última R la cargaría y cambiaría f₀ y la atenuación, y eso no se modela.
    """
    R, C, RG, RF1, RF2 = (_num(x, q) for x, q in ((r, "R"), (c, "C"), (rg, "Rg"), (rf1, "Rf1"), (rf2, "Rf2")))
    IS, N, VT = _num(is_, "Is"), _num(n, "n"), _num(vt, "VT")
    if min(R, C, RG, RF2, IS, N, VT) <= 0 or RF1 < 0:
        raise EntradaInvalida("R, C, Rg, Rf2, Is, n y VT positivos; Rf1 ≥ 0")
    if paneles < 4:
        raise EntradaInvalida("al menos 4 paneles")
    objetivo = Decimal(29)
    av0, avinf = (RF1 + RF2) / RG, RF1 / RG
    if av0 <= objetivo:
        raise EntradaInvalida(f"no arranca: |Av0| = (Rf1+Rf2)/Rg = {av0} ≤ 29")
    if avinf >= objetivo:
        raise EntradaInvalida(f"no limita: |Av∞| = Rf1/Rg = {avinf} ≥ 29 (saturaría el op-amp, fuera del modelo)")
    with con_precision():
        nvt = N * VT
        g = lambda v: v / RG * RF1 + _vd(v / RG, RF2, IS, nvt)       # módulo; el signo lo pone el inversor
        A, b1, armonicos, thd, pico, n_doble, dN = _balance(g, objetivo, nvt, paneles)
        ok_conv = abs(n_doble - objetivo) <= Decimal("1e-11")
        f0 = _UNO / (2 * decimal_pi() * R * C * decimal_sqrt(Decimal(6)))
    return {
        "f0": f0, "A_entrada": A, "Vout_fundamental": b1, "Vout_pico": pico, "THD_salida": thd,
        "armonicos_salida": tuple(zip((3, 5, 7, 9), armonicos)), "Av0": av0, "Av_inf": avinf, "dN_dA": dN,
        "verificacion": (
            ("arranca y limita", True, f"|Av0| = {av0} > 29 > |Av∞| = {avinf}"),
            ("N(A) = 29 con el doble de paneles (cuadratura convergida)", ok_conv, f"N = {n_doble}"),
            ("la amplitud es estable (dN/dA < 0)", dN < 0, f"dN/dA = {dN} 1/V"),
        ),
        "convencion": ("balance de primer armónico con la entrada sinusoidal; red de tres RC de paso "
                       "alto leída sin carga (|H(jω₀)| = 1/29); op-amp ideal sin saturación; diodos de "
                       "Shockley iguales; f0 lineal 1/(2πRC√6), sin el corrimiento por armónicos"),
    }


def amplitud_cuadratura(*_a, **_k):
    """No determinada por este modelo (falla cerrado).

    Con dos integradores ideales y un inversor, ``T(jω) = Av/(ωRC)²`` es real y positiva a toda
    frecuencia: con una no linealidad sin memoria, el balance de primer armónico da una sola
    ecuación ``N(A) = (ωRC)²`` para dos incógnitas (A, ω). La amplitud de un oscilador de
    cuadratura real la fija un mecanismo explícito (amortiguamiento y recorte en un integrador,
    CAG), que habría que modelar con su propia dinámica.
    """
    raise EntradaInvalida("oscilador de cuadratura: la amplitud no queda determinada por el balance "
                          "armónico con integradores ideales y una no linealidad sin memoria; "
                          "hace falta modelar el control de amplitud (no implementado)")
