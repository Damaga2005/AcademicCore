# SPDX-License-Identifier: MIT
"""CI-AN-44 / CI-AN-45: MFB paso banda y biquad de estado (Tow-Thomas) desde componentes.

Oráculo independiente (`mpmath`, 40 dígitos): la respuesta en frecuencia sale de
**resolver las ecuaciones nodales del circuito** escritas a mano en este fichero
(ley de Kirchhoff de corrientes en los nudos inversores, tierra virtual), sin
usar ninguna de las fórmulas de `analisis_biquad.py`. A partir de esa
respuesta se **miden**:

- ``ω₀`` como la frecuencia del máximo de ``|H|`` (el paso banda de segundo
  orden tiene su pico exactamente en ``ω₀``),
- ``BW`` y los cortes como las dos raíces de ``|H| = |H(ω₀)|/√2``, y ``Q = ω₀/BW``,
- las **sensibilidades** como diferencia central ``∂ln y/∂ln x`` perturbando
  cada componente ±0,01 % y repitiendo toda la medida.

Alcance: op-amp ideal, sin carga; MFB con ``C1`` de A a N y ``C2`` de A a la
salida; Tow-Thomas con inversor ``R4 = R5``. No cubre op-amp real, tolerancias
estadísticas ni la variante KHN.
"""

from __future__ import annotations

import time

import mpmath as mp
import pytest

from academic_core.domain.circuits.circuits.analisis_biquad import (
    calc_biquad_estado,
    calc_mfb_pasabanda,
)
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida

mp.mp.dps = 40
MP = mp.mpf


def _val(txt: str) -> mp.mpf:
    num, un = txt.split()
    return MP(num) * {"ohm": 1, "kohm": 1000, "nF": MP("1e-9"), "uF": MP("1e-6"), "pF": MP("1e-12")}[un]


# -- respuestas por ecuaciones nodales a mano ---------------------------------

def _h_mfb(c: dict, w) -> mp.mpc:
    s = 1j * w
    r1, r2, r3, c1, c2 = (c[k] for k in ("R1", "R2", "R3", "C1", "C2"))
    # incógnitas [V_A, V_out]; V_N = 0 (tierra virtual); V_in = 1
    # nudo A:  (VA−1)/R1 + VA/R3 + sC1·(VA−0) + sC2·(VA−Vout) = 0
    # nudo N:  sC1·(0−VA) + (0−Vout)/R2 = 0   (el op-amp ideal absorbe la corriente)
    m = mp.matrix([[1 / r1 + 1 / r3 + s * c1 + s * c2, -s * c2],
                   [-s * c1, -1 / r2]])
    rhs = mp.matrix([1 / r1, 0])
    return mp.lu_solve(m, rhs)[1]


def _h_tt(c: dict, w) -> tuple:
    s = 1j * w
    rg, rq, r2, r3, c1, c2, r4 = (c[k] for k in ("Rg", "Rq", "R2", "R3", "C1", "C2", "R4"))
    # incógnitas [bp, lp, inv]; nudos inversores n1 = n2 = n3 = 0
    # n1: (1−0)/Rg + (bp−0)(1/Rq + sC1) + (inv−0)/R3 = 0
    # n2: (bp−0)/R2 + (lp−0)·sC2 = 0
    # n3: (lp−0)/R4 + (inv−0)/R4 = 0
    m = mp.matrix([[1 / rq + s * c1, 0, 1 / r3],
                   [1 / r2, s * c2, 0],
                   [0, 1 / r4, 1 / r4]])
    rhs = mp.matrix([-1 / rg, 0, 0])
    x = mp.lu_solve(m, rhs)
    return x[0], x[1]


