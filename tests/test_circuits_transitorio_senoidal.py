# SPDX-License-Identifier: MIT
"""Transitorio de primer orden con fuente senoidal (`transitorio_senoidal.py`).

Levanta el límite 2 de `docs/labs/CIRCUITS_FUENTES_PENDIENTES_Y_LIMITES.md`
solo dentro del alcance del módulo. Qué prueba este fichero y qué no:

* **Oráculo independiente (forma cerrada a mano, mpmath a 40 dígitos).** Para
  una fuente `vo + va·sin(2πft)` sobre un Thevenin `(Vth, Rth)` + C o L, con
  `k = ωτ`::

      C:  v(t) = vo' + A·sin(ωt − atan k) + (x0 − vo' + A·sin(atan k))·e^(−t/τ)
      L:  i(t) = vo'/R + A'·sin(ωt − atan k) + (x0 − vo'/R + A'·sin(atan k))·e^(−t/τ)

  Se calcula sin pasar por el solver AC, el Thevenin ni `solve_transient`.
* **Segundo camino interno:** el módulo contrasta cada fórmula con
  `solve_transient` (TR) antes de devolverla; aquí se comprueba además que esa
  barrera **dispara** con un fasor corrupto (mutación).
* **Casos cubiertos:** RC y RL en serie, divisor con Thevenin no trivial,
  offset `vo ≠ 0`, condición inicial nula y no nula, permanente previo,
  τ ≪ T y τ ≫ T, y las dos polaridades de la fuente de corriente.
* **Rechazos probados:** `step`/`pulse` mal formadas y `pwl` (las bien formadas se
  resuelven a trozos desde 2026-11-07), dos
  frecuencias, sin senoide, diodo, `t` float, `t < 0`.

No cubre: varias frecuencias, `td` como retardo de arranque (se trata como desfase), ondas no senoidales, orden ≥ 2,
dependientes (solo lo que acepte el Thevenin certificado), ni tiempos
mayores que los que alcanza la rejilla del gemelo numérico (la fórmula es
analítica y vale para todo t ≥ 0, pero solo se contrasta en esa ventana).
Que pasen estos casos no demuestra la corrección para cualquier red.
"""

from __future__ import annotations

from decimal import Decimal as D
from fractions import Fraction as F

import mpmath as mp
import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import transitorio_senoidal as ts
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida, con_precision
from academic_core.domain.circuits.circuits.invariantes import InvarianteRota
from academic_core.domain.circuits.circuits.transitorio import EstadoInicial
from academic_core.domain.circuits.mna.errors import UnsupportedElementError
from academic_core.domain.circuits.units import parse_quantity as q

mp.mp.dps = 40


def sine(va, f, vo="0 V", td=0):
    return {"wave": {"type": "sine", "vo": q(vo), "va": q(va),
                     "freq": D(f), "td": D(td)}}


def rc(va="2 V", f=1000, vo="0 V", r="1 kohm", c="100 nF"):
    k = Circuit("rc")
    k.add(Component("V1", "V", q("0 V"), {"+": "in", "-": "0"}, sine(va, f, vo)))
    k.add(Component("R1", "R", q(r), {"1": "in", "2": "out"}))
    k.add(Component("C1", "C", q(c), {"1": "out", "2": "0"}))
    return k


def rl(va="5 V", f=50, vo="0 V", r="10 ohm", ell="50 mH"):
    k = Circuit("rl")
    k.add(Component("V1", "V", q("0 V"), {"+": "in", "-": "0"}, sine(va, f, vo)))
    k.add(Component("R1", "R", q(r), {"1": "in", "2": "out"}))
    k.add(Component("L1", "L", q(ell), {"1": "out", "2": "0"}))
    return k


def divisor(f=2000):
    """V1 sen → R1 → nudo n; C1 ‖ R2 a tierra. Thevenin: R2/(R1+R2), R1‖R2."""
    k = Circuit("div")
    k.add(Component("V1", "V", q("0 V"), {"+": "in", "-": "0"},
                    sine("3 V", f, "1 V")))
    k.add(Component("R1", "R", q("2 kohm"), {"1": "in", "2": "n"}))
    k.add(Component("R2", "R", q("3 kohm"), {"1": "n", "2": "0"}))
    k.add(Component("C1", "C", q("50 nF"), {"1": "n", "2": "0"}))
    return k


