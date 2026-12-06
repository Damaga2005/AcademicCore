# SPDX-License-Identifier: MIT
"""CI-AN-48: bandgap con compensación de la curvatura de V_BE (``calc_bandgap_curvatura``).

Oráculos independientes, en ``mpmath`` (40 dígitos):

* V_BE(T) de Shockley escrita aparte, con ``I_s = I_s0·(T/T₀)^XTI·e^{−E_g/k·(1/T − 1/T₀)}`` e
  ``I_C = I_C0·(T/T₀)^α``.
* La forma de Tsividis (1980), ``V_BE = E_g − (E_g − V_BE0)·T/T₀ − (XTI − α)·(kT/q)·ln(T/T₀)``, que
  debe coincidir con Shockley salvo el «+1» de ``ln(I_C/I_s + 1)``.
* Mínimos cuadrados propios (``mp.lu_solve`` de las ecuaciones normales) sobre **200** temperaturas,
  distintas de las 41 que usa el módulo, y la excursión recalculada en mpmath con los K y λ del módulo.
* La curvatura que deja la compensación de primer orden, según Tsividis:
  ``ΔV = −(XTI − α)·(k/q)·[T·ln(T/T₀) − (T − T₀)]``.
* Metamórfica: el resto de la compensación es del orden de ``δ = máx I_s/I_C``; si se divide I_s0
  por 100, la excursión compensada cae unas 100 veces.

Alcance: el modelo de Shockley con E_g constante (sin estrechamiento de la banda ni dependencia
E_g(T) de Varshni), sin efecto Early, sumas ideales (resistencias sin deriva), los dos transistores
con el mismo I_s0 y la misma corriente en T₀. Sin caso oficial resuelto (regla 11).
"""

from __future__ import annotations

import time

import mpmath as mp
import pytest

from academic_core.domain.circuits.circuits.contrato import VERIFICADO, EntradaInvalida
from academic_core.domain.circuits.circuits.no_lineales_an import calc_bandgap_curvatura

mp.mp.dps = 40
KQ = mp.mpf("1.380649e-23") / mp.mpf("1.602176634e-19")
SI = {"uA": "1e-6", "mA": "1e-3", "nA": "1e-9", "A": "1"}


def m(x):
    return mp.mpf(str(x))


def corriente(txt):
    a, u = txt.split()
    return m(a) * m(SI[u])


def vbe(T, ic, is0, t0, eg, xti, a):
    Is = is0 * (T / t0) ** xti * mp.e ** (-(eg / KQ) * (1 / T - 1 / t0))
    return KQ * T * mp.log(ic * (T / t0) ** a / Is + 1)


CASOS = [
    dict(),
    dict(xti="3.5", alfa="2"),
    dict(ic="1 mA", t_max="150"),
    dict(ic="100 nA", is0="1e-17 A", eg="1.17", xti="4", t0="320", t_min="-55", t_max="85"),
    dict(alfa="0.5", xti="2"),
]
DEF = dict(ic="10 uA", is0="1e-15 A", t0="300", eg="1.12", xti="3", alfa="1", t_min="-40", t_max="125")


def parametros(kw):
    p = dict(DEF, **kw)
    return (corriente(p["ic"]), corriente(p["is0"]), m(p["t0"]), m(p["eg"]), m(p["xti"]), m(p["alfa"]),
            m(p["t_min"]) + mp.mpf("273.15"), m(p["t_max"]) + mp.mpf("273.15"))


@pytest.mark.parametrize("kw", CASOS)
def test_k_lambda_y_excursion_contra_mpmath(kw):
    r = calc_bandgap_curvatura(**kw)
    assert r.sello.veredicto == VERIFICADO, r.sello.detalle
    ic, is0, t0, eg, xti, a, tmin, tmax = parametros(kw)
    v0 = vbe(t0, ic, is0, t0, eg, xti, a)
    K, lam = (eg - v0) / (KQ * t0), (xti - a) / a
    assert abs(m(r.valor["K"]) / K - 1) < mp.mpf("1e-35")
    assert abs(m(r.valor["lambda"]) - lam) < mp.mpf("1e-35")
    ts = [tmin + (tmax - tmin) * i / 40 for i in range(41)]
    vr = [vbe(T, ic, is0, t0, eg, xti, a) + K * KQ * T
          + lam * (vbe(T, ic, is0, t0, eg, xti, a) - vbe(T, ic, is0, t0, eg, xti, 0)) for T in ts]
    assert abs(m(r.valor["excursion_con_mV"]) - (max(vr) - min(vr)) * 1000) < mp.mpf("1e-25")
    # el resto compensado es del orden de δ·V_T (el «+1» despreciado)
    delta = m(r.valor["delta_Is_Ic"])
    assert (max(vr) - min(vr)) <= 20 * delta * KQ * tmax * (1 + lam)


