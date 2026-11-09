# SPDX-License-Identifier: MIT
"""L14 (2026-11-09): sensibilidad de H(jω) a las tolerancias de R, C y L.

Oráculos:

* **a mano**, RC paso bajo H = 1/(1 + jωRC): S_R = S_C = −jωRC/(1 + jωRC) (exacta,
  se compara con igualdad de racionales) y el peor caso sube |H| con R y C abajo:
  |H|² = 1/(1 + (ωRC(1 − t_R)(1 − t_C))²);
* **propiedades**: con tolerancia 0 no se mueve nada; la búsqueda exhaustiva de
  las 2^n esquinas nunca queda por debajo de la de primer orden; con n = 1 son lo
  mismo;
* **Sallen-Key con Q = 5** (de `materializa`): el pico es sensible; la sensibilidad
  exacta contra la derivada numérica de mpmath (`mp.diff`) de |H| evaluada por el
  MNA del motor en x·(1 + ε) (otro camino: diferencias, no Möbius).

No cubre: op-amps reales, tolerancias de ganancias, estadística (Monte Carlo).
"""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction as F

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import bode as B
from academic_core.domain.circuits.circuits import sintesis as S
from academic_core.domain.circuits.circuits import sintesis_tolerancias as ST
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.math.rational import RationalComplex
from academic_core.domain.circuits.units import parse_quantity as q

mp = pytest.importorskip("mpmath")


def rc():
    c = Circuit("rc")
    c.add(Component("V1", "V", q("1 V"), {"+": "in", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "in", "2": "out"}))
    c.add(Component("C1", "C", q("1 uF"), {"1": "out", "2": "0"}))
    return c


WS = (F(100), F(1000), F(5000))


def test_rc_sensibilidad_exacta_y_peor_caso_a_mano():
    t = ST.sensibilidad_tolerancias(rc(), "out", {"R": F(1, 100), "C": F(1, 20)}, WS)
    for i, w in enumerate(WS):
        jwrc = RationalComplex(F(0), w * F(1, 1000))
        esperada = -jwrc / (RationalComplex.one() + jwrc)
        assert t.sensibilidades["R1"][i] == esperada        # igualdad exacta
        assert t.sensibilidades["C1"][i] == esperada
        with mp.workdps(50):
            x = mp.mpf(w.numerator) / w.denominator / 1000
            sube = 10 * mp.log10((1 + x ** 2) / (1 + (x * mp.mpf("0.99") * mp.mpf("0.95")) ** 2))
            baja = 10 * mp.log10((1 + x ** 2) / (1 + (x * mp.mpf("1.01") * mp.mpf("1.05")) ** 2))
            assert abs(mp.mpf(str(t.sube_db[i])) - sube) < mp.mpf("1e-40"), w
            assert abs(mp.mpf(str(t.baja_db[i])) - baja) < mp.mpf("1e-40"), w
    assert t.desvio_db > 0 and not t.exhaustivo


def test_tolerancia_cero_no_mueve_nada_y_la_ref_manda_sobre_el_tipo():
    t = ST.sensibilidad_tolerancias(rc(), "out", {"R": F(1, 10), "R1": 0}, WS)
    assert t.sensibilidades == {} and t.desvio_db == 0


def test_exhaustivo_nunca_por_debajo_del_primer_orden():
    h = B.FormaBode(F(1), (B.Esquina(F(1000), 2, False, F(5)),))
    m = S.materializa(h)
    n = S.normaliza(m, "E24", h)
    ws = ST.rejilla_de_forma(h, por_decada=4)
    tol = {"R": F(1, 100), "C": F(1, 20)}
    a = ST.sensibilidad_tolerancias(n.circuito, n.salida, tol, ws)
    b = ST.sensibilidad_tolerancias(n.circuito, n.salida, tol, ws, exhaustivo=True)
    assert b.exhaustivo and b.esquinas == 2 ** len(a.sensibilidades)
    for i in range(len(ws)):
        assert b.sube_db[i] >= a.sube_db[i] and b.baja_db[i] <= a.baja_db[i]
    # el pico de Q = 5 es sensible: más de 0,5 dB con ±1 % / ±5 %
    assert b.desvio_db > Decimal("0.5")