# ---- oráculo a mano (independiente del motor) ----------------------------

def oraculo_c(vth_dc, vth_amp, rth, c, f, x0, t):
    """C tras Thevenin (Vth = vth_dc + vth_amp·sin ωt, Rth)."""
    w = 2 * mp.pi * mp.mpf(f)
    tau = mp.mpf(rth) * mp.mpf(c)
    k = w * tau
    a = mp.mpf(vth_amp) / mp.sqrt(1 + k * k)
    ph = mp.atan(k)
    t = mp.mpf(t)
    libre = (mp.mpf(x0) - mp.mpf(vth_dc) + a * mp.sin(ph)) * mp.exp(-t / tau)
    return mp.mpf(vth_dc) + a * mp.sin(w * t - ph) + libre


def oraculo_l(vth_dc, vth_amp, rth, ell, f, x0, t):
    """L tras Thevenin: i' = (v − R·i)/L."""
    w = 2 * mp.pi * mp.mpf(f)
    tau = mp.mpf(ell) / mp.mpf(rth)
    k = w * tau
    a = mp.mpf(vth_amp) / mp.sqrt(mp.mpf(rth) ** 2 + (w * mp.mpf(ell)) ** 2)
    ph = mp.atan(k)
    idc = mp.mpf(vth_dc) / mp.mpf(rth)
    t = mp.mpf(t)
    libre = (mp.mpf(x0) - idc + a * mp.sin(ph)) * mp.exp(-t / tau)
    return idc + a * mp.sin(w * t - ph) + libre


def cerca(valor: D, esperado, tol="1e-20", escala=1):
    return abs(mp.mpf(str(valor)) - esperado) <= mp.mpf(tol) * mp.mpf(escala)


TIEMPOS_RC = ["0", "0.00001", "0.0001", "0.0003", "0.00071", "0.002", "0.0095"]


# ---- 1. forma cerrada: C --------------------------------------------------

@pytest.mark.parametrize("x0", [F(0), F(1, 2), F(-3, 2)])
@pytest.mark.parametrize("vo", ["0 V", "1 V", "-2 V"])
def test_rc_serie_coincide_con_la_forma_cerrada(x0, vo):
    sol = ts.solve_transitorio_senoidal(rc(vo=vo), "C1", EstadoInicial("valor", x0))
    vdc = mp.mpf(vo.split()[0])
    for t in TIEMPOS_RC:
        esperado = oraculo_c(vdc, 2, 1000, "100e-9", 1000, mp.mpf(x0.numerator) / x0.denominator, t)
        assert cerca(sol.evalua(D(t)), esperado), (vo, x0, t)


def test_condicion_inicial_se_respeta_en_t0():
    sol = ts.solve_transitorio_senoidal(rc(), "C1", EstadoInicial("valor", F(7, 4)))
    assert cerca(sol.evalua(D(0)), mp.mpf("1.75"))


# ---- 2. forma cerrada: L --------------------------------------------------

@pytest.mark.parametrize("x0", [F(0), F(1, 10), F(-1, 5)])
@pytest.mark.parametrize("vo", ["0 V", "2 V"])
def test_rl_serie_coincide_con_la_forma_cerrada(x0, vo):
    sol = ts.solve_transitorio_senoidal(rl(vo=vo), "L1", EstadoInicial("valor", x0))
    vdc = mp.mpf(vo.split()[0])
    for t in ["0", "0.0005", "0.002", "0.004", "0.011", "0.03"]:
        esperado = oraculo_l(vdc, 5, 10, "0.05", 50, mp.mpf(x0.numerator) / x0.denominator, t)
        assert cerca(sol.evalua(D(t)), esperado), (vo, x0, t)


# ---- 3. Thevenin no trivial ----------------------------------------------

