# SPDX-License-Identifier: MIT
"""CI-AN-49: ruido a la salida del LDO (``ldo.ruido_ldo``).

Oráculo independiente del módulo: el circuito de pequeña señal escrito **a mano** en ``mpmath``
como sistema nodal completo (nudos ``o``, ``k`` = entre ESR y C, ``fb``, ``y`` = polo del
amplificador de error, ``g`` = puerta), con cada fuente inyectada donde está físicamente. La
tensión eficaz se integra con ``mp.quad`` adaptativo en ``ln f``, que es otra cuadratura distinta
de la Gauss-Legendre por décadas que usan el módulo y ``analiza_ruido``. Además:

* límite de baja frecuencia: densidad → ``(1 + R1/R2)·√(e_ref² + e_ea²)`` más el divisor, escrito
  aparte (``|T| ≫ 1``);
* metamórficas: duplicar ``e_ref`` cuadruplica su contribución; con ``R1 = 0⁺`` no hay ganancia de
  ruido; la esquina 1/f añade ``e_ref²·fc·ln(f_hi/f_lo)·(1/β)²`` cuando el lazo es plano en la
  banda;
* fallo cerrado: un lazo inestable se rechaza; entradas inválidas.

Alcance: pequeña señal, fuentes no correlacionadas, op-amp de error con un polo, polo de puerta,
canal del paso ``4kT·γ·gm`` (sin flicker del paso), sin ruido de la entrada ni condensador de
reducción de ruido. Sin caso oficial resuelto (regla 11): no se encontró un ejercicio publicado
con solución.
"""

from __future__ import annotations

from decimal import Decimal

import mpmath as mp
import pytest

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.ldo import ruido_ldo

mp.mp.dps = 30
KB = mp.mpf("1.380649e-23")
BASE = dict(aea="1000", fea="10e3", gmp="0.1", ro_paso="10000", rl="100", cout="1e-6", esr="1",
            r1="10000", r2="10000", fp2="1e6")


def m(x):
    return mp.mpf(str(x))


def psd_oraculo(p, er, fcr, ea, gam, T, f):
    """Lista de densidades (V²/Hz) en o por fuente, por nodal completo a mano."""
    A, fa, g, rop, RL, C, E, R1, R2, f2 = (m(p[k]) for k in
                                           ("aea", "fea", "gmp", "ro_paso", "rl", "cout", "esr", "r1", "r2", "fp2"))
    s = mp.mpc(0, 2 * mp.pi * f)
    wa, w2 = 2 * mp.pi * fa, 2 * mp.pi * f2

    def resuelve(vn=0, i_o=0, i_f=0, v_esr=0):
        # x = [o, k, fb, y, g]
        M = mp.matrix(5, 5)
        b = mp.matrix(5, 1)
        # o: −gm·v_g − o/ro − o/RL − (o − k)/E − (o − fb)/R1 + i_o = 0   (v_esr en serie con E: o→k)
        M[0, 0] = -(1 / rop + 1 / RL + 1 / E + 1 / R1); M[0, 1] = 1 / E; M[0, 2] = 1 / R1; M[0, 4] = -g
        b[0] = -i_o - v_esr / E
        # k: (o − k − v_esr)/E − s·C·k = 0
        M[1, 0] = 1 / E; M[1, 1] = -(1 / E + s * C); b[1] = v_esr / E
        # fb: (o − fb)/R1 − fb/R2 + i_f = 0
        M[2, 0] = 1 / R1; M[2, 2] = -(1 / R1 + 1 / R2); b[2] = -i_f
        # y: y·(1 + s/wa) = A·(fb + vn)
        M[3, 3] = 1 + s / wa; M[3, 2] = -A; b[3] = A * vn
        # g: g·(1 + s/w2) = y
        M[4, 4] = 1 + s / w2; M[4, 3] = -1
        return mp.lu_solve(M, b)[0]
    a2 = lambda z: abs(z) ** 2
    tvn = a2(resuelve(vn=1))
    return [er ** 2 * (1 + (fcr / f if fcr else 0)) * tvn, ea ** 2 * tvn,
            4 * KB * T / R1 * a2(resuelve(i_o=-1, i_f=1)), 4 * KB * T / R2 * a2(resuelve(i_f=1)),
            4 * KB * T / RL * a2(resuelve(i_o=1)), 4 * KB * T * E * a2(resuelve(v_esr=1)),
            4 * KB * T * gam * g * a2(resuelve(i_o=1))]


NOMBRES = ["referencia", "amplificador de error", "R1", "R2", "RL", "ESR", "canal del paso"]