def test_sallen_key_sensibilidad_contra_la_derivada_numerica_de_mpmath():
    h = B.FormaBode(F(1), (B.Esquina(F(1000), 2, False, F(5)),))
    m = S.materializa(h)
    n = S.normaliza(m, "E24", h)
    w = F(1000)
    t = ST.sensibilidad_tolerancias(n.circuito, n.salida, {"R": F(1, 100), "C": F(1, 100)}, (w,))
    for ref, (s,) in t.sensibilidades.items():
        x0 = next(F(Decimal(c.value.to_base())) for c in n.circuito.components if c.ref == ref)

        def ln_mod(eps):
            # |H| por el MNA del motor en x0·(1 + eps), eps racional decimal
            e = F(mp.nstr(eps, 30))
            (hv,) = ST._h_en(n.circuito, n.salida, {ref: x0 * (1 + e)}, (w,))
            m2 = hv.squared_modulus()
            return mp.log(mp.mpf(m2.numerator) / m2.denominator) / 2
        with mp.workdps(30):
            d = mp.diff(ln_mod, 0, h=mp.mpf("1e-8"))         # ∂ln|H|/∂ln x = Re S
        assert abs(d - mp.mpf(s.re.numerator) / s.re.denominator) < mp.mpf("1e-10"), ref


def test_entradas_invalidas():
    with pytest.raises(EntradaInvalida, match="ω > 0"):
        ST.sensibilidad_tolerancias(rc(), "out", {"R": F(1, 100)}, ())
    with pytest.raises(EntradaInvalida, match=r"\[0, 1\)"):
        ST.sensibilidad_tolerancias(rc(), "out", {"R": F(3, 2)}, WS)
    with pytest.raises(EntradaInvalida, match="R9"):
        ST.sensibilidad_tolerancias(rc(), "out", {"R9": F(1, 100)}, WS)
    with pytest.raises(EntradaInvalida, match="decimal finito"):
        ST.sensibilidad_tolerancias(rc(), "out", {"R": F(1, 3)}, WS)


def test_normaliza_respeta_la_unidad_del_componente():
    """Defecto corregido de paso: `normaliza` ponía el valor en base con la unidad
    original (1,2 kΩ salía 1,2 MΩ si el Materializado venía en kΩ)."""
    from academic_core.domain.circuits.circuits import laplace_circuito as LC
    c = Circuit("k")
    c.add(Component("V1", "V", q("1 V"), {"+": "in", "-": "0"}))
    c.add(Component("R1", "R", q("1.23 kohm"), {"1": "in", "2": "out"}))
    c.add(Component("C1", "C", q("1 uF"), {"1": "out", "2": "0"}))
    n = S.normaliza(S.Materializado(c, "in", "out"), "E24")
    r = next(x for x in n.circuito.components if x.ref == "R1")
    assert F(Decimal(r.value.to_base())) == 1200
    assert n.h == LC.tension_en_s(_rc_con(1200), "out", escalon=False)


def _rc_con(r):
    c = Circuit("rc")
    c.add(Component("V1", "V", q("1 V"), {"+": "in", "-": "0"}))
    c.add(Component("R1", "R", q(f"{r} ohm"), {"1": "in", "2": "out"}))
    c.add(Component("C1", "C", q("1 uF"), {"1": "out", "2": "0"}))
    return c