def test_divisor_con_thevenin_no_trivial():
    # Vth = (1 + 3·sin ωt)·3/5 ; Rth = 2k‖3k = 1,2 kΩ ; C = 50 nF
    sol = ts.solve_transitorio_senoidal(divisor(), "C1", EstadoInicial("valor", F(1, 3)))
    assert sol.rth == F(1200) and sol.tau == F(1200) * F(50, 10**9)
    for t in ["0", "0.00002", "0.0001", "0.0004", "0.0011"]:
        esperado = oraculo_c(mp.mpf(3) / 5, mp.mpf(9) / 5, 1200, "50e-9", 2000, mp.mpf(1) / 3, t)
        assert cerca(sol.evalua(D(t)), esperado), t


# ---- 4. permanente previo --------------------------------------------------

def test_estado_inicial_permanente_previo_dc():
    previo = Circuit("previo")
    previo.add(Component("V1", "V", q("5 V"), {"+": "in", "-": "0"}))
    previo.add(Component("R1", "R", q("1 kohm"), {"1": "in", "2": "out"}))
    previo.add(Component("C1", "C", q("100 nF"), {"1": "out", "2": "0"}))
    sol = ts.solve_transitorio_senoidal(
        rc(), "C1", EstadoInicial("permanente", circuito_previo=previo))
    assert sol.x0 == F(5)
    assert cerca(sol.evalua(D("0.0003")), oraculo_c(0, 2, 1000, "100e-9", 1000, 5, "0.0003"))


def test_permanente_previo_en_otros_nudos_se_rechaza():
    previo = Circuit("previo")
    previo.add(Component("V1", "V", q("5 V"), {"+": "a", "-": "0"}))
    previo.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "b"}))
    previo.add(Component("C1", "C", q("100 nF"), {"1": "b", "2": "0"}))
    with pytest.raises(EntradaInvalida):
        ts.solve_transitorio_senoidal(
            rc(), "C1", EstadoInicial("permanente", circuito_previo=previo))


# ---- 5. dos escalas (τ ≪ T y τ ≫ T) ---------------------------------------

@pytest.mark.parametrize("r,c,f", [("100 ohm", "10 nF", 1000),   # τ = 1 µs ≪ T = 1 ms
                                   ("100 kohm", "1 uF", 1000)])  # τ = 0,1 s ≫ T
def test_escalas_extremas_de_tau(r, c, f):
    sol = ts.solve_transitorio_senoidal(rc(r=r, c=c, f=f), "C1", EstadoInicial("valor", F(1, 2)))
    rr = mp.mpf(str(q(r).to_base()))
    cc = mp.mpf(str(q(c).to_base()))
    for t in ["0", "0.0002", "0.0007", "0.0019"]:
        assert cerca(sol.evalua(D(t)), oraculo_c(0, 2, rr, cc, f, mp.mpf(1) / 2, t)), t


# ---- 6. estructura de la respuesta ----------------------------------------

def test_permanente_mas_libre_suman_la_respuesta():
    sol = ts.solve_transitorio_senoidal(rc(), "C1", EstadoInicial("valor", F(1)))
    t = D("0.0004")
    with con_precision():  # mismos 50 dígitos que el módulo
        libre = (D(sol.x0.numerator) / D(sol.x0.denominator) - sol.x_ss0) * (-t / (D(sol.tau.numerator) / D(sol.tau.denominator))).exp()
        diff = abs(sol.evalua(t) - (sol.permanente(t) + libre))
    assert diff < D("1e-40")


def test_el_transitorio_decae_y_queda_el_permanente():
    sol = ts.solve_transitorio_senoidal(rc(), "C1", EstadoInicial("valor", F(4)))
    t = D("0.01")  # 100 τ
    assert abs(sol.evalua(t) - sol.permanente(t)) < D("1e-30")


def test_sinuoide_pura_arranca_sin_offset_con_x0_igual_al_permanente_en_cero():
    # Si x(0+) = x_ss(0) no hay término libre: la respuesta ES el permanente
    base = ts.solve_transitorio_senoidal(rc(), "C1", EstadoInicial("valor", F(0)))
    x_ss0 = base.x_ss0
    num, den = x_ss0.as_integer_ratio()
    sol = ts.solve_transitorio_senoidal(rc(), "C1", EstadoInicial("valor", F(num, den)),
                                        verifica=False)
    # x0 en Fraction desde el Decimal binario ⇒ residuo ≲ 1e-28
    assert abs(sol.evalua(D("0.0003")) - sol.permanente(D("0.0003"))) < D("1e-25")


