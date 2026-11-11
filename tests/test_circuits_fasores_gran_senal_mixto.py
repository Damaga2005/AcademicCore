# SPDX-License-Identifier: MIT
"""L2 (2026-11-10, decimonovena tanda): gran señal con diodos a tramos **junto a**
Shockley o transistores, sin almacenadores (antes: «no se mezclan»).

En cada instante se prueban todos los estados de los diodos a tramos; cada uno se
resuelve con el Newton de CI-9 y vale si cumple sus holguras.

Oráculos (nada del motor):

* D1 a tramos (Vγ = 0,7 V) en serie con un Shockley D2 ∥ R2: forma cerrada con la
  W de Lambert e integrales con `mpmath.quad`;
* un MOSFET en fuente común con un recortador a tramos en la salida: la ley
  cuadrática a mano y el recorte.

No prueba: BJT o JFET en la mezcla (mismo camino, sin oráculo aquí), Zener a
tramos en la mezcla, más de dos diodos a tramos (el coste es 2^N Newton por
muestra). **Con almacenadores** (vigésima tanda): un caso, el de abajo, contra
scipy; sin oráculo con transistores, con L, con más de un almacenador o con más
de un diodo a tramos.
"""

from __future__ import annotations

from decimal import Decimal as D
from fractions import Fraction as F

import mpmath as mp
import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import fasores_gran_senal as G
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.tramos import ModeloDiodo
from academic_core.domain.circuits.units import Quantity, Unit
from academic_core.domain.circuits.units import parse_quantity as q

KP_DIM, LAM_DIM, DIMLESS = (-2, -4, 6, 3, 0, 0, 0), (-1, -2, 3, 1, 0, 0, 0), (0,) * 7

SH = {"Is": q("1e-14 A"), "n": q("1"), "Vt": q("0.0258649 V")}
VG = ModeloDiodo("D1", "VGAMMA", F(7, 10))


@pytest.fixture(autouse=True)
def _dps():
    previa = mp.mp.dps
    mp.mp.dps = 30
    yield
    mp.mp.dps = previa


def _seno(va, f="50"):
    return {"wave": {"type": "sine", "vo": q("0 V"), "va": q(f"{va} V"), "freq": D(f),
                     "td": D(0)}}


def _serie(con_c=False):
    """V1 (5 V, 50 Hz) → R1 = 1 kΩ → D1 (a tramos) → b; D2 (Shockley) ∥ R2 = 10 kΩ a masa."""
    c = Circuit("mix")
    c.add(Component("V1", "V", q("0 V"), {"+": "s", "-": "0"}, _seno(5)))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "s", "2": "a"}))
    c.add(Component("D1", "D", None, {"A": "a", "K": "b"}))
    c.add(Component("D2", "D", None, {"A": "b", "K": "0"}, SH))
    c.add(Component("R2", "R", q("10 kohm"), {"1": "b", "2": "0"}))
    if con_c:
        c.add(Component("C1", "C", q("1 uF"), {"1": "b", "2": "0"}))
    return c


def _vb(t):
    """(V − v)/R1 = Is·(e^{v/nVt} − 1) + v/R2 con V = vs − 0,7 > 0; si no, D1 no conduce.
    Con G = 1/R1 + 1/R2 y k = (V/R1 + Is)/G:  v = k − nVt·W(Is/(G·nVt)·e^{k/nVt})."""
    Is, nvt = mp.mpf("1e-14"), mp.mpf("0.0258649")
    V = 5 * mp.sin(2 * mp.pi * 50 * t) - mp.mpf("0.7")
    if V <= 0:
        return mp.mpf(0)
    g = mp.mpf(1) / 1000 + mp.mpf(1) / 10000
    k = (V / 1000 + Is) / g
    return k - nvt * mp.lambertw(Is / (g * nvt) * mp.exp(k / nvt)).real


@pytest.fixture(scope="module")
def serie():
    return G.solve_gran_senal(_serie(), {"D1": VG}, "b", 5)


def test_la_mezcla_ya_no_se_rehusa_y_dice_como(serie):
    assert serie.metodo == "muestreo"
    assert "diodos a tramos junto a Shockley" in serie.detalle
    assert serie.exacto is False