def test_si_h_no_fuera_de_mobius_se_rehusa(monkeypatch):
    """El control (2 evaluaciones fuera del ajuste) falla cerrado: se inyecta una H
    que no es de Möbius en R1 (con el MNA real no puede pasar: rango 1)."""
    from academic_core.domain.circuits.circuits.invariantes import InvarianteRota
    real = ST._h_en

    def falsa(circuito, salida, valores, ws):
        hs = real(circuito, salida, valores, ws)
        if valores and next(iter(valores.values())) == F(1000) * (1 - F(1, 200)):
            return tuple(h * RationalComplex(F(1001, 1000), F(0)) for h in hs)
        return hs
    monkeypatch.setattr(ST, "_h_en", falsa)
    with pytest.raises(InvarianteRota, match="control"):
        ST.sensibilidad_tolerancias(rc(), "out", {"R1": F(1, 100)}, WS)


# --- Monte Carlo (2026-11-09, cuarta tanda) -------------------------------------
# Oráculo: en el RC, ΔdB = 10·log10((1 + x²)/(1 + x²u²)) con x = ωRC y
# u = (1 + a)(1 + b), a ~ U[−t_R, t_R], b ~ U[−t_C, t_C] independientes; ΔdB es
# decreciente en u, así que P(ΔdB ≤ d) = P(u ≥ u_d) = ∫ P(b ≥ u_d/(1 + a) − 1) da/(2t_R)
# (mp.quad). Se compara la CDF empírica con la verdadera dentro de la banda que el
# propio resultado declara (ε) más la discretización de la rejilla (2/(2·10⁶ + 1)).

def _p_db_menor(d, x, tr, tc):
    with mp.workdps(30):
        ud2 = ((1 + x ** 2) / mp.power(10, d / 10) - 1) / x ** 2
        if ud2 <= 0:
            return mp.mpf(1)
        ud = mp.sqrt(ud2)

        def pb(a):
            lim = ud / (1 + a) - 1
            return min(mp.mpf(1), max(mp.mpf(0), (tc - lim) / (2 * tc)))
        return mp.quad(pb, [-tr, tr]) / (2 * tr)


def test_monte_carlo_rc_contra_la_cdf_exacta():
    tol = {"R": F(1, 20), "C": F(1, 10)}
    ws = (F(1000), F(5000))
    mc = ST.monte_carlo_tolerancias(rc(), "out", tol, ws, n=1500, semilla=7, alfa=F(1, 10 ** 6))
    assert mc.n == 1500 and len(mc.muestras_db) == 2
    eps = mp.mpf(str(mc.epsilon))
    with mp.workdps(50):
        assert abs(mp.mpf(str(mc.epsilon)) - mp.sqrt(mp.log(2 * 10 ** 6) / 3000)) < mp.mpf("1e-40")
    peor = mp.mpf(0)
    for i, w in enumerate(ws):
        x = mp.mpf(w.numerator) / w.denominator / 1000
        for p in (F(1, 10), F(1, 4), F(1, 2), F(3, 4), F(9, 10)):
            d = mc.cuantil(i, p)
            for dd in (d, d - Decimal("1e-3"), d + Decimal("1e-3")):
                real = _p_db_menor(mp.mpf(str(dd)), x, mp.mpf("0.05"), mp.mpf("0.1"))
                emp = mp.mpf(mc.cdf(i, dd).numerator) / mc.cdf(i, dd).denominator
                peor = max(peor, abs(emp - real))
                assert abs(emp - real) <= eps + mp.mpf(2) / (2 * 10 ** 6 + 1), (w, dd, emp, real)
    # el error medido queda muy por debajo de la banda (que es para α = 10⁻⁶)
    assert peor < eps / 2
    # rendimiento a ±0,5 dB en las dos ω: el intervalo contiene la probabilidad exacta
    # (ΔdB decreciente en u: |ΔdB| ≤ m en las dos ω ⇔ u en un intervalo, de la ω más alta)
    p, lo, hi = mc.rendimiento(Decimal("0.5"))
    assert lo <= p <= hi and hi - lo <= 2 * F(mc.epsilon) + F(1, 10 ** 40)


