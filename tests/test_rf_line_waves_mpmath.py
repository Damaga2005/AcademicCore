# SPDX-License-Identifier: MIT
"""CI-RF-04: ondas, tabla de potencias y balance de una línea con pérdidas.

Oráculo independiente con `mpmath` (40 dígitos), sin código común con
`rf/line_waves.py`:

- Contorno: se resuelve con `mpmath.lu_solve` el sistema
  ``[V_in, I_in] = ABCD·[V_L, I_L]``, ``V_g = Z_g·I_in + V_in`` y la ecuación de
  la carga (``V_L = Z_L·I_L``; ``I_L = 0`` en abierto; ``V_L = 0`` en corto).
- Pérdida en la línea: integral numérica ``∫₀ˡ ½(R|I(d)|² + G|V(d)|²) dd``
  (disipación en R y G por unidad de longitud), no la resta ``P_in − P_L``.

Alcance: línea RLGC con R, G ≥ 0, cargas impedancia / abierto / corto /
adaptada, Z_g con Re ≥ 0, fasores de pico. No cubre líneas con Z0 complejo en
el porcentaje reflejado, ni Z_in infinita (se comprueba que falla cerrado).
"""

from __future__ import annotations

from decimal import Decimal as D

import mpmath as mp
import pytest

from academic_core.domain.engineering.control.errors import ControlError
from academic_core.domain.engineering.math import DecimalComplex as Z
from academic_core.domain.engineering.rf.line_waves import line_power_balance
from academic_core.domain.engineering.rf.lines import (
    LineRLGC,
    LineZGamma,
    PropagationConstant,
    load_impedance,
    load_matched,
    load_open,
    load_short,
)

mp.mp.dps = 40
TOL = mp.mpf("1e-25")


def _c(z: Z) -> mp.mpc:
    return mp.mpc(mp.mpf(str(z.re)), mp.mpf(str(z.im)))


def _z(re, im=0) -> Z:
    return Z(D(str(re)), D(str(im)))


def _cerca(obtenido, esperado, tol=TOL) -> bool:
    return abs(obtenido - esperado) <= tol * max(abs(esperado), mp.mpf("1e-30"))


LINEAS = {
    "con_perdidas": LineRLGC(D("0.8"), D("250e-9"), D("2e-3"), D("100e-12"), D("5"), D("100e6")),
    "pocas_perdidas": LineRLGC(D("0.05"), D("250e-9"), D("1e-5"), D("100e-12"), D("3.7"), D("100e6")),
    "muchas_perdidas": LineRLGC(D("5"), D("250e-9"), D("2e-2"), D("100e-12"), D("4"), D("100e6")),
    "sin_perdidas": LineRLGC(D("0"), D("250e-9"), D("0"), D("100e-12"), D("1.234"), D("100e6")),
}
CARGAS = {
    "100": load_impedance(_z(100)),
    "compleja": load_impedance(_z(30, -45)),
    "inductiva": load_impedance(_z(5, 80)),
    "corto": load_short(),
    "abierto": load_open(),
}
GENERADORES = {"real": (_z(10), _z(50)), "compleja": (_z(3, 4), _z(20, 30)), "casi_ideal": (_z(1), _z("0.001"))}