def test_media_eficaz_y_armonicos_contra_lambert_w(serie):
    per = mp.mpf(1) / 50
    t1 = mp.asin(mp.mpf("0.7") / 5) / (2 * mp.pi * 50)
    trozos = [t1, per / 8, per / 4, 3 * per / 8, per / 2 - t1]
    media = mp.quad(_vb, trozos) / per
    eficaz = mp.sqrt(mp.quad(lambda t: _vb(t) ** 2, trozos) / per)
    assert abs(mp.mpf(str(serie.media)) - media) < mp.mpf("1e-9")
    assert abs(mp.mpf(str(serie.eficaz)) - eficaz) < mp.mpf("1e-9")
    w = 2 * mp.pi * 50
    for arm in serie.armonicos:
        a = 2 / per * mp.quad(lambda t: _vb(t) * mp.cos(arm.k * w * t), trozos)
        b = 2 / per * mp.quad(lambda t: _vb(t) * mp.sin(arm.k * w * t), trozos)
        assert abs(mp.mpf(str(arm.a)) - a) < mp.mpf("1e-9"), arm.k
        assert abs(mp.mpf(str(arm.b)) - b) < mp.mpf("1e-9"), arm.k


def test_la_onda_en_el_tiempo(serie):
    for t in ("0.001", "0.004", "0.005", "0.0095", "0.012", "0.019"):
        assert abs(mp.mpf(str(serie.evalua(D(t)))) - _vb(mp.mpf(t))) < mp.mpf("1e-9"), t
    # medio periodo sin conducir: exactamente 0 por el estado OFF
    assert abs(serie.evalua(D("0.015"))) < D("1e-12")


def test_el_estado_a_tramos_importa():
    """Con Vγ = 0 (ideal) la conducción empieza antes: la media sube. Y contra la
    misma forma cerrada con V = vs."""
    r = G.solve_gran_senal(_serie(), {"D1": ModeloDiodo("D1", "IDEAL", F(0))}, "b", 1)
    r07 = G.solve_gran_senal(_serie(), {"D1": VG}, "b", 1)
    assert r.media > r07.media + D("0.01")


# --------------------------------------------------------------------------- #
# MOSFET (ley cuadrática) con un recortador a tramos en el drenador
# --------------------------------------------------------------------------- #
#
# VDD = 10 V → RD = 1 kΩ → d; M1 (Kp = 2 mA/V², Vt = 1 V, λ = 0) con la puerta en
# v_g = 2 + 1·sin(ωt) y la fuente a masa; D1 a tramos (Vγ = 0,7 V) de d a una
# fuente de 6 V: recorta v_d a 6,7 V. Sin recorte v_d = 10 − RD·(Kp/2)·(v_g − 1)²
# (saturación mientras v_d ≥ v_g − 1: aquí v_d ≥ 6 ≥ 2).

def _mos():
    c = Circuit("mos")
    c.add(Component("V2", "V", q("10 V"), {"+": "vdd", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "vdd", "2": "d"}))
    c.add(Component("V3", "V", q("2 V"), {"+": "g", "-": "0"},
                    {"wave": {"type": "sine", "vo": q("2 V"), "va": q("1 V"), "freq": D(50),
                              "td": D(0)}}))
    c.add(Component("M1", "M", None, {"D": "d", "G": "g", "S": "0", "B": "0"}, {
        "polarity": "NMOS", "Kp": Quantity(D("0.002"), Unit("A/V2", "A", "", KP_DIM, D(1))),
        "Vto": q("1 V"), "Lambda": Quantity(D(0), Unit("1/V", "V", "", LAM_DIM, D(1))),
        "Phi": q("0.6 V"), "Gamma": Quantity(D(0), Unit("1", "1", "", DIMLESS, D(1)))}))
    c.add(Component("D1", "D", None, {"A": "d", "K": "k"}))
    c.add(Component("V4", "V", q("6 V"), {"+": "k", "-": "0"}))
    return c