CASOS = [
    (BASE, "50e-9", "0", "20e-9", "0.6667", "300", "10", "100e3"),
    (dict(BASE, r1="30000", esr="2", cout="4.7e-6"), "30e-9", "100", "15e-9", "1", "330", "10", "1e5"),
    (dict(BASE, rl="20", gmp="0.5", ro_paso="2000"), "80e-9", "1000", "0", "0.6667", "300", "1", "1e6"),
]


@pytest.mark.parametrize("p,er,fcr,ea,gam,T,fl,fh", CASOS)
def test_ruido_ldo_contra_nodal_a_mano_y_mp_quad(p, er, fcr, ea, gam, T, fl, fh):
    r = ruido_ldo(**p, e_ref=er, fc_ref=fcr, e_ea=ea, gamma=gam, temperatura=T, f_lo=fl, f_hi=fh,
                  frecuencias=("1", "50", "3e3", "2e5"), por_decada=16)
    assert all(v[1] for v in r["verificacion"]), r["verificacion"]
    args = (m(er), m(fcr), m(ea), m(gam), m(T))
    for f, dens in r["densidad"]:
        ref = mp.sqrt(sum(psd_oraculo(p, *args, m(f))))
        assert abs(m(dens) / ref - 1) < mp.mpf("1e-20"), f
    # contribuciones integradas con mp.quad (adaptativo, en u = ln f, partido por décadas)
    a, b = mp.log(m(fl)), mp.log(m(fh))
    cortes = mp.linspace(a, b, int(mp.ceil((b - a) / mp.log(10))) + 1)
    contrib = dict((n, v) for n, v, _ in r["contribuciones"])
    total = 0
    for j, nombre in enumerate(NOMBRES):
        v2 = mp.quad(lambda u: psd_oraculo(p, *args, mp.e ** u)[j] * mp.e ** u, cortes)
        total += v2
        assert abs(m(contrib[nombre]) - v2) <= mp.mpf("1e-9") * max(v2, mp.mpf("1e-40")), nombre
    assert abs(m(r["total_rms"]) / mp.sqrt(total) - 1) < mp.mpf("1e-9")


def test_limite_de_baja_frecuencia_es_la_ganancia_de_ruido():
    r = ruido_ldo(**dict(BASE, r1="30000"), e_ref="50e-9", e_ea="20e-9", gamma="0",
                  frecuencias=("0.01",))
    dens = m(r["densidad"][0][1])
    gn = 1 + m(30000) / m(10000)
    # |T| ≫ 1: v_o = (1/β)·v_n; R1, R2 ven el divisor: R2 → (R1/R2)²·4kTR2, R1 → 4kTR1; RL y ESR ≈ 0
    kt = 4 * KB * 300
    ref = mp.sqrt(gn ** 2 * (m("50e-9") ** 2 + m("20e-9") ** 2) + kt * 30000 + kt * 10000 * 3 ** 2)
    assert abs(dens / ref - 1) < mp.mpf("1e-3")          # |T(0)| = 1000·0,1·~99·¼ ≈ 2500: error ~1e-3
    assert r["ganancia_ruido_dc"] == Decimal(4)


def test_metamorficas():
    a = ruido_ldo(**BASE, e_ref="50e-9")
    b = ruido_ldo(**BASE, e_ref="100e-9")
    ca, cb = (dict((n, v) for n, v, _ in x["contribuciones"]) for x in (a, b))
    assert abs(cb["referencia"] / ca["referencia"] - 4) < Decimal("1e-30")
    assert abs(cb["R1"] - ca["R1"]) <= Decimal("1e-40") * ca["R1"]
    # esquina 1/f: con el lazo plano en [1, 100] Hz añade e²·fc·ln(100)·(1/β)²
    sin = ruido_ldo(**BASE, e_ref="50e-9", e_ea="0", gamma="0", f_lo="1", f_hi="100")
    con = ruido_ldo(**BASE, e_ref="50e-9", fc_ref="200", e_ea="0", gamma="0", f_lo="1", f_hi="100")
    cs, cc = (dict((n, v) for n, v, _ in x["contribuciones"]) for x in (sin, con))
    extra = m(cc["referencia"] - cs["referencia"])
    esperado = m("50e-9") ** 2 * 200 * mp.log(100) * 4
    assert abs(extra / esperado - 1) < mp.mpf("2e-3")


def test_inestable_falla_cerrado_y_entradas_invalidas():
    with pytest.raises(EntradaInvalida, match="inestable"):
        ruido_ldo(**dict(BASE, esr="0.1"))
    for kw in (dict(e_ref="-1e-9"), dict(gamma="-1"), dict(temperatura="0"), dict(f_lo="10", f_hi="10"),
               dict(fc_ref="-1"), dict(por_decada=1)):
        with pytest.raises(EntradaInvalida):
            ruido_ldo(**BASE, **kw)
