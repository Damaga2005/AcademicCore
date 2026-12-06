# SPDX-License-Identifier: MIT
"""CI-AN-45 (notch): Twin-T pasivo contra ecuaciones nodales escritas aparte.

Oráculo independiente con `mpmath` (40 dígitos): la respuesta del Twin-T sale de
resolver a mano la ley de corrientes en sus tres nudos (``n1`` entre las dos R,
``n2`` entre los dos C y ``out``, sin carga), no de la ``H(s)`` del dominio.
Sobre esa respuesta se **mide**:

- la frecuencia de rechazo: mínimo de ``|H|`` (un cero exacto si el Twin-T está
  ajustado, un valle finito si ``R/2`` se desajusta),
- el ancho de banda a ``|H| = 1/√2`` y con él ``Q = ω_n/BW`` (para el Twin-T
  ajustado, ``Q = 1/4`` y ``BW = 4·ω_n``),
- la profundidad del valle en dB.

Alcance: Twin-T pasivo con ``R–R, 2C`` y ``C–C, R/2·(1+δ)``, salida sin carga.
No cubre notch activos, op-amp real ni carga en la salida.
"""

from __future__ import annotations

import time

import mpmath as mp
import pytest

from academic_core.domain.circuits.circuits.analisis_filtros import calc_notch, calc_twin_t
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida

mp.mp.dps = 40
MP = mp.mpf

CASOS = [("10 kohm", "10 nF"), ("1 kohm", "100 nF"), ("47 kohm", "1 nF"), ("220 ohm", "4.7 uF")]
UN = {"ohm": 1, "kohm": 1000, "nF": MP("1e-9"), "uF": MP("1e-6")}


def _v(t: str) -> mp.mpf:
    n, u = t.split()
    return MP(n) * UN[u]


def _h(r, c, delta, w) -> mp.mpc:
    s = 1j * w
    r3 = r / 2 * (1 + delta)
    # incógnitas [n1, n2, out], V_in = 1
    m = mp.matrix([
        [2 / r + 2 * s * c, 0, -1 / r],                 # n1: (1−n1)/R + (out−n1)/R − n1·s·2C = 0
        [0, 2 * s * c + 1 / r3, -s * c],                # n2: (1−n2)sC + (out−n2)sC − n2/R3 = 0
        [-1 / r, -s * c, 1 / r + s * c],                # out: (n1−out)/R + (n2−out)sC = 0
    ])
    rhs = mp.matrix([1 / r, s * c, 0])
    return mp.lu_solve(m, rhs)[2]


def _medidas(r, c, delta):
    w_est = 1 / (r * c)
    mod = lambda w: abs(_h(r, c, delta, w))
    # mínimo de |H|: la derivada de |H| cambia de signo en el valle
    d = lambda w: mp.diff(mod, w)
    wn = mp.findroot(d, (w_est * MP("0.5"), w_est * 2), solver="illinois", tol=MP("1e-35"), maxsteps=300) \
        if delta != 0 else w_est
    # banda a 1/√2 de la ganancia de paso (|H| → 1 lejos del rechazo)
    objetivo = 1 / mp.sqrt(2)
    f = lambda w: mod(w) - objetivo
    wl = mp.findroot(f, (w_est / 1000, wn), solver="illinois", tol=MP("1e-35"), maxsteps=300)
    wh = mp.findroot(f, (wn, w_est * 1000), solver="illinois", tol=MP("1e-35"), maxsteps=300)
    return {"wn": wn, "min": mod(wn), "wl": wl, "wh": wh, "bw": wh - wl}


def _dec(x) -> mp.mpf:
    return MP(str(x))


@pytest.mark.parametrize("caso", CASOS)
def test_twin_t_ajustado_tiene_cero_exacto_en_1_sobre_rc_y_q_un_cuarto(caso):
    r, c = _v(caso[0]), _v(caso[1])
    res = calc_twin_t(*caso)
    assert res.sello.ok and res.valor["es_notch"]
    m = _medidas(r, c, MP(0))
    assert m["min"] < MP("1e-30")                              # el rechazo es total
    assert abs(_dec(res.valor["wn"]) - m["wn"]) <= MP("1e-25") * m["wn"]
    assert abs(_dec(res.valor["wn"]) - 1 / (r * c)) <= MP("1e-25") / (r * c)
    assert abs(m["bw"] - 4 * m["wn"]) <= MP("1e-20") * m["wn"]  # BW = ω_n/Q = 4·ω_n
    assert abs(m["wn"] / m["bw"] - _dec(res.valor["Q"])) <= MP("1e-20")