def _oraculo(linea: LineRLGC, carga, vg: Z, zg: Z):
    w = 2 * mp.pi * mp.mpf(str(linea.frequency))
    r, l, g, cc = (mp.mpf(str(x)) for x in (linea.r, linea.l_per_m, linea.g, linea.c))
    zs, ys = r + 1j * w * l, g + 1j * w * cc
    z0, gam = mp.sqrt(zs / ys), mp.sqrt(zs * ys)
    largo = mp.mpf(str(linea.length))

    def abcd(d):
        ch, sh = mp.cosh(gam * d), mp.sinh(gam * d)
        return mp.matrix([[ch, z0 * sh], [sh / z0, ch]])

    m = abcd(largo)
    vgc, zgc = _c(vg), _c(zg)
    # incógnitas x = [V_L, I_L, V_in, I_in]
    filas = [
        [m[0, 0], m[0, 1], -1, 0],      # V_in = A V_L + B I_L
        [m[1, 0], m[1, 1], 0, -1],      # I_in = C V_L + D I_L
        [0, 0, 1, zgc],                 # V_in + Z_g I_in = V_g
    ]
    rhs = [0, 0, vgc]
    if carga.kind == "open":
        filas.append([0, 1, 0, 0])
    elif carga.kind == "short":
        filas.append([1, 0, 0, 0])
    else:
        zl = _c(carga.impedance if carga.kind == "impedance" else carga.reference)
        filas.append([1, -zl, 0, 0])
    rhs.append(0)
    v_l, i_l, v_in, i_in = mp.lu_solve(mp.matrix(filas), mp.matrix(rhs))

    def v_i(d):
        ch, sh = mp.cosh(gam * d), mp.sinh(gam * d)
        return v_l * ch + z0 * i_l * sh, i_l * ch + v_l / z0 * sh

    def disipada(d):
        v, i = v_i(d)
        return (r * abs(i) ** 2 + g * abs(v) ** 2) / 2

    p_line = mp.quad(disipada, mp.linspace(0, largo, 9))
    return {
        "v_l": v_l, "i_l": i_l, "v_in": v_in, "i_in": i_in,
        "p_line": p_line,
        "p_load": mp.re(v_l * mp.conj(i_l)) / 2,
        "p_in": mp.re(v_in * mp.conj(i_in)) / 2,
        "p_zg": abs(i_in) ** 2 * mp.re(zgc) / 2,
        "p_gen": mp.re(vgc * mp.conj(i_in)) / 2,
    }


@pytest.mark.parametrize("gen", list(GENERADORES))
@pytest.mark.parametrize("carga", list(CARGAS))
@pytest.mark.parametrize("linea", list(LINEAS))
def test_ondas_y_potencias_coinciden_con_el_oraculo_independiente(linea, carga, gen):
    ln, cg = LINEAS[linea], CARGAS[carga]
    vg, zg = GENERADORES[gen]
    b = line_power_balance(ln, cg, vg, zg)
    assert b.status == "FINITE", b
    o = _oraculo(ln, cg, vg, zg)
    assert _cerca(_c(b.at_load.v_total), o["v_l"], mp.mpf("1e-22")), "V(0)"
    assert _cerca(_c(b.at_load.i_total), o["i_l"], mp.mpf("1e-22")), "I(0)"
    assert _cerca(_c(b.v_in), o["v_in"], mp.mpf("1e-22")), "V_in"
    assert _cerca(_c(b.at_input.v_total), o["v_in"], mp.mpf("1e-22")), "V(l)"
    assert _cerca(_c(b.at_input.i_total), o["i_in"], mp.mpf("1e-22")), "I(l)"
    escala = max(abs(o["p_gen"]), mp.mpf("1e-30"))
    for k in ("p_load", "p_in", "p_zg", "p_gen", "p_line"):
        valor = mp.mpf(str(getattr(b, k)))
        assert abs(valor - o[k]) <= escala * mp.mpf("1e-20"), (k, valor, o[k])
    # balance: P_gen = P_Zg + P_línea + P_carga
    assert abs(mp.mpf(str(b.p_gen)) - mp.mpf(str(b.p_zg)) - mp.mpf(str(b.p_line))
               - mp.mpf(str(b.p_load))) <= escala * mp.mpf("1e-20")
    assert abs(mp.mpf(str(b.residuo_balance))) <= escala * mp.mpf("1e-20")


@pytest.mark.parametrize("carga", ["100", "compleja", "inductiva"])
def test_porcentajes_suman_100_y_la_linea_pasiva_no_entrega_mas_de_lo_que_recibe(carga):
    b = line_power_balance(LINEAS["con_perdidas"], CARGAS[carga], _z(10), _z(50))
    assert abs(b.pct_entregada + b.pct_disipada_linea - 100) < D("1e-20")
    assert 0 < b.pct_entregada < 100 and b.pct_disipada_linea > 0
    assert b.p_load > 0 and b.p_line > 0


