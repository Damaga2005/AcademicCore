# SPDX-License-Identifier: MIT
"""CI-36: fuentes equivalentes, superfluos, op-amp con saturación, zener y ZIR/ZSR (CCE-04/14/17, AC-26).

Oráculos independientes: aritmética de libro, scipy.integrate.solve_ivp y numpy.
"""
from decimal import Decimal

import numpy as np
import pytest
from scipy.integrate import solve_ivp

from academic_core.domain.engineering.circuits import circuitos_basicos as b
from academic_core.domain.engineering.circuits.contrato import VERIFICADO, EntradaInvalida

F = float


def v(r, k):
    x = r.valor[k]
    return F(x) if isinstance(x, Decimal) else x


# --- CCE-04 -----------------------------------------------------------------------------
def test_fuente_equivalente_ida_y_vuelta():
    a = b.calc_fuente_equivalente("V", "10 V", "2 kohm")
    assert a.sello.veredicto == VERIFICADO and v(a, "In") == pytest.approx(5e-3)
    n = b.calc_fuente_equivalente("I", "5 mA", "2 kohm")
    assert n.sello.veredicto == VERIFICADO and v(n, "Vth") == pytest.approx(10.0)
    for malo in (("X", "1 V", "1 ohm"), ("V", "1 V", "0 ohm")):
        with pytest.raises(EntradaInvalida):
            b.calc_fuente_equivalente(*malo)


def test_superfluos_carga_igual_potencia_distinta():
    s = b.calc_elemento_superfluo("serie_I", "2 mA", "1 kohm", "3 kohm", "500 ohm")
    assert s.sello.veredicto == VERIFICADO
    assert v(s, "V_carga") == pytest.approx(2e-3 * 750.0)         # I·(R∥RL)
    assert abs(v(s, "potencia_fuente")) > abs(v(s, "potencia_fuente_sin"))   # la fuente sí se entera de Rs
    p = b.calc_elemento_superfluo("paralelo_V", "5 V", "1 kohm", "3 kohm", "500 ohm")
    assert p.sello.veredicto == VERIFICADO
    assert v(p, "V_carga") == pytest.approx(5 * 3 / 4)
    assert abs(v(p, "potencia_fuente")) > abs(v(p, "potencia_fuente_sin"))
    with pytest.raises(EntradaInvalida):
        b.calc_elemento_superfluo("otro", "1 V", "1 ohm", "1 ohm", "1 ohm")


# --- CCE-14 -----------------------------------------------------------------------------
def test_opamp_lineal_y_saturacion():
    inv = b.calc_opamp_caracteristica("inversor", "1 kohm", "10 kohm", "12 V")
    assert inv.sello.veredicto == VERIFICADO
    assert v(inv, "ganancia") == pytest.approx(-10) and v(inv, "lineal_hasta") == pytest.approx(1.2)
    ni = b.calc_opamp_caracteristica("no_inversor", "1 kohm", "10 kohm", "12 V")
    assert v(ni, "ganancia") == pytest.approx(11) and v(ni, "lineal_hasta") == pytest.approx(12 / 11)


@pytest.mark.parametrize("cfg,r1,r2,bajo,alto", [
    ("schmitt_inversor", "10 kohm", "1 kohm", -12 / 11, 12 / 11),
    ("schmitt_no_inversor", "10 kohm", "100 kohm", -1.2, 1.2)])
def test_schmitt_umbrales_y_oraculo_de_punto_fijo(cfg, r1, r2, bajo, alto):
    r = b.calc_opamp_caracteristica(cfg, r1, r2, "12 V")
    assert r.sello.veredicto == VERIFICADO
    assert v(r, "umbral_bajo") == pytest.approx(bajo) and v(r, "umbral_alto") == pytest.approx(alto)
    assert v(r, "histeresis") == pytest.approx(alto - bajo)
    # oráculo independiente de los umbrales: barrido numpy con memoria (histéresis) en ambos sentidos
    R1, R2 = F(Decimal(r1.split()[0])) * 1e3, F(Decimal(r2.split()[0])) * 1e3

    def sube(vi_grid, vo0):
        vo, salida = vo0, []
        for vi in vi_grid:
            vplus = (R2 / (R1 + R2)) * vo if cfg == "schmitt_inversor" else (vi * R2 + vo * R1) / (R1 + R2)
            dif = vplus - vi if cfg == "schmitt_inversor" else vplus
            nuevo = 12.0 if dif > 0 else -12.0
            vo = nuevo
            salida.append(vo)
        return salida
    grid = np.linspace(-3, 3, 6001)
    ida = sube(grid, 12.0 if cfg == "schmitt_inversor" else -12.0)
    vuelta = sube(grid[::-1], -12.0 if cfg == "schmitt_inversor" else 12.0)
    cambio_ida = grid[np.argmax(np.diff(ida) != 0)] if np.any(np.diff(ida) != 0) else None
    cambio_vuelta = grid[::-1][np.argmax(np.diff(vuelta) != 0)] if np.any(np.diff(vuelta) != 0) else None
    assert cambio_ida is not None and cambio_vuelta is not None and cambio_ida != cambio_vuelta
    for c in (cambio_ida, cambio_vuelta):
        assert min(abs(c - bajo), abs(c - alto)) <= 0.0021        # paso de la malla = 0,001
    assert abs(abs(cambio_ida - cambio_vuelta) - (alto - bajo)) <= 0.0021


