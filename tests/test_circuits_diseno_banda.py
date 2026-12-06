# SPDX-License-Identifier: MIT
"""CI-AN-44 / CI-AN-45: diseño de paso banda y notch desde especificaciones.

Oráculo independiente (``mpmath``, 40 dígitos): a partir de los componentes que
**devuelve el diseño** se resuelven las **ecuaciones nodales escritas a mano en
este fichero** (tierra virtual en los inversores, seguidores ideales), sin usar
ninguna fórmula de ``diseno_banda.py`` ni de ``analisis_biquad.py``. Sobre esa
respuesta se **mide**:

- ``ω₀`` del paso banda como el máximo de ``|H|`` (raíz de ``d|H|²/dω``),
- la ganancia en ese máximo,
- ``BW`` como la distancia entre las dos raíces de ``|H|² = |H₀|²/2`` y ``Q = ω₀/BW``,
- en el notch: ``|H(ω_n)|`` (rechazo) y ``Q`` por los cortes a ``1/√2``.

y se compara con la **especificación pedida**. Como segundo oráculo, la
invarianza al escalado (metamórfica): multiplicar ``C`` por ``a`` divide las
resistencias por ``a`` y no cambia ``f₀``, ``Q`` ni la ganancia.

Dominio probado: casos normales, cerca del límite de realizabilidad
(``|K| → 2Q²``), ``Q`` bajo y alto, y entradas no realizables o inválidas
(se rechazan, no se aproximan). No cubre op-amp real, tolerancias de
componentes ni redondeo a series E (los valores devueltos son ideales).
"""

from __future__ import annotations

import time

import mpmath as mp
import pytest

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.diseno_banda import (
    calc_diseno_mfb_pasabanda,
    calc_diseno_notch_activo,
    calc_diseno_notch_twin_t,
    calc_diseno_tow_thomas,
)

mp.mp.dps = 40
MP = mp.mpf
TOL = MP("1e-20")


def _mp(x) -> mp.mpf:
    return MP(str(x))


# -- respuestas por ecuaciones nodales (a mano) ------------------------------------------------


def h_mfb(w, r1, r2, r3, c1, c2):
    s = mp.mpc(0, w)
    # incógnitas Va, Vn, Vo con Vin = 1
    a = mp.matrix([
        [1 / r1 + 1 / r3 + s * c1 + s * c2, -s * c1, -s * c2],      # KCL en A
        [s * c1, -s * c1 - 1 / r2, 1 / r2],                         # KCL en N
        [0, 1, 0],                                                  # tierra virtual: Vn = 0
    ])
    b = mp.matrix([1 / r1, 0, 0])
    return mp.lu_solve(a, b)[2]


def h_tow_thomas(w, rg, rq, r2, r3, c1, c2, r4, salida="bp"):
    s = mp.mpc(0, w)
    # incógnitas: bp, lp, inv; n1 = n2 = n3 = 0 (tierras virtuales)
    a = mp.matrix([
        [1 / rq + s * c1, 0, 1 / r3],                # n1: Vin/Rg + bp(1/Rq+sC1) + inv/R3 = 0
        [1 / r2, s * c2, 0],                         # n2: bp/R2 + lp·sC2 = 0
        [0, 1 / r4, 1 / r4],                         # n3: lp/R5 + inv/R6 = 0 (R5 = R6 = R4)
    ])
    b = mp.matrix([-1 / rg, 0, 0])
    x = mp.lu_solve(a, b)
    return x[0] if salida == "bp" else x[1]


def h_twin_t(w, r, c, k):
    """Twin-T con ramas a masa vueltas a ``k·V_out`` (``k = 0``: pasivo); salida sin carga."""
    s = mp.mpc(0, w)
    # incógnitas Vm, Vh, Vp; Vx = k·Vp; Vin = 1. KCL en m, h y p (salida sin carga)
    a = mp.matrix([
        [-(1 / r) - 1 / r - 2 * s * c, 0, 1 / r + 2 * s * c * k],
        [0, -(s * c) - s * c - 2 / r, s * c + 2 / r * k],
        [1 / r, s * c, -1 / r - s * c],
    ])
    b = mp.matrix([-1 / r, -s * c, 0])
    return mp.lu_solve(a, b)[2]