# ---- 7. rechazos en voz alta ------------------------------------------------

def test_dos_almacenadores_van_al_camino_general():
    # 2026-11-07: antes se rehusaba; ahora va a transitorio_general, que pide la
    # condición de cada almacenador. C2 en paralelo con la fuente queda fijado por
    # ella y no cambia v_C1: la misma respuesta que sin C2 (tres constantes)
    k = rc()
    k.add(Component("C2", "C", q("1 nF"), {"1": "in", "2": "0"}))
    with pytest.raises(EntradaInvalida, match="sola no basta"):
        ts.solve_transitorio_senoidal(k, "C1", EstadoInicial("valor", F(0)))
    gen = ts.solve_transitorio_senoidal(
        k, "C1", EstadoInicial("valores", valores={"C1": F(0), "C2": F(0)}))
    tres = ts.solve_transitorio_senoidal(rc(), "C1", EstadoInicial("valor", F(0)))
    assert gen.almacenadores == 2
    for t in (F(1, 10000), F(1, 1000), F(3, 1000)):
        assert cerca(gen.evalua(t), mp.mpf(str(tres.evalua(t))), tol="1e-25", escala=2), t


@pytest.mark.parametrize("onda", [
    # 2026-11-07: step y pulse bien formadas se resuelven a trozos
    # (test_circuits_ci2_transitorio_ondas); aquí, mal formadas y PWL
    {"type": "step", "v1": q("0 V"), "v2": q("1 V")},
    {"type": "pwl", "puntos": ()},
    {"type": "pulse", "v1": q("0 V"), "v2": q("1 V"), "td": D(0), "tr": D(0),
     "tf": D(0), "pw": D(1), "per": D(0)},
])
def test_rechaza_ondas_no_senoidales(onda):
    k = rc()
    k.components[0].parameters["wave"] = onda
    with pytest.raises((UnsupportedElementError, EntradaInvalida)):
        ts.solve_transitorio_senoidal(k, "C1", EstadoInicial("valor", F(0)))


def test_td_es_un_desfase_puro_y_coincide_con_la_forma_cerrada():
    # va·sin(ω(t − td)) con td = 1/4 de periodo = va·sin(ωt − π/2) = −va·cos(ωt):
    # mismo oráculo con la fuente desfasada; td no retrasa el arranque.
    k = rc()
    k.components[0].parameters["wave"]["td"] = D("0.00025")
    sol = ts.solve_transitorio_senoidal(k, "C1", EstadoInicial("valor", F(1, 2)))
    w, tau = 2 * mp.pi * 1000, mp.mpf("1e-4")
    kk = w * tau
    a = 2 / mp.sqrt(1 + kk * kk)
    ph = mp.atan(kk) + mp.pi / 2  # fase total de la salida sin(ωt − π/2 − atan k)
    for t in ["0", "0.00007", "0.0003", "0.0011"]:
        tt = mp.mpf(t)
        libre = (mp.mpf(1) / 2 + a * mp.sin(ph)) * mp.exp(-tt / tau)
        assert cerca(sol.evalua(D(t)), a * mp.sin(w * tt - ph) + libre), t


def test_dos_frecuencias_por_superposicion():
    # 2026-11-07: antes se rehusaba; ahora la suma de los dos problemas de una
    # frecuencia (tres constantes, otro motor) es la respuesta del general
    def k(v1=True, v2=True):
        c = rc() if v1 else rc(va="0 V")
        c.add(Component("V2", "V", q("0 V"), {"+": "in2", "-": "0"},
                        sine("1 V" if v2 else "0 V", 3000)))
        c.add(Component("R2", "R", q("1 kohm"), {"1": "in2", "2": "out"}))
        return c
    gen = ts.solve_transitorio_senoidal(k(), "C1", EstadoInicial("valor", F(1)))
    a = ts.solve_transitorio_senoidal(k(v2=False), "C1", EstadoInicial("valor", F(1)))
    b = ts.solve_transitorio_senoidal(k(v1=False), "C1", EstadoInicial("valor", F(0)))
    assert gen.almacenadores == 1 and gen.tramos[0].tau is None   # camino general
    for t in (F(1, 20000), F(1, 1000), F(4, 1000)):
        assert cerca(gen.evalua(t), mp.mpf(str(a.evalua(t) + b.evalua(t))),
                     tol="1e-25", escala=2), t