def _medir(h, ref_hz_estimado) -> dict:
    """Mide ω₀ (pico de |H|), BW (raíces de |H|/√2) y Q a partir de una H(ω) dada."""
    mod = lambda w: abs(h(w))
    w_est = 2 * mp.pi * ref_hz_estimado
    dlog = lambda w: mp.diff(lambda x: mp.log(mod(x)), w)
    # máximo de |H|: la derivada de ln|H| cambia de signo a su alrededor
    w0 = mp.findroot(dlog, (w_est / 3, w_est * 3), solver="illinois", tol=MP("1e-35"), maxsteps=200)
    h0 = mod(w0)
    objetivo = h0 / mp.sqrt(2)
    f = lambda w: mod(w) - objetivo
    wl = mp.findroot(f, (w0 / 1000, w0), solver="illinois", tol=MP("1e-35"), maxsteps=300)
    wh = mp.findroot(f, (w0, w0 * 1000), solver="illinois", tol=MP("1e-35"), maxsteps=300)
    return {"w0": w0, "K": h(w0), "BW": wh - wl, "Q": w0 / (wh - wl), "wl": wl, "wh": wh}


def _dec(x) -> mp.mpf:
    return MP(str(x))


def _rel(a, b, tol) -> bool:
    return abs(a - b) <= tol * max(abs(b), MP("1e-30"))


MFB = [
    ("1 kohm", "47 kohm", "2 kohm", "10 nF", "22 nF"),
    ("10 kohm", "100 kohm", "10 kohm", "10 nF", "10 nF"),
    ("2.2 kohm", "33 kohm", "560 ohm", "4.7 nF", "100 nF"),
    ("100 ohm", "1 kohm", "100 kohm", "1 uF", "10 nF"),
]
TT = [
    ("10 kohm", "50 kohm", "10 kohm", "10 kohm", "10 nF", "10 nF", "10 kohm"),
    ("20 kohm", "200 kohm", "5 kohm", "15 kohm", "4.7 nF", "22 nF", "47 kohm"),
    ("1 kohm", "2 kohm", "1 kohm", "1 kohm", "100 nF", "100 nF", "1 kohm"),
]


def _comp_mfb(t):
    return dict(zip(("R1", "R2", "R3", "C1", "C2"), (_val(x) for x in t)))


def _comp_tt(t):
    return dict(zip(("Rg", "Rq", "R2", "R3", "C1", "C2", "R4"), (_val(x) for x in t)))


# -- MFB ----------------------------------------------------------------------

@pytest.mark.parametrize("comp", MFB)
def test_mfb_w0_q_ganancia_y_banda_contra_la_medida_sobre_las_ecuaciones_nodales(comp):
    r = calc_mfb_pasabanda(*comp)
    assert r.sello.ok, r.sello.detalle
    c = _comp_mfb(comp)
    m = _medir(lambda w: _h_mfb(c, w), _dec(r.valor["f0"]))
    assert _rel(_dec(r.valor["w0"]), m["w0"], MP("1e-20"))
    assert _rel(_dec(r.valor["Q"]), m["Q"], MP("1e-20"))
    assert _rel(_dec(r.valor["BW"]), m["BW"], MP("1e-20"))
    assert _rel(_dec(r.valor["K"]), mp.re(m["K"]), MP("1e-20"))
    assert abs(mp.im(m["K"])) < MP("1e-25") * abs(m["K"])      # real a ω₀
    assert _rel(2 * mp.pi * _dec(r.valor["fL"]), m["wl"], MP("1e-20"))
    assert _rel(2 * mp.pi * _dec(r.valor["fH"]), m["wh"], MP("1e-20"))


@pytest.mark.parametrize("comp", MFB)
def test_mfb_bw_es_w0_sobre_q_y_f0_es_media_geometrica_de_los_cortes(comp):
    r = calc_mfb_pasabanda(*comp)
    assert _rel(_dec(r.valor["BW"]), _dec(r.valor["w0"]) / _dec(r.valor["Q"]), MP("1e-30"))
    fl, fh, f0 = _dec(r.valor["fL"]), _dec(r.valor["fH"]), _dec(r.valor["f0"])
    assert _rel(mp.sqrt(fl * fh), f0, MP("1e-25"))