# -- medidas sobre una respuesta ----------------------------------------------------------------


def _pico(h, w_guess):
    f = lambda w: mp.diff(lambda x: abs(h(x)) ** 2, w)
    return mp.findroot(f, w_guess, tol=MP("1e-30"), maxsteps=200)


def _cortes(h, w_pico, nivel2, q_guess):
    """Raíces de |H|² = nivel2 a cada lado del pico."""
    g = lambda w: abs(h(w)) ** 2 - nivel2
    lo = mp.findroot(g, w_pico * (1 - 1 / (2 * q_guess)), tol=MP("1e-30"), maxsteps=200)
    hi = mp.findroot(g, w_pico * (1 + 1 / (2 * q_guess)), tol=MP("1e-30"), maxsteps=200)
    return lo, hi


def _medida_pasabanda(h, w0_esperado, q_esperado):
    w0 = _pico(h, w0_esperado)
    h0 = abs(h(w0))
    lo, hi = _cortes(h, w0, h0 ** 2 / 2, q_esperado)
    return w0, h0, w0 / (hi - lo)


def _cerca(a, b):
    return abs(a - b) <= TOL * max(abs(a), abs(b))


# -- paso banda MFB ----------------------------------------------------------------------------

CASOS_BP = [
    ("1 kHz", "5", "2", "10 nF"),
    ("455 kHz", "20", "50", "100 pF"),         # IF: Q alto, ganancia alta
    ("50 Hz", "1", "1.5", "1 uF"),             # |K| = 1,5 con 2Q² = 2: cerca del límite
    ("10 kHz", "0.9", "1.55", "1 nF"),         # 2Q² = 1,62: muy cerca
    ("2 kHz", "3", "0.1", "47 nF"),            # ganancia baja
]


@pytest.mark.parametrize("f0,q,k,c", CASOS_BP)
def test_mfb_diseñado_cumple_la_especificacion_medida(f0, q, k, c):
    r = calc_diseno_mfb_pasabanda(f0, q, k, c)
    assert r.sello.veredicto == "verificado"
    v = r.valor
    f0_hz = _mp(f0.split()[0]) * {"Hz": 1, "kHz": 1000}[f0.split()[1]]
    w0_esp = 2 * mp.pi * f0_hz
    h = lambda w: h_mfb(w, _mp(v["R1"]), _mp(v["R2"]), _mp(v["R3"]), _mp(v["C1"]), _mp(v["C2"]))
    w0, h0, q_medido = _medida_pasabanda(h, w0_esp, _mp(q))
    assert _cerca(w0, w0_esp)
    assert _cerca(h0, _mp(k))
    assert _cerca(q_medido, _mp(q))
    assert all(_mp(v[x]) > 0 for x in ("R1", "R2", "R3"))
    # la fase en el máximo es 180°: el MFB invierte
    assert abs(mp.im(h(w0))) < TOL * h0 and mp.re(h(w0)) < 0


@pytest.mark.parametrize("f0,q,k,c", [("1 kHz", "5", "50", "10 nF"), ("1 kHz", "5", "49.999", "10 nF")])
def test_mfb_en_el_limite_2q2(f0, q, k, c):
    # 2Q² = 50: |K| = 49,999 sí (R3 enorme pero finita), |K| = 50 no
    if k == "50":
        with pytest.raises(EntradaInvalida):
            calc_diseno_mfb_pasabanda(f0, q, k, c)
    else:
        r = calc_diseno_mfb_pasabanda(f0, q, k, c)
        assert r.sello.veredicto == "verificado" and _mp(r.valor["R3"]) > 1e6


@pytest.mark.parametrize("args", [
    ("1 kHz", "5", "50", "10 nF"),      # |K| = 2Q²
    ("1 kHz", "5", "80", "10 nF"),      # |K| > 2Q²
    ("1 kHz", "0.5", "1", "10 nF"),     # 2Q² = 0,5 < 1
    ("0 Hz", "5", "2", "10 nF"), ("1 kHz", "0", "2", "10 nF"), ("1 kHz", "5", "0", "10 nF"),
    ("1 kHz", "-5", "2", "10 nF"), ("1 kHz", "5", "-2", "10 nF"), ("1 kHz", "5", "2", "0 nF"),
])
def test_mfb_no_realizable_o_invalido_se_rechaza(args):
    with pytest.raises(EntradaInvalida):
        calc_diseno_mfb_pasabanda(*args)