def test_opamp_dominio():
    for malo in (("x", "1 kohm", "1 kohm", "12 V"), ("inversor", "0 ohm", "1 kohm", "12 V"),
                 ("inversor", "1 kohm", "1 kohm", "0 V")):
        with pytest.raises(EntradaInvalida):
            b.calc_opamp_caracteristica(*malo)


# --- CCE-17 -----------------------------------------------------------------------------
@pytest.mark.parametrize("vs,vo,estado", [("20 V", 5.1, "ruptura"), ("2 V", 4 / 3, "corte"),
                                          ("-5 V", -0.7, "directa"), ("0 V", 0.0, "corte")])
def test_zener_tres_estados(vs, vo, estado):
    r = b.calc_zener_tres_estados(vs, "1 kohm", "2 kohm", "5.1 V")
    assert r.sello.veredicto == VERIFICADO and r.valor["estado"] == estado
    assert v(r, "Vo") == pytest.approx(vo)


def test_zener_umbrales_exactos_y_corriente():
    r = b.calc_zener_tres_estados("20 V", "1 kohm", "2 kohm", "5.1 V")
    assert v(r, "umbral_ruptura") == pytest.approx(5.1 * 1.5) and v(r, "umbral_directa") == pytest.approx(-0.7 * 1.5)
    assert v(r, "Iz") == pytest.approx((20 - 5.1) / 1e3 - 5.1 / 2e3)
    # en el umbral exacto la corriente zener es 0 (frontera): se clasifica como ruptura con I_z = 0
    lim = b.calc_zener_tres_estados("7.65 V", "1 kohm", "2 kohm", "5.1 V")
    assert abs(v(lim, "Iz")) < 1e-15 and lim.sello.veredicto == VERIFICADO
    for malo in (("1 V", "0 ohm", "1 kohm", "5 V"), ("1 V", "1 kohm", "1 kohm", "-1 V")):
        with pytest.raises(EntradaInvalida):
            b.calc_zener_tres_estados(*malo)


# --- AC-26 ------------------------------------------------------------------------------
def _scipy_vc(R, L, C, V0, vc0, il0, t):
    f = lambda _t, y: [y[1] / C, (V0 - R * y[1] - y[0]) / L]
    s = solve_ivp(f, (0, t), [vc0, il0], rtol=1e-12, atol=1e-14, method="DOP853")
    return s.y[0, -1]


@pytest.mark.parametrize("R,esp", [(0, "no amortiguado"), (1, "subamortiguado"), (2, "críticamente amortiguado"),
                                   (5, "sobreamortiguado")])
def test_zir_zsr_los_cuatro_regimenes(R, esp):
    r = b.calc_zir_zsr(f"{R} ohm", "1 H", "1 F", "10 V", "3 V", "1 A", "2 s")
    assert r.sello.veredicto == VERIFICADO and r.valor["amortiguamiento"] == esp
    assert v(r, "total") == pytest.approx(_scipy_vc(R, 1, 1, 10, 3, 1, 2), rel=1e-8)
    assert v(r, "ZIR") + v(r, "ZSR") == pytest.approx(v(r, "total"), rel=1e-12)


def test_zir_zsr_cada_parte_por_separado():
    r = b.calc_zir_zsr("1 ohm", "1 H", "1 F", "10 V", "3 V", "1 A", "3 s")
    assert v(r, "ZIR") == pytest.approx(_scipy_vc(1, 1, 1, 0, 3, 1, 3), rel=1e-8)       # fuente apagada
    assert v(r, "ZSR") == pytest.approx(_scipy_vc(1, 1, 1, 10, 0, 0, 3), rel=1e-8)      # estado nulo
    # t = 0: ZIR(0) = v_C(0), ZSR(0) = 0 (continuidad)
    c = b.calc_zir_zsr("1 ohm", "1 H", "1 F", "10 V", "3 V", "1 A", "0 s")
    assert v(c, "ZIR") == pytest.approx(3.0) and v(c, "ZSR") == pytest.approx(0.0, abs=1e-12)


def test_zir_zsr_dominio_y_asintota():
    for malo in (("1 ohm", "0 H", "1 F", "1 V", "0 V", "0 A", "1 s"), ("-1 ohm", "1 H", "1 F", "1 V", "0 V", "0 A", "1 s"),
                 ("1 ohm", "1 H", "1 F", "1 V", "0 V", "0 A", "-1 s")):
        with pytest.raises(EntradaInvalida):
            b.calc_zir_zsr(*malo)
    lejos = b.calc_zir_zsr("2 ohm", "1 H", "1 F", "10 V", "3 V", "1 A", "40 s")      # régimen permanente → V0
    assert v(lejos, "total") == pytest.approx(10.0, abs=1e-9) and abs(v(lejos, "ZIR")) < 1e-9