@pytest.mark.parametrize("comp", MFB[:3])
@pytest.mark.parametrize("nombre", ["R1", "R2", "R3", "C1", "C2"])
def test_mfb_sensibilidades_contra_perturbacion_de_cada_componente(comp, nombre):
    r = calc_mfb_pasabanda(*comp)
    c = _comp_mfb(comp)
    d = MP("1e-4")

    def medida(factor):
        cc = dict(c)
        cc[nombre] = c[nombre] * factor
        m = _medir(lambda w: _h_mfb(cc, w), _dec(r.valor["f0"]))
        return m["w0"], m["Q"]

    wp, qp = medida(1 + d)
    wm, qm = medida(1 - d)
    den = mp.log(1 + d) - mp.log(1 - d)
    s_w = (mp.log(wp) - mp.log(wm)) / den
    s_q = (mp.log(qp) - mp.log(qm)) / den
    assert abs(_dec(r.valor["sensibilidades"]["w0"][nombre]) - s_w) < MP("1e-7"), nombre
    assert abs(_dec(r.valor["sensibilidades"]["Q"][nombre]) - s_q) < MP("1e-7"), nombre


def test_mfb_con_condensadores_iguales_es_la_forma_clasica():
    # C1 = C2 = C: K = −R2/(2R1), BW = 2/(R2·C), Q = ω₀·R2·C/2
    r = calc_mfb_pasabanda("10 kohm", "100 kohm", "10 kohm", "10 nF", "10 nF")
    assert _rel(_dec(r.valor["K"]), MP(-100000) / (2 * 10000), MP("1e-30"))
    assert _rel(_dec(r.valor["BW"]), 2 / (MP(100000) * MP("1e-8")), MP("1e-30"))


@pytest.mark.parametrize("args", [
    ("0 ohm", "1 kohm", "1 kohm", "1 nF", "1 nF"), ("1 kohm", "-1 kohm", "1 kohm", "1 nF", "1 nF"),
    ("1 kohm", "1 kohm", "0 ohm", "1 nF", "1 nF"), ("1 kohm", "1 kohm", "1 kohm", "0 F", "1 nF"),
    ("1 kohm", "1 kohm", "1 kohm", "1 nF", "-1 nF"), ("1 kohm", "1 kohm", "1 kohm", "1 nF", "abc"),
    ("1 V", "1 kohm", "1 kohm", "1 nF", "1 nF"),
])
def test_mfb_entradas_malas_se_rechazan(args):
    with pytest.raises(EntradaInvalida):
        calc_mfb_pasabanda(*args)


# -- Tow-Thomas ---------------------------------------------------------------

@pytest.mark.parametrize("comp", TT)
def test_tow_thomas_banda_y_paso_bajo_contra_la_medida_sobre_las_ecuaciones_nodales(comp):
    r = calc_biquad_estado(*comp)
    assert r.sello.ok, r.sello.detalle
    c = _comp_tt(comp)
    m = _medir(lambda w: _h_tt(c, w)[0], _dec(r.valor["f0"]))
    assert _rel(_dec(r.valor["w0"]), m["w0"], MP("1e-20"))
    assert _rel(_dec(r.valor["Q"]), m["Q"], MP("1e-20"))
    assert _rel(_dec(r.valor["BW"]), m["BW"], MP("1e-20"))
    assert _rel(_dec(r.valor["K_bp"]), mp.re(m["K"]), MP("1e-20"))
    assert _rel(2 * mp.pi * _dec(r.valor["fL"]), m["wl"], MP("1e-20"))
    assert _rel(2 * mp.pi * _dec(r.valor["fH"]), m["wh"], MP("1e-20"))
    # ganancia del paso bajo en continua
    lp0 = mp.re(_h_tt(c, MP("1e-9") * m["w0"])[1])
    assert _rel(_dec(r.valor["K_lp"]), lp0, MP("1e-15"))


@pytest.mark.parametrize("comp", TT[:2])
@pytest.mark.parametrize("nombre", ["Rq", "R2", "R3", "C1", "C2", "Rg"])
def test_tow_thomas_sensibilidades_contra_perturbacion(comp, nombre):
    r = calc_biquad_estado(*comp)
    c = _comp_tt(comp)
    d = MP("1e-4")

    def medida(factor):
        cc = dict(c)
        cc[nombre] = c[nombre] * factor
        m = _medir(lambda w: _h_tt(cc, w)[0], _dec(r.valor["f0"]))
        return m["w0"], m["Q"]

    wp, qp = medida(1 + d)
    wm, qm = medida(1 - d)
    den = mp.log(1 + d) - mp.log(1 - d)
    assert abs(_dec(r.valor["sensibilidades"]["w0"][nombre]) - (mp.log(wp) - mp.log(wm)) / den) < MP("1e-7")
    assert abs(_dec(r.valor["sensibilidades"]["Q"][nombre]) - (mp.log(qp) - mp.log(qm)) / den) < MP("1e-7")