def test_rechaza_circuito_sin_senoide():
    k = Circuit("dc")
    k.add(Component("V1", "V", q("5 V"), {"+": "in", "-": "0"}))
    k.add(Component("R1", "R", q("1 kohm"), {"1": "in", "2": "out"}))
    k.add(Component("C1", "C", q("100 nF"), {"1": "out", "2": "0"}))
    with pytest.raises(EntradaInvalida):
        ts.solve_transitorio_senoidal(k, "C1", EstadoInicial("valor", F(0)))


def test_rechaza_diodo():
    k = rc()
    k.add(Component("D1", "D", None, {"A": "out", "K": "0"}))
    with pytest.raises((UnsupportedElementError, EntradaInvalida)):
        ts.solve_transitorio_senoidal(k, "C1", EstadoInicial("valor", F(0)))


def test_t_float_y_t_negativo_se_rechazan():
    sol = ts.solve_transitorio_senoidal(rc(), "C1", EstadoInicial("valor", F(0)))
    with pytest.raises(EntradaInvalida):
        sol.evalua(0.001)
    with pytest.raises(EntradaInvalida):
        sol.evalua(D("-0.001"))


# ---- 8. mutaciones: la barrera numérica debe disparar ------------------------

def _con_fasor(monkeypatch, f):
    orig = ts._fasor_almacenador

    def mut(*a, **kw):
        re, im = orig(*a, **kw)
        return f(re, im)
    monkeypatch.setattr(ts, "_fasor_almacenador", mut)


@pytest.mark.parametrize("nombre,mut", [
    ("fase_invertida", lambda re, im: (re, -im)),
    ("sin_por_cos", lambda re, im: (-im, re)),
    ("amplitud_x1_1", lambda re, im: (re * D("1.1"), im * D("1.1"))),
    ("signo", lambda re, im: (-re, -im)),
])
def test_un_fasor_corrupto_lo_atrapa_el_gemelo_numerico(monkeypatch, nombre, mut):
    _con_fasor(monkeypatch, mut)
    with pytest.raises(InvarianteRota):
        ts.solve_transitorio_senoidal(rc(), "C1", EstadoInicial("valor", F(1, 2)))


def test_el_mutante_pasa_sin_la_barrera_y_se_aparta_del_oraculo(monkeypatch):
    """Sin verificar, el fasor corrupto SÍ produce un resultado, y el
    oráculo a mano lo distingue: la prueba del oráculo no es vacía."""
    _con_fasor(monkeypatch, lambda re, im: (re, -im))
    sol = ts.solve_transitorio_senoidal(rc(), "C1", EstadoInicial("valor", F(1, 2)),
                                        verifica=False)
    esperado = oraculo_c(0, 2, 1000, "100e-9", 1000, mp.mpf(1) / 2, "0.0003")
    assert not cerca(sol.evalua(D("0.0003")), esperado, tol="1e-3")


def test_tau_mal_calculada_la_atrapa_el_oraculo(monkeypatch):
    orig = ts._rth_vista
    monkeypatch.setattr(ts, "_rth_vista", lambda *a, **k: orig(*a, **k) * 2)
    with pytest.raises(InvarianteRota):
        ts.solve_transitorio_senoidal(rc(), "C1", EstadoInicial("valor", F(1, 2)))
    # ... y sin barrera, el oráculo a mano también lo distingue
    sol = ts.solve_transitorio_senoidal(rc(), "C1", EstadoInicial("valor", F(1, 2)),
                                        verifica=False)
    esperado = oraculo_c(0, 2, 1000, "100e-9", 1000, mp.mpf(1) / 2, "0.0003")
    assert not cerca(sol.evalua(D("0.0003")), esperado, tol="1e-3")
