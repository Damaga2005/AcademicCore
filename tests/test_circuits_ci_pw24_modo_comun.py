# SPDX-License-Identifier: MIT
"""CI-PW-24: filtro EMI con choke de modo común (``calc_filtro_modo_comun``).

Oráculo independiente (``mpmath``, 40 dígitos): el circuito completo de **dos líneas**
resuelto a mano con la **inductancia mutua explícita** (matriz de impedancias
``[[Rw+jωL, jωM],[jωM, Rw+jωL]]`` con ``M = kL``), sin las fórmulas ``L(1±k)`` ni el
T-equivalente que usa el módulo como segundo camino. Incógnitas: ``V_in1, V_in2, V_out1,
V_out2, i₁, i₂``; excitación en modo común (+1 V, +1 V) y diferencial (+1 V, −1 V) con ``Rs``
por línea en la fuente y ``RL``, ``Cy`` a masa y ``Cx`` entre líneas en la carga.
``IL = 20·log₁₀[(RL/(Rs+RL))/|V_out1|]``.

Además: invariantes (``k = 0`` ⇒ IL común = IL diferencial; ``k = 1`` ⇒ el diferencial es el de
un filtro sin inductancia; pendiente de 40 dB/década por encima de ``f_c``) y entradas inválidas.

Alcance: excitación simétrica, choke lineal (sin saturación ni pérdidas de núcleo), ``k`` constante,
sin capacidad entre devanados ni parásitas de los condensadores. No cubre excitación mixta
(CM y DM a la vez), asimetría de línea ni la LISN real.
"""

from __future__ import annotations

import mpmath as mp
import pytest

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.tecnologia import calc_filtro_modo_comun

mp.mp.dps = 40
MP = mp.mpf
SI = {"mH": "1e-3", "uH": "1e-6", "nF": "1e-9", "uF": "1e-6", "pF": "1e-12", "ohm": "1", "kohm": "1e3",
      "kHz": "1e3", "MHz": "1e6", "Hz": "1", "H": "1", "F": "1"}


def v(txt: str) -> mp.mpf:
    num, un = txt.split()
    return MP(num) * MP(SI[un])


def il_oraculo(l, k, cy, cx, rs, rl, rw, f, modo):
    w = 2 * mp.pi * f
    s = mp.mpc(0, 1) * w
    M = k * l
    zl, zm = rw + s * l, s * M
    y = 1 / rl + s * cy
    vs2 = 1 if modo == "cm" else -1
    # incógnitas x = [Vin1, Vin2, Vo1, Vo2, i1, i2]
    A = mp.matrix(6, 6)
    b = mp.matrix(6, 1)
    A[0, 0], A[0, 4], b[0] = 1 / rs, 1, 1 / rs                 # (Vs1−Vin1)/Rs = i1
    A[1, 1], A[1, 5], b[1] = 1 / rs, 1, vs2 / rs               # (Vs2−Vin2)/Rs = i2
    A[2, 0], A[2, 2], A[2, 4], A[2, 5] = 1, -1, -zl, -zm       # Vin1−Vo1 = zl·i1 + zm·i2
    A[3, 1], A[3, 3], A[3, 4], A[3, 5] = 1, -1, -zm, -zl       # Vin2−Vo2 = zm·i1 + zl·i2
    A[4, 2], A[4, 3], A[4, 4] = y + s * cx, -s * cx, -1        # i1 = Vo1·y + sCx(Vo1−Vo2)
    A[5, 3], A[5, 2], A[5, 5] = y + s * cx, -s * cx, -1        # i2 = Vo2·y + sCx(Vo2−Vo1)
    vo1 = mp.lu_solve(A, b)[2]
    return 20 * mp.log10((rl / (rs + rl)) / abs(vo1))


CASOS = [
    ("10 mH", "0.995", "4.7 nF", "100 nF", "50 ohm", "50 ohm", "0 ohm", "150 kHz"),
    ("10 mH", "0.995", "4.7 nF", "100 nF", "50 ohm", "50 ohm", "0 ohm", "30 MHz"),
    ("1 mH", "0.9", "1 nF", "0 F", "50 ohm", "50 ohm", "0.2 ohm", "300 kHz"),
    ("1 mH", "0.5", "1 nF", "10 nF", "25 ohm", "100 ohm", "0 ohm", "1 MHz"),
    ("470 uH", "0.98", "2.2 nF", "47 nF", "50 ohm", "50 ohm", "0.05 ohm", "500 kHz"),
    ("2 mH", "0.97", "100 pF", "0 F", "50 ohm", "50 ohm", "0 ohm", "5 MHz"),
    ("1 mH", "0", "1 nF", "0 F", "50 ohm", "50 ohm", "0 ohm", "2 MHz"),
    ("1 mH", "1", "1 nF", "20 nF", "50 ohm", "50 ohm", "0.3 ohm", "2 MHz"),
    ("10 mH", "0.99", "10 nF", "100 nF", "50 ohm", "50 ohm", "0 ohm", "1 kHz"),          # por debajo de f_c
    ("10 mH", "0.99", "10 nF", "100 nF", "50 ohm", "50 ohm", "0 ohm", "10 kHz"),          # cerca de f_c
]