@pytest.mark.parametrize("delta", ["0.001", "0.01", "0.05", "-0.05", "-0.3", "0.5"])
@pytest.mark.parametrize("caso", CASOS[:2])
def test_twin_t_desajustado_la_profundidad_coincide_con_el_valle_medido(caso, delta):
    r, c = _v(caso[0]), _v(caso[1])
    res = calc_twin_t(*caso, desajuste=delta)
    assert res.sello.ok and not res.valor["es_notch"]
    m = _medidas(r, c, MP(delta))
    medida_db = 20 * mp.log10(m["min"])
    assert abs(_dec(res.valor["profundidad_db"]) - medida_db) < MP("1e-6"), (delta, medida_db)
    # un valle finito es menos profundo cuanto mayor es el desajuste
    assert medida_db < 0


def test_la_profundidad_crece_en_valor_absoluto_al_reducir_el_desajuste():
    prof = [abs(_dec(calc_twin_t("10 kohm", "10 nF", d).valor["profundidad_db"]))
            for d in ("0.3", "0.1", "0.03", "0.01", "0.001")]
    assert prof == sorted(prof)


def test_calc_notch_sobre_una_h_activa_reconoce_el_cero_y_el_q():
    # notch de 2.º orden H = (s² + ω₀²)/(s² + (ω₀/Q)s + ω₀²), ω₀ = 1000, Q = 5
    res = calc_notch(["1", "0", "1000000"], ["1", "200", "1000000"])
    assert res.sello.ok and res.valor["es_notch"]
    assert abs(_dec(res.valor["wn"]) - 1000) < MP("1e-25")
    assert abs(_dec(res.valor["Q"]) - 5) < MP("1e-25")
    # medido: H(jω) evaluada con mpmath, mínimo en ω₀ y BW = ω₀/Q = 200
    H = lambda w: abs((MP(10) ** 6 - w ** 2) / ((MP(10) ** 6 - w ** 2) + 200j * w))
    objetivo = 1 / mp.sqrt(2)
    wl = mp.findroot(lambda w: H(w) - objetivo, (MP(500), MP(1000)), solver="illinois", tol=MP("1e-35"))
    wh = mp.findroot(lambda w: H(w) - objetivo, (MP(1000), MP(2000)), solver="illinois", tol=MP("1e-35"))
    assert abs((wh - wl) - 200) < MP("1e-25")


def test_una_h_sin_ceros_en_el_eje_no_es_notch():
    res = calc_notch(["1", "0", "0"], ["1", "1.4142", "1"])           # paso alto
    assert not res.valor["es_notch"]


@pytest.mark.parametrize("args,kw", [
    (("0 ohm", "10 nF"), {}), (("10 kohm", "0 F"), {}), (("-1 kohm", "10 nF"), {}),
    (("10 kohm", "10 nF"), {"desajuste": "-1"}), (("10 kohm", "10 nF"), {"desajuste": "-2"}),
    (("10 kohm", "10 nF"), {"desajuste": "abc"}), (("10 V", "10 nF"), {}),
])
def test_twin_t_entradas_malas_se_rechazan(args, kw):
    with pytest.raises(EntradaInvalida):
        calc_twin_t(*args, **kw)


@pytest.mark.perf
def test_el_twin_t_desajustado_baja_de_50_ms():
    """F13 (§19.3): el valle finito se busca con 400 puntos y 240 secciones áureas
    que solo comparan `|H|`; calcular la fase con `decimal_atan2` en cada una era
    la mayor parte del tiempo. En esta máquina (2026-12-03, 1,5–2× más lenta que
    la pasada de referencia) pasó de 129,6 a 40,2 ms; bajo carga puede superar los
    50 ms. La pasada de referencia no se ha repetido. Se toma el mejor de 3.
    """
    mejor = float("inf")
    for _ in range(3):
        t0 = time.perf_counter()
        calc_twin_t("10 kohm", "10 nF", "0.05")
        mejor = min(mejor, time.perf_counter() - t0)
    assert mejor < 0.050, mejor