def test_monte_carlo_reproducible_y_dentro_de_las_esquinas_en_el_rc():
    tol = {"R": F(1, 20), "C": F(1, 10)}
    a = ST.monte_carlo_tolerancias(rc(), "out", tol, WS, n=200, semilla=3)
    b = ST.monte_carlo_tolerancias(rc(), "out", tol, WS, n=200, semilla=3)
    c = ST.monte_carlo_tolerancias(rc(), "out", tol, WS, n=200, semilla=4)
    assert a.muestras_db == b.muestras_db and a.muestras_db != c.muestras_db
    # en el RC ΔdB es monótono en RC: las esquinas (exhaustivo) acotan toda muestra
    t = ST.sensibilidad_tolerancias(rc(), "out", tol, WS, exhaustivo=True)
    for i in range(len(WS)):
        assert t.baja_db[i] <= min(a.muestras_db[i]) and max(a.muestras_db[i]) <= t.sube_db[i]
    assert any("no una cota" in n for n in a.comprobaciones)


def test_monte_carlo_entradas():
    tol = {"R": F(1, 20)}
    with pytest.raises(EntradaInvalida, match="n entero"):
        ST.monte_carlo_tolerancias(rc(), "out", tol, WS, n=0, semilla=1)
    with pytest.raises(EntradaInvalida, match="semilla"):
        ST.monte_carlo_tolerancias(rc(), "out", tol, WS, n=5, semilla=None)
    with pytest.raises(EntradaInvalida, match="α"):
        ST.monte_carlo_tolerancias(rc(), "out", tol, WS, n=5, semilla=1, alfa=F(1))


def test_monte_carlo_conteos_exactos_a_mano():
    """cdf, cuantil y rendimiento sobre muestras escritas a mano (definiciones)."""
    mc = ST.MonteCarlo((F(1), F(2)), 4, 0, F(1, 100), Decimal("0.1"),
                       ((Decimal(1), Decimal(2), Decimal(2), Decimal(3)),
                        (Decimal(0), Decimal(5), Decimal(0), Decimal(0))))
    assert mc.cdf(0, 2) == F(3, 4) and mc.cdf(0, Decimal("0.5")) == 0 and mc.cdf(0, 3) == 1
    assert mc.cuantil(0, F(1, 4)) == 1 and mc.cuantil(0, F(1, 2)) == 2 and mc.cuantil(0, 1) == 3
    assert mc.cuantil(0, F(3, 10)) == 2
    # |ΔdB| ≤ 3 en las dos ω: muestras 0, 2 y 3 (la 1 tiene 5 en la segunda)
    assert mc.rendimiento(3) == (F(3, 4), F(3, 4) - F(1, 10), F(3, 4) + F(1, 10))
    assert mc.rendimiento(10)[0] == 1 and mc.rendimiento(10)[2] == 1


# --- quinta tanda (2026-11-09): Monte Carlo con normal truncada --------------
# Oráculo: P(ΔdB ≤ d) = ∫ f_R(a)·P(c ≥ lim(a)) da con f_R la densidad de la normal
# truncada a ±t (σ = t/3) y P la CDF de la misma, por mp.quad (independiente del
# muestreo y del MNA).

def _p_db_menor_normal(d, x, tr, tc):
    with mp.workdps(30):
        ud2 = ((1 + x ** 2) / mp.power(10, d / 10) - 1) / x ** 2
        if ud2 <= 0:
            return mp.mpf(1)
        ud = mp.sqrt(ud2)
        z3 = mp.ncdf(3) - mp.ncdf(-3)

        def dens(a, t):
            s = t / 3
            return mp.npdf(a / s) / s / z3

        def cola(c, t):                        # P(u_C ≥ c), u_C en [−t, t]
            if c <= -t:
                return mp.mpf(1)
            if c >= t:
                return mp.mpf(0)
            return (mp.ncdf(3) - mp.ncdf(c / (t / 3))) / z3
        return mp.quad(lambda a: dens(a, tr) * cola(ud / (1 + a) - 1, tc), [-tr, 0, tr])