@pytest.mark.parametrize("kw", CASOS)
def test_tsividis_y_minimos_cuadrados_independientes(kw):
    r = calc_bandgap_curvatura(**kw)
    ic, is0, t0, eg, xti, a, tmin, tmax = parametros(kw)
    delta = m(r.valor["delta_Is_Ic"])
    v0 = vbe(t0, ic, is0, t0, eg, xti, a)
    ts = [tmin + (tmax - tmin) * i / 199 for i in range(200)]
    for T in ts[::20]:                       # Tsividis = Shockley salvo el «+1»
        tsiv = eg - (eg - v0) * T / t0 - (xti - a) * KQ * T * mp.log(T / t0)
        assert abs(vbe(T, ic, is0, t0, eg, xti, a) - tsiv) <= 2 * delta * KQ * T
    # mínimos cuadrados propios: V_ref = V_BE + K·V_T + λ·Δ constante  ⇔  −V_BE ≈ K·V_T + λ·Δ − V_ref
    A = mp.matrix(3, 3)
    b = mp.matrix(3, 1)
    for T in ts:
        f = [KQ * T, vbe(T, ic, is0, t0, eg, xti, a) - vbe(T, ic, is0, t0, eg, xti, 0), mp.mpf(1)]
        y = -vbe(T, ic, is0, t0, eg, xti, a)
        for i in range(3):
            b[i] += f[i] * y
            for j in range(3):
                A[i, j] += f[i] * f[j]
    K_ls, lam_ls, c = mp.lu_solve(A, b)
    assert abs(K_ls / m(r.valor["K"]) - 1) <= 20 * delta
    assert abs(lam_ls - m(r.valor["lambda"])) <= 20 * delta * max(1, abs(m(r.valor["lambda"])))
    assert abs(-c - eg) <= 20 * delta * eg


@pytest.mark.parametrize("kw", CASOS)
def test_curvatura_sin_compensar_es_la_de_tsividis(kw):
    r = calc_bandgap_curvatura(**kw)
    ic, is0, t0, eg, xti, a, tmin, tmax = parametros(kw)
    ts = [tmin + (tmax - tmin) * i / 40 for i in range(41)]
    dv = [-(xti - a) * KQ * (T * mp.log(T / t0) - (T - t0)) for T in ts]
    exc = (max(dv) - min(dv)) * 1000
    # Tsividis desprecia el «+1» de Shockley: diferencia del orden de δ·V_T (≈ 1e-4 relativo aquí)
    delta = m(r.valor["delta_Is_Ic"])
    assert abs(m(r.valor["excursion_sin_mV"]) - exc) <= 40 * delta * KQ * tmax * 1000
    assert m(r.valor["mejora"]) > 1000


def test_metamorfica_el_resto_escala_con_is_sobre_ic():
    a = calc_bandgap_curvatura(is0="1e-15 A")
    b = calc_bandgap_curvatura(is0="1e-17 A")
    ratio = m(a.valor["excursion_con_mV"]) / m(b.valor["excursion_con_mV"])
    assert 50 < ratio < 200, ratio
    assert abs(m(a.valor["excursion_sin_mV"]) / m(b.valor["excursion_sin_mV"]) - 1) < mp.mpf("1e-3")


@pytest.mark.parametrize("kw", [dict(alfa="0"), dict(alfa="-1"), dict(ic="1e-16 A"), dict(xti="-1"),
                                dict(t_min="125", t_max="-40"), dict(t_min="-300"), dict(eg="0"),
                                dict(t0="0")])
def test_entradas_invalidas(kw):
    with pytest.raises(EntradaInvalida):
        calc_bandgap_curvatura(**kw)


@pytest.mark.perf
def test_la_peor_entrada_baja_de_50_ms():
    """F13 (§19.3): la entrada más lenta de las pruebas, xti=3.5 y α=2, por debajo de 50 ms.

    Sin la memoria de I_s y V_BE por temperatura, el 2026-12-02 tardaba 51,5 ms en el equipo de
    referencia; con ella, 10,2-11,4 ms según la pasada. Se toma el mejor de 3.
    """
    kw = {"xti": "3.5", "alfa": "2"}
    mejor = float("inf")
    for _ in range(3):
        t0 = time.perf_counter()
        calc_bandgap_curvatura(**kw)
        mejor = min(mejor, time.perf_counter() - t0)
    assert mejor < 0.050, mejor