def _vd(t):
    vg = 2 + mp.sin(2 * mp.pi * 50 * t)
    libre = 10 - 1000 * mp.mpf("0.001") * (vg - 1) ** 2
    return min(libre, mp.mpf("6.7"))


def test_mosfet_con_recortador_a_tramos_contra_la_ley_cuadratica():
    try:
        r = G.solve_gran_senal(_mos(), {"D1": VG}, "d", 3)
    except EntradaInvalida as exc:  # pragma: no cover - parámetros del modelo
        pytest.fail(f"el motor rehúsa la mezcla con MOSFET: {exc}")
    per = mp.mpf(1) / 50
    # sin recorte solo mientras (v_g − 1)² > 3,3: sin(ωt) > √3,3 − 1 ≈ 0,817, entre
    # ta y tb del primer semiperiodo; el resto del periodo, recortado en 6,7 V
    x = mp.sqrt(mp.mpf("3.3")) - 1
    ta = mp.asin(x) / (2 * mp.pi * 50)
    tb = (mp.pi - mp.asin(x)) / (2 * mp.pi * 50)
    trozos = [0, ta, per / 4, tb, per / 2, per]
    media = mp.quad(_vd, trozos) / per
    eficaz = mp.sqrt(mp.quad(lambda t: _vd(t) ** 2, trozos) / per)
    assert abs(mp.mpf(str(r.media)) - media) < mp.mpf("1e-8")
    assert abs(mp.mpf(str(r.eficaz)) - eficaz) < mp.mpf("1e-8")
    for t in ("0.002", "0.005", "0.012", "0.015", "0.018"):
        assert abs(mp.mpf(str(r.evalua(D(t)))) - _vd(mp.mpf(t))) < mp.mpf("1e-8"), t
    # el recorte actúa de verdad: sin él el pico sería 10 V
    assert abs(mp.mpf(str(r.evalua(D("0.015")))) - mp.mpf("6.7")) < mp.mpf("1e-8")


# --------------------------------------------------------------------------- #
# Rechazos
# --------------------------------------------------------------------------- #

# --------------------------------------------------------------------------- #
# Con almacenadores (vigésima tanda, 2026-11-10): antes se rehusaba
# --------------------------------------------------------------------------- #
#
# V1 (5 V, 50 Hz) → R1 = 100 Ω → D1 a tramos (Vγ = 0,7 V) → o; en o, C1 = 10 µF,
# R2 = 1 kΩ y D2 de Shockley a masa (un limitador). La EDO, con una sola variable:
#   C·v' = max(0, (v_s − 0,7 − v)/R1) − v/R2 − Is·(e^{v/nVt} − 1)

def _con_c():
    c = Circuit("mezcla con C")
    c.add(Component("V1", "V", q("0 V"), {"+": "s", "-": "0"}, _seno(5)))
    c.add(Component("R1", "R", q("100 ohm"), {"1": "s", "2": "a"}))
    c.add(Component("D1", "D", None, {"A": "a", "K": "o"}))
    c.add(Component("C1", "C", q("10 uF"), {"1": "o", "2": "0"}))
    c.add(Component("R2", "R", q("1 kohm"), {"1": "o", "2": "0"}))
    c.add(Component("D2", "D", None, {"A": "o", "K": "0"}, SH))
    return c


def _con_c_scipy():
    import numpy as np
    from scipy.integrate import solve_ivp
    from scipy.optimize import brentq
    Is, nvt, R1, R2, C, f = 1e-14, 0.0258649, 100.0, 1e3, 10e-6, 50.0
    T = 1 / f

    def rhs(t, v):
        vs = 5 * np.sin(2 * np.pi * f * t)
        return [(max(0.0, (vs - 0.7 - v[0]) / R1) - v[0] / R2 - Is * np.expm1(v[0] / nvt)) / C]

    def periodo(v0, dense=False):
        return solve_ivp(rhs, (0, T), [v0], method="Radau", rtol=1e-11, atol=1e-13,
                         dense_output=dense, max_step=T / 2000)
    v0 = brentq(lambda x: periodo(x).y[0, -1] - x, 0.0, 1.0, xtol=1e-13)
    sol = periodo(v0, dense=True)
    ts = np.linspace(0, T, 400001)
    vv = sol.sol(ts)[0]
    w = 2 * np.pi * f
    media = np.trapezoid(vv, ts) / T
    eficaz = np.sqrt(np.trapezoid(vv ** 2, ts) / T)
    arm = [(2 * np.trapezoid(vv * np.cos(k * w * ts), ts) / T,
            2 * np.trapezoid(vv * np.sin(k * w * ts), ts) / T) for k in range(1, 4)]
    return media, eficaz, arm, sol