def test_tow_thomas_q_y_ganancia_se_ajustan_con_rq_sin_mover_w0():
    a = calc_biquad_estado("10 kohm", "10 kohm", "10 kohm", "10 kohm", "10 nF", "10 nF", "10 kohm")
    b = calc_biquad_estado("10 kohm", "100 kohm", "10 kohm", "10 kohm", "10 nF", "10 nF", "10 kohm")
    assert a.valor["w0"] == b.valor["w0"]
    assert _rel(_dec(b.valor["Q"]) / _dec(a.valor["Q"]), MP(10), MP("1e-30"))
    assert _rel(_dec(b.valor["K_bp"]), MP(-10), MP("1e-30"))


def test_tow_thomas_r4_no_cambia_la_respuesta_porque_el_inversor_es_de_ganancia_menos_uno():
    a = calc_biquad_estado(*TT[0])
    b = calc_biquad_estado(*(TT[0][:6] + ("1 kohm",)))
    assert a.sello.ok and b.sello.ok
    for k in ("w0", "Q", "K_bp", "K_lp", "BW"):
        assert a.valor[k] == b.valor[k]


@pytest.mark.parametrize("args", [
    ("0 ohm", "1 kohm", "1 kohm", "1 kohm", "1 nF", "1 nF", "1 kohm"),
    ("1 kohm", "-1 kohm", "1 kohm", "1 kohm", "1 nF", "1 nF", "1 kohm"),
    ("1 kohm", "1 kohm", "1 kohm", "1 kohm", "0 F", "1 nF", "1 kohm"),
    ("1 kohm", "1 kohm", "1 kohm", "1 kohm", "1 nF", "1 nF", "0 ohm"),
    ("1 kohm", "1 kohm", "1 kohm", "1 kohm", "1 nF", "x", "1 kohm"),
])
def test_tow_thomas_entradas_malas_se_rechazan(args):
    with pytest.raises(EntradaInvalida):
        calc_biquad_estado(*args)


@pytest.mark.perf
def test_el_biquad_de_estado_baja_de_50_ms():
    """F13 (§19.3): paso banda y paso bajo salen de la misma resolución del MNA.

    Antes se llamaba a `_contra_mna` dos veces con el mismo circuito y las mismas
    frecuencias (16 `solve_ac`); ahora se resuelve una vez por frecuencia y se leen
    las dos tensiones (8). En esta máquina (2026-12-03, 1,5–2× más lenta que la
    pasada de referencia) pasó de 93,1 a 43,1 ms; bajo carga puede rozar los 50 ms.
    La pasada de referencia no se ha repetido. Se toma el mejor de 3.
    """
    mejor = float("inf")
    for _ in range(3):
        t0 = time.perf_counter()
        calc_biquad_estado("10 kohm", "50 kohm", "10 kohm", "10 kohm", "10 nF", "10 nF", "10 kohm")
        mejor = min(mejor, time.perf_counter() - t0)
    assert mejor < 0.050, mejor


@pytest.mark.perf
def test_el_mfb_pasabanda_baja_de_50_ms():
    """F13 (§19.3): el contraste con el MNA solo necesita el módulo de H(jω).

    `_h` calculaba también la fase con `decimal_atan2` a 50 cifras en cada una de
    las 8 frecuencias, y ningún llamador usaba la fase. El 2026-12-03 quedó por
    debajo de 50 ms con la misma salida. Se toma el mejor de 3.
    """
    mejor = float("inf")
    for _ in range(3):
        t0 = time.perf_counter()
        calc_mfb_pasabanda("1 kohm", "47 kohm", "2 kohm", "10 nF", "22 nF")
        mejor = min(mejor, time.perf_counter() - t0)
    assert mejor < 0.050, mejor