def test_sin_perdidas_no_hay_potencia_en_la_linea_y_se_entrega_p_mas_por_uno_menos_gamma2():
    ln = LINEAS["sin_perdidas"]
    b = line_power_balance(ln, load_impedance(_z(100)), _z(10), _z(50))
    assert abs(b.p_line) < D("1e-30")
    assert abs(b.pct_disipada_linea) < D("1e-20")
    g2 = mp.mpf(1) / 9    # ((100−50)/(100+50))²
    assert abs(mp.mpf(str(b.pct_reflejada_en_carga)) - 100 * g2) < mp.mpf("1e-20")
    # P_L = P⁺(1−|Γ|²) con P⁺ = ½|V⁺(0)|²/Z0
    p_mas = mp.mpf(str(b.at_load.v_inc.squared_modulus())) / (2 * 50)
    assert abs(mp.mpf(str(b.p_load)) - p_mas * (1 - g2)) <= abs(p_mas) * mp.mpf("1e-20")


def test_carga_adaptada_no_refleja_y_las_ondas_reflejadas_son_cero():
    ln = LINEAS["con_perdidas"]
    z0 = ln.characteristic_impedance()
    b = line_power_balance(ln, load_matched(z0), _z(10), _z(50))
    assert b.gamma_load.is_zero_exact()
    assert b.at_load.v_ref.is_zero_exact() and b.at_input.v_ref.is_zero_exact()
    assert b.pct_reflejada_en_carga is None      # Z0 complejo: no está definido
    # con Z0 real el porcentaje reflejado se da, y es 0
    real = LineZGamma(_z(50), PropagationConstant(D("0.05"), D("2")), D("3"))
    r = line_power_balance(real, load_matched(_z(50)), _z(10), _z(50))
    assert r.pct_reflejada_en_carga == 0


def test_abierto_y_corto_no_entregan_potencia_a_la_carga():
    for carga in (load_open(), load_short()):
        b = line_power_balance(LINEAS["con_perdidas"], carga, _z(10), _z(50))
        assert abs(b.p_load) < D("1e-30")
        assert b.p_line > 0          # toda la potencia que entra se queda en la línea
        assert abs(b.pct_disipada_linea - 100) < D("1e-20")


def test_longitud_cero_la_entrada_es_la_carga():
    ln = LineRLGC(D("0.8"), D("250e-9"), D("2e-3"), D("100e-12"), D("0"), D("100e6"))
    b = line_power_balance(ln, load_impedance(_z(100)), _z(10), _z(50))
    assert abs(b.p_line) < D("1e-30")
    assert abs(b.at_input.v_total.re - b.at_load.v_total.re) < D("1e-30")
    assert abs(b.at_input.i_total.im - b.at_load.i_total.im) < D("1e-30")


def test_la_pasividad_de_la_linea_se_conserva_para_barrido_de_longitudes():
    # la potencia disipada crece de forma monótona con la longitud (tendencia
    # física, comprobada en 8 puntos; no sustituye al oráculo de arriba)
    previo = D(-1)
    for largo in ("0", "0.5", "1", "2", "3", "4", "6", "8"):
        ln = LineRLGC(D("0.8"), D("250e-9"), D("2e-3"), D("100e-12"), D(largo), D("100e6"))
        b = line_power_balance(ln, load_impedance(_z(100)), _z(10), _z(50))
        assert b.p_line >= previo - D("1e-30")
        previo = b.p_line


def test_z0_complejo_no_da_porcentaje_reflejado_porque_no_esta_definido_de_forma_unica():
    b = line_power_balance(LINEAS["muchas_perdidas"], load_impedance(_z(100)), _z(10), _z(50))
    assert b.status == "FINITE"
    assert b.pct_reflejada_en_carga is None


def test_zin_infinita_y_denominador_cero_fallan_cerrado():
    ln = LineZGamma(_z(50), PropagationConstant(D("0.1"), D("1")), D("0"))
    b = line_power_balance(ln, load_open(), _z(10), _z(50))
    assert b.status == "INFINITE" and b.p_gen is None
    with pytest.raises(ControlError):
        b.require_finite()
    corto0 = line_power_balance(ln, load_short(), _z(10), _z(0))
    assert corto0.status == "SINGULAR" and corto0.p_gen is None


def test_entradas_invalidas_se_rechazan():
    ln = LINEAS["con_perdidas"]
    with pytest.raises(ControlError):
        line_power_balance(ln, CARGAS["100"], _z(10), _z(-5))
    with pytest.raises(ControlError):
        line_power_balance(ln, CARGAS["100"], 10, _z(50))
    with pytest.raises(ControlError):
        line_power_balance(ln, CARGAS["100"], _z(10), "50")