def test_monte_carlo_normal_contra_la_cdf_exacta():
    tol = {"R": F(1, 20), "C": F(1, 10)}
    ws = (F(1000), F(5000))
    mc = ST.monte_carlo_tolerancias(rc(), "out", tol, ws, n=1500, semilla=11,
                                    alfa=F(1, 10 ** 6), distribucion="normal")
    eps = mp.mpf(str(mc.epsilon))
    peor = mp.mpf(0)
    for i, w in enumerate(ws):
        x = mp.mpf(w.numerator) / w.denominator / 1000
        for p in (F(1, 10), F(1, 4), F(1, 2), F(3, 4), F(9, 10)):
            d = mc.cuantil(i, p)
            for dd in (d, d - Decimal("1e-3"), d + Decimal("1e-3")):
                real = _p_db_menor_normal(mp.mpf(str(dd)), x, mp.mpf("0.05"), mp.mpf("0.1"))
                emp = mp.mpf(mc.cdf(i, dd).numerator) / mc.cdf(i, dd).denominator
                peor = max(peor, abs(emp - real))
                # banda + redondeo a la rejilla (medio paso de 10⁻⁶·t: densidad ≤ 1/(σ·√(2π)))
                assert abs(emp - real) <= eps + mp.mpf("1e-5"), (w, dd, emp, real)
    assert peor < eps / 2
    assert any("normales truncadas" in n for n in mc.comprobaciones)
    # discrimina: la CDF de la normal está lejos de la uniforme en las colas
    uni = _p_db_menor(mp.mpf(str(mc.cuantil(0, F(1, 10)))), mp.mpf(1), mp.mpf("0.05"),
                      mp.mpf("0.1"))
    assert abs(uni - mp.mpf("0.1")) > 2 * eps


def test_monte_carlo_normal_mas_concentrada_y_entradas():
    tol = {"R": F(1, 20), "C": F(1, 10)}
    u = ST.monte_carlo_tolerancias(rc(), "out", tol, WS, n=400, semilla=5)
    g = ST.monte_carlo_tolerancias(rc(), "out", tol, WS, n=400, semilla=5, distribucion="normal")
    t = ST.sensibilidad_tolerancias(rc(), "out", tol, WS, exhaustivo=True)
    for i in range(len(WS)):
        # truncada a ±t: dentro de las esquinas; y más estrecha que la uniforme
        assert t.baja_db[i] <= min(g.muestras_db[i]) and max(g.muestras_db[i]) <= t.sube_db[i]
        rango = lambda m: max(m.muestras_db[i]) - min(m.muestras_db[i])   # noqa: E731
        assert rango(g) < rango(u)
    with pytest.raises(EntradaInvalida, match="distribución"):
        ST.monte_carlo_tolerancias(rc(), "out", tol, WS, n=5, semilla=1, distribucion="beta")


def test_monte_carlo_normal_truncada_en_tres_sigma():
    """Con n = 3000 y solo R con tolerancia: ninguna muestra pasa de ±t (truncada) y
    alguna pasa de ±0,7·t (= 2,1σ; P(Z > 2,1) ≈ 1,8 % por cola, la probabilidad
    de que ninguna de 3000 lo haga en una cola es < 10⁻²³; truncar a ±2σ no pasaría).
    ΔdB es monótono en R: se compara con el ΔdB exacto en R·(1 ± t) y R·(1 ± 0,7·t)."""
    t = F(1, 20)
    w = (F(1000),)
    mc = ST.monte_carlo_tolerancias(rc(), "out", {"R": t}, w, n=3000, semilla=2,
                                    distribucion="normal")
    r0 = next(F(Decimal(c.value.to_base())) for c in rc().components if c.ref == "R1")
    (h0,) = ST._h_en(rc(), "out", {}, w)

    def db(f):
        (h,) = ST._h_en(rc(), "out", {"R1": r0 * (1 + f)}, w)
        return ST._db(h) - ST._db(h0)
    m = mc.muestras_db[0]
    assert db(t) <= min(m) and max(m) <= db(-t)
    assert min(m) < db(7 * t / 10) and max(m) > db(-7 * t / 10)     # 2,1σ