# -- Tow-Thomas --------------------------------------------------------------------------------


@pytest.mark.parametrize("f0,q,k,c", [("1 kHz", "5", "2", "10 nF"), ("20 kHz", "0.7", "1", "1 nF"),
                                      ("100 Hz", "30", "10", "100 nF")])
def test_tow_thomas_diseñado_cumple_la_especificacion_medida(f0, q, k, c):
    r = calc_diseno_tow_thomas(f0, q, k, c, "20 kohm")
    assert r.sello.veredicto == "verificado"
    v = r.valor
    f0_hz = _mp(f0.split()[0]) * {"Hz": 1, "kHz": 1000}[f0.split()[1]]
    w0_esp = 2 * mp.pi * f0_hz
    comp = tuple(_mp(v[x]) for x in ("Rg", "Rq", "R2", "R3", "C1", "C2", "R4"))
    h = lambda w: h_tow_thomas(w, *comp, salida="bp")
    w0, h0, q_medido = _medida_pasabanda(h, w0_esp, _mp(q))
    assert _cerca(w0, w0_esp) and _cerca(h0, _mp(k)) and _cerca(q_medido, _mp(q))
    # y la salida paso bajo tiene ganancia R3/Rg en continua (otro punto del mismo diseño)
    h_lp = h_tow_thomas(MP("1e-9") * w0_esp, *comp, salida="lp")
    assert abs(abs(h_lp) - comp[3] / comp[0]) < MP("1e-8") * (comp[3] / comp[0])


@pytest.mark.parametrize("args", [("0 Hz", "5", "2", "10 nF"), ("1 kHz", "0", "2", "10 nF"),
                                  ("1 kHz", "5", "-1", "10 nF"), ("1 kHz", "5", "2", "0 nF")])
def test_tow_thomas_invalido_se_rechaza(args):
    with pytest.raises(EntradaInvalida):
        calc_diseno_tow_thomas(*args)


# -- notch -------------------------------------------------------------------------------------


def _medida_notch(h, wn_esperado, q_esperado):
    rechazo = abs(h(wn_esperado))
    corte = 1 / mp.sqrt(2)
    g = lambda w: abs(h(w)) - corte
    a = 1 / (2 * q_esperado)
    lo = mp.findroot(g, wn_esperado * (mp.sqrt(1 + a * a) - a), tol=MP("1e-30"), maxsteps=200)
    hi = mp.findroot(g, wn_esperado * (mp.sqrt(1 + a * a) + a), tol=MP("1e-30"), maxsteps=200)
    return rechazo, wn_esperado / (hi - lo)


@pytest.mark.parametrize("fn,c", [("50 Hz", "100 nF"), ("60 Hz", "47 nF"), ("1 kHz", "10 nF"),
                                  ("1.234 kHz", "3.3 nF")])
def test_notch_pasivo_diseñado_rechaza_en_fn_con_q_un_cuarto(fn, c):
    r = calc_diseno_notch_twin_t(fn, c)
    assert r.sello.veredicto == "verificado"
    rr = _mp(r.valor["R"])
    cc = _mp(r.valor["C"])
    fn_hz = _mp(fn.split()[0]) * {"Hz": 1, "kHz": 1000}[fn.split()[1]]
    wn = 2 * mp.pi * fn_hz
    h = lambda w: h_twin_t(w, rr, cc, MP(0))
    rechazo, q_medido = _medida_notch(h, wn, MP("0.25"))
    assert rechazo < MP("1e-30")
    assert _cerca(q_medido, MP("0.25"))
    # R/2 y 2C: el rechazo desaparece si se rompe la relación (el oráculo no es trivial)
    h_malo = lambda w: h_twin_t(w, rr * MP("1.05"), cc, MP(0))
    assert abs(h_malo(wn)) > MP("1e-3")