@pytest.mark.parametrize("caso", CASOS)
def test_il_comun_y_diferencial_contra_mutua_explicita(caso):
    l, k, cy, cx, rs, rl, rw, f = caso
    r = calc_filtro_modo_comun(l, k, cy, rs, rl, f, cx, rw)
    assert r.sello.veredicto == "verificado"
    args = (v(l), MP(k), v(cy), v(cx), v(rs), v(rl), v(rw), v(f))
    for modo, clave in (("cm", "IL_cm"), ("dm", "IL_dm")):
        esp = il_oraculo(*args, modo)
        got = MP(str(r.valor[clave]))
        assert abs(got - esp) <= MP("1e-12") * max(1, abs(esp)), (caso, modo, got, esp)


@pytest.mark.parametrize("caso", CASOS)
def test_inductancias_y_frecuencias_de_corte(caso):
    l, k, cy, cx, rs, rl, rw, f = caso
    r = calc_filtro_modo_comun(l, k, cy, rs, rl, f, cx, rw)
    L, K = v(l), MP(k)
    assert abs(MP(str(r.valor["L_cm"])) - L * (1 + K)) <= MP("1e-30") * L
    assert abs(MP(str(r.valor["L_dm"])) - L * (1 - K)) <= MP("1e-30") * L
    # f_c del modo común: 1/(2π√(L_cm·Cy))
    esperado = 1 / (2 * mp.pi * mp.sqrt(L * (1 + K) * v(cy)))
    assert abs(MP(str(r.valor["fc_cm"])) - esperado) <= MP("1e-25") * esperado


def test_sin_acoplo_comun_y_diferencial_coinciden():
    r = calc_filtro_modo_comun("1 mH", "0", "1 nF", f="2 MHz")
    assert abs(MP(str(r.valor["IL_cm"])) - MP(str(r.valor["IL_dm"]))) < MP("1e-30")


def test_acoplo_total_el_diferencial_no_tiene_inductancia():
    r = calc_filtro_modo_comun("1 mH", "1", "1 nF", f="2 MHz", cx="20 nF")
    assert r.valor["L_dm"] == 0 and r.valor["fc_dm"] is None
    # sin L en serie, IL_dm es el de un divisor: C = Cy + 2Cx a masa en paralelo con RL, tras Rs
    w = 2 * mp.pi * MP("2e6")
    c = v("1 nF") + 2 * v("20 nF")
    rs = rl = v("50 ohm")
    zl = 1 / (1 / rl + mp.mpc(0, 1) * w * c)
    esp = 20 * mp.log10((rl / (rs + rl)) / abs(zl / (rs + zl)))
    assert abs(MP(str(r.valor["IL_dm"])) - esp) < MP("1e-12")


def test_pendiente_asintotica_de_40_db_por_decada():
    # El asintótico de 40 dB/déc exige ωC·R ≫ 1: si no, el término ωL de la ABCD (en cuadratura con
    # ω²LC·R) todavía pesa. Con L_cm·Cy y R = 50 Ω, 1/(2πCR) ≈ 0,68 MHz: se mide entre 100 MHz y 1 GHz
    # (propiedad matemática del modelo, no un valor realista de EMC) y entre 1 y 10 MHz se comprueba que
    # la pendiente es menor (~38,4 dB) pero positiva y acotada por 40.
    a = MP(str(calc_filtro_modo_comun("10 mH", "0.99", "4.7 nF", f="100 MHz").valor["IL_cm"]))
    b = MP(str(calc_filtro_modo_comun("10 mH", "0.99", "4.7 nF", f="1000 MHz").valor["IL_cm"]))
    assert abs((b - a) - 40) < MP("0.01")
    c = MP(str(calc_filtro_modo_comun("10 mH", "0.99", "4.7 nF", f="1 MHz").valor["IL_cm"]))
    d = MP(str(calc_filtro_modo_comun("10 mH", "0.99", "4.7 nF", f="10 MHz").valor["IL_cm"]))
    assert 30 < d - c < 40


def test_mas_acoplo_mas_atenuacion_en_comun_y_menos_en_diferencial_por_encima_de_fc():
    ils = [calc_filtro_modo_comun("1 mH", k, "1 nF", f="1 MHz").valor for k in ("0.2", "0.6", "0.95")]
    assert ils[0]["IL_cm"] < ils[1]["IL_cm"] < ils[2]["IL_cm"]
    assert ils[0]["IL_dm"] > ils[1]["IL_dm"] > ils[2]["IL_dm"]


def test_sin_frecuencia_solo_da_inductancias_y_cortes_sin_segundo_camino():
    r = calc_filtro_modo_comun("1 mH", "0.9", "1 nF")
    assert "IL_cm" not in r.valor and "sin segundo camino" in r.sello.detalle


@pytest.mark.parametrize("kw", [
    dict(l="0 mH", k="0.9", cy="1 nF"), dict(l="-1 mH", k="0.9", cy="1 nF"), dict(l="1 mH", k="-0.1", cy="1 nF"),
    dict(l="1 mH", k="1.01", cy="1 nF"), dict(l="1 mH", k="0.9", cy="0 nF"), dict(l="1 mH", k="0.9", cy="1 nF", rs="0 ohm"),
    dict(l="1 mH", k="0.9", cy="1 nF", rl="0 ohm"), dict(l="1 mH", k="0.9", cy="1 nF", cx="-1 nF"),
    dict(l="1 mH", k="0.9", cy="1 nF", rw="-1 ohm"), dict(l="1 mH", k="0.9", cy="1 nF", f="0 Hz"),
])
def test_entradas_invalidas(kw):
    with pytest.raises(EntradaInvalida):
        calc_filtro_modo_comun(**kw)