@pytest.fixture(scope="module")
def con_c():
    return G.solve_gran_senal(_con_c(), {"D1": VG}, "C1", 3)


def test_con_almacenadores_el_tiro_mixto_contra_scipy(con_c):
    """Otro integrador (Radau), otro tiro (`brentq`) y la EDO escrita a mano."""
    media, eficaz, arm, sol = _con_c_scipy()
    r = con_c
    assert r.metodo == "tiro" and not r.exacto and r.error_estimado < G.TOL_TIRO
    assert "diodos a tramos junto a Shockley" in r.detalle and "2 cambio(s)" in r.detalle
    err = max([abs(float(r.media) - media), abs(float(r.eficaz) - eficaz)]
              + [abs(float(h.a) - a) for h, (a, _b) in zip(r.armonicos, arm)]
              + [abs(float(h.b) - b) for h, (_a, b) in zip(r.armonicos, arm)]) / eficaz
    # medido 2·10⁻⁵; la estimación del motor (400 contra 800 pasos) lo tiene que cubrir
    assert err < 6e-5, err
    assert err < float(r.error_estimado), (err, r.error_estimado)
    for t in ("0.002", "0.005", "0.012", "0.018"):
        assert abs(float(r.evalua(F(t))) - float(sol.sol(float(t))[0])) < 2e-4, t


def test_con_almacenadores_el_diodo_a_tramos_importa(con_c):
    """Sin el umbral de 0,7 V de D1 (ideal) llega más carga: la media sube."""
    ideal = G.solve_gran_senal(_con_c(), {"D1": ModeloDiodo("D1", "IDEAL", F(0))}, "C1", 1)
    assert ideal.media > con_c.media + D("0.005")


def test_con_almacenadores_rechazos(monkeypatch):
    # ni un cambio de estado admitido por paso: el primero ya se rehúsa
    monkeypatch.setattr(G, "CAMBIOS_POR_PASO", 0)
    with pytest.raises(EntradaInvalida, match="cambios de estado de los diodos a tramos"):
        G.solve_gran_senal(_con_c(), {"D1": VG}, "C1", 1)
    monkeypatch.setattr(G, "CAMBIOS_POR_PASO", 12)
    # ningún estado inicial consistente (inyectado)
    monkeypatch.setattr(G, "TOL_MIXTO_T_V", D("-1"))
    monkeypatch.setattr(G, "TOL_MIXTO_T_I", D("-1"))
    with pytest.raises(EntradaInvalida, match="ningún estado de los diodos a tramos"):
        G.solve_gran_senal(_con_c(), {"D1": VG}, "C1", 1)


def test_el_sensor_de_corriente_esta_calibrado():
    G._SENSOR.clear()
    assert G._signo_sensor() in (1, -1)
    assert G._SENSOR["s"] == G._signo_sensor()


def test_un_shockley_sin_parametros_en_la_mezcla():
    c = Circuit("malo")
    for comp in _serie().components:
        if comp.ref == "D2":
            c.add(Component("D2", "D", None, dict(comp.pins)))
        else:
            c.add(comp)
    with pytest.raises(EntradaInvalida, match="diodos sin modelo"):
        G.solve_gran_senal(c, {"D1": VG}, "b", 3)


def test_ningun_estado_consistente_se_dice(monkeypatch):
    """Inyectado: si ningún estado a tramos pasara sus holguras, se rehúsa."""
    monkeypatch.setattr(G, "TOL_MIXTO", D("-1"))      # ninguna holgura se cumple
    with pytest.raises(EntradaInvalida, match="ningún estado de los diodos a tramos"):
        G.solve_gran_senal(_serie(), {"D1": VG}, "b", 1)