@pytest.mark.parametrize("fn,q,c,ra", [("50 Hz", "5", "100 nF", "10 kohm"),
                                       ("1 kHz", "40", "10 nF", "10 kohm"),
                                       ("12.5 kHz", "0.6", "1 nF", "3.3 kohm"),
                                       ("60 Hz", "0.25", "47 nF", "10 kohm"),
                                       ("400 Hz", "1", "22 nF", "4.7 kohm")])
def test_notch_activo_diseñado_cumple_fn_y_q_medidos(fn, q, c, ra):
    r = calc_diseno_notch_activo(fn, q, c, ra)
    assert r.sello.veredicto == "verificado"
    v = r.valor
    rr, cc, k = _mp(v["R"]), _mp(v["C"]), _mp(v["k"])
    fn_hz = _mp(fn.split()[0]) * {"Hz": 1, "kHz": 1000}[fn.split()[1]]
    wn = 2 * mp.pi * fn_hz
    h = lambda w: h_twin_t(w, rr, cc, k)
    rechazo, q_medido = _medida_notch(h, wn, _mp(q))
    assert rechazo < MP("1e-30")
    assert _cerca(q_medido, _mp(q))
    if v["Rb"] is not None:                 # el divisor reproduce k
        assert _cerca(_mp(v["Rb"]) / (_mp(v["Rb"]) + _mp(v["Ra"])), k)
    else:
        assert k == 0


def test_notch_activo_q_alto_necesita_k_cerca_de_uno():
    r = calc_diseno_notch_activo("1 kHz", "1000", "10 nF")
    assert r.sello.veredicto == "verificado"
    assert _cerca(_mp(r.valor["k"]), 1 - MP(1) / 4000)


@pytest.mark.parametrize("args", [("50 Hz", "0.2", "100 nF"), ("50 Hz", "0", "100 nF"),
                                  ("50 Hz", "-3", "100 nF"), ("0 Hz", "5", "100 nF"),
                                  ("50 Hz", "5", "0 nF"), ("50 Hz", "5", "100 nF", "0 ohm")])
def test_notch_activo_no_realizable_o_invalido_se_rechaza(args):
    with pytest.raises(EntradaInvalida):
        calc_diseno_notch_activo(*args)


@pytest.mark.parametrize("args", [("0 Hz", "100 nF"), ("50 Hz", "0 nF"), ("-50 Hz", "100 nF")])
def test_notch_pasivo_invalido_se_rechaza(args):
    with pytest.raises(EntradaInvalida):
        calc_diseno_notch_twin_t(*args)


# -- metamórfica: escalar C divide las R y no cambia f₀, Q ni K --------------------------------


def test_escalar_c_divide_las_resistencias():
    a = calc_diseno_mfb_pasabanda("1 kHz", "5", "2", "10 nF").valor
    b = calc_diseno_mfb_pasabanda("1 kHz", "5", "2", "100 nF").valor
    for x in ("R1", "R2", "R3"):
        assert _cerca(_mp(a[x]) / 10, _mp(b[x]))
    a = calc_diseno_notch_activo("1 kHz", "7", "10 nF").valor
    b = calc_diseno_notch_activo("1 kHz", "7", "20 nF").valor
    assert _cerca(_mp(a["R"]) / 2, _mp(b["R"])) and a["k"] == b["k"]


@pytest.mark.perf
def test_el_diseno_tow_thomas_baja_de_50_ms():
    """F13 (§19.3): el diseño llama a `calc_biquad_estado`, que ahora resuelve el MNA
    una vez por frecuencia para las dos salidas. En esta máquina (2026-12-03,
    1,5–2× más lenta que la pasada de referencia) pasó de 93,3 a 44,9 ms; bajo
    carga puede rozar los 50 ms. La pasada de referencia no se ha repetido. Se
    toma el mejor de 3.
    """
    mejor = float("inf")
    for _ in range(3):
        t0 = time.perf_counter()
        calc_diseno_tow_thomas("1 kHz", "5", "2", "10 nF", "20 kohm")
        mejor = min(mejor, time.perf_counter() - t0)
    assert mejor < 0.050, mejor
