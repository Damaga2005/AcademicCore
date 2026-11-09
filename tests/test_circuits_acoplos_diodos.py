# SPDX-License-Identifier: MIT
"""L4/L5 (2026-11-09): diodos con bobinas acopladas en el transitorio.

Antes «no lineales con acoplos» no tenía camino (`solve_transitorio_acoplado` solo
llamaba al lineal). Ahora, con `modelos`, cada tramo va por `solve_con_diodos`
sobre el equivalente por modos (lineal: bobinas de modo y transformadores ideales).
Defecto corregido de paso: `tramos._mapea` pedía la corriente de cada componente a
la solución DC y un T (dos corrientes) no la tiene: KeyError.

Red: primario V1–R1(2 Ω)–L1(1 H) a masa; secundario L2(2 H) de b a masa, diodo
ideal b→c y R2(3 Ω) de c a masa; M = 1 H. Con i1, i2 las corrientes de pin 1 a 2:

* diodo ON (i_D = −i2 ≥ 0, v_b = −3·i2): x' = A·x + b con A = [[−4, 3], [2, −3]],
  b = (2·Vs, −Vs) (polos −1 y −6);
* diodo OFF (i2 = 0, v_b = M·i1' ≤ 0): i1' = Vs − 2·i1.

Oráculo **independiente**: esa EDO de dos estados con la exponencial de matriz de
mpmath (40 cifras) y el cambio ON→OFF por `findroot` sobre i2(t) = 0; no usa el
equivalente por modos, ni Laplace, ni el MNA del motor.

No cubre: el lector SPICE con D y K a la vez (pasa por otro sitio), la UI; el
coste: cada tramo lleva además el contraste con `solve_transient` a 50 cifras
(por eso los tramos son cortos aquí).
"""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import acoplos as A
from academic_core.domain.circuits.circuits import transitorio as T
from academic_core.domain.circuits.circuits.pasos import Traza
from academic_core.domain.circuits.circuits.tramos import ModeloDiodo
from academic_core.domain.circuits.mna.errors import UnsupportedElementError
from academic_core.domain.circuits.units import parse_quantity as q

mp = pytest.importorskip("mpmath")
F = Fraction
MUT = [("L1", "L2", F(1))]
IDEAL = {"D1": ModeloDiodo("D1", "IDEAL", F(0))}


@pytest.fixture(autouse=True)
def _cifras():
    with mp.workdps(40):
        yield


def red(v, invertido=False):
    c = Circuit("kd")
    c.add(Component("V1", "V", q(f"{v} V"), {"+": "s", "-": "0"}))
    c.add(Component("R1", "R", q("2 ohm"), {"1": "s", "2": "a"}))
    c.add(Component("L1", "L", q("1 H"), {"1": "a", "2": "0"}))
    c.add(Component("L2", "L", q("2 H"), {"1": "b", "2": "0"}))
    pines = {"A": "c", "K": "b"} if invertido else {"A": "b", "K": "c"}
    c.add(Component("D1", "D", None, pines))
    c.add(Component("R2", "R", q("3 ohm"), {"1": "c", "2": "0"}))
    return c


def _on(x0, vs, t):
    a = mp.matrix([[-4, 3], [2, -3]])
    xe = -(a ** -1) * mp.matrix([2 * vs, -vs])
    return xe + mp.expm(a * t) * (x0 - xe)


def _off(x0, vs, t):
    return mp.matrix([vs / 2 + (x0[0] - mp.mpf(vs) / 2) * mp.exp(-2 * t), 0])


def oraculo(tramos, x0, muestras):
    """[(t_ini, t_fin, Vs)], x0 = (i1, i2) → {t: (i1, i2)} (diodo ideal b→c)."""
    x, out = mp.matrix(x0), {}
    for a, b, vs in tramos:
        a, b, t = mp.mpf(a), mp.mpf(b), mp.mpf(a)
        while t < b:
            on = x[1] < 0 or (x[1] == 0 and vs - 2 * x[0] > 0)   # v_b = M·i1' (OFF)
            f = _on if on else _off
            fin = b
            if on and _on(x, vs, b - t)[1] > 0:
                fin = t + mp.findroot(lambda s: _on(x, vs, s)[1],
                                      (mp.mpf("1e-9"), b - t), solver="anderson")
            for m in muestras:
                m = mp.mpf(m)
                if t < m <= fin or (m == t == a and m not in out):
                    out[m] = f(x, vs, m - t)
            x, t = f(x, vs, fin - t), fin
            if on and fin < b:
                x[1] = mp.mpf(0)
    return out


def _cerca(s, ref_mp, tol="1e-20"):
    for t, v in ref_mp.items():
        got = mp.mpf(str(s.evalua(Decimal(str(t)))))
        assert abs(got - v) < mp.mpf(tol) * max(1, abs(v)), (float(t), got, v)


@pytest.mark.slow
def test_rectificador_acoplado_conmuta_y_coincide_con_la_edo():
    """10 V en [0, 1] (diodo ON todo el tramo) y 0 V en [1; 1,4]: i2 cruza 0 hacia
    t ≈ 1,0912 y el diodo pasa a OFF; i1 sigue con τ = 1/2."""
    tramos = [T.Tramo(red(10), F(0), F(1)), T.Tramo(red(0), F(1), F("1.4"))]
    est = T.EstadoInicial("valores", valores={"L1": 0, "L2": 0})
    muestras = ("0.3", "0.9", "1.05", "1.2", "1.4")
    ref = oraculo([(0, 1, 10), (1, "1.4", 0)], (0, 0), muestras)
    traza = Traza()
    s1 = A.solve_transitorio_acoplado(tramos, "L1", MUT, est, traza, modelos=IDEAL)
    _cerca(s1, {t: x[0] for t, x in ref.items()})
    s2 = A.solve_transitorio_acoplado(tramos, "L2", MUT, est, modelos=IDEAL)
    _cerca(s2, {t: x[1] for t, x in ref.items()})
    # el cambio sale en la traza y no se rotula como exacto (bisección)
    assert any("'D1': 'OFF'" in p.regla for p in traza.pasos)
    estados = [tr.estados for m in s2.modos.values() for tr in m.tramos]
    assert {"D1": "ON"} in estados and {"D1": "OFF"} in estados
    assert not s2.exacto


def test_diodo_al_reves_no_conduce_y_el_primario_es_un_rl_sin_acoplo():
    """Metamórfica: con el diodo b←c (siempre OFF) i2 = 0 y L1 es un RL con τ = 1/2."""
    tramos = [T.Tramo(red(10, invertido=True), F(0), F("0.8"))]
    est = T.EstadoInicial("valores", valores={"L1": 0, "L2": 0})
    s1 = A.solve_transitorio_acoplado(tramos, "L1", MUT, est, modelos=IDEAL)
    s2 = A.solve_transitorio_acoplado(tramos, "L2", MUT, est, modelos=IDEAL)
    for t in ("0.1", "0.5", "0.8"):
        i1 = 5 * (1 - mp.exp(-2 * mp.mpf(t)))
        assert abs(mp.mpf(str(s1.evalua(Decimal(t)))) - i1) < mp.mpf("1e-30"), t
        assert abs(mp.mpf(str(s2.evalua(Decimal(t))))) < mp.mpf("1e-30"), t


def test_corriente_inicial_en_el_secundario_se_apaga_sola():
    """Sin fuente y con i2(0) = −1 A (el diodo lleva 1 A): ON hasta i2 = 0 y luego
    OFF; la corriente de un modo (m0 = i1 + i2) contra la EDO."""
    tramos = [T.Tramo(red(0), F(0), F("0.6"))]
    est = T.EstadoInicial("valores", valores={"L1": 0, "L2": -1})
    ref = oraculo([(0, "0.6", 0)], (0, -1), ("0.02", "0.2", "0.6"))
    eq = A.equivalente_acoplado(red(0), MUT)
    s = A.solve_transitorio_acoplado(tramos, eq.modos[0], MUT, est, modelos=IDEAL)
    _cerca(s, {t: x[0] + x[1] for t, x in ref.items()})


def test_diodos_sin_modelos_no_se_resuelven_en_silencio():
    tramos = [T.Tramo(red(10), F(0), F(1))]
    est = T.EstadoInicial("valores", valores={"L1": 0, "L2": 0})
    # sin modelos va al lineal, que rehúsa el D (no lo trata como un hueco)
    with pytest.raises(UnsupportedElementError, match="D1"):
        A.solve_transitorio_acoplado(tramos, "L1", MUT, est)


def test_dc_con_diodo_de_shockley_y_acoplo_cumple_kvl_y_la_ecuacion_del_diodo():
    """En DC las M no cuentan (i' = 0) y el diodo va por el Newton de CI-9: se
    contrasta con KVL de la malla y con i = Is·(e^{v/(n·Vt)} − 1) a mano."""
    c = Circuit("dc")
    c.add(Component("V1", "V", q("10 V"), {"+": "s", "-": "0"}))
    c.add(Component("R1", "R", q("2 ohm"), {"1": "s", "2": "a"}))
    c.add(Component("L1", "L", q("1 H"), {"1": "a", "2": "b"}))
    c.add(Component("L2", "L", q("2 H"), {"1": "b", "2": "d"}))
    c.add(Component("D1", "D", None, {"A": "d", "K": "e"},
                    {"Is": q("1e-14 A"), "Vt": q("0.025 V"), "n": q("1")}))
    c.add(Component("R2", "R", q("3 ohm"), {"1": "e", "2": "0"}))
    o = A.solve_dc_acoplada(c, MUT)
    vd, ve = mp.mpf(str(o.tension("d"))), mp.mpf(str(o.tension("e")))
    i = ve / 3
    assert abs(10 - 2 * i - (vd - ve) - ve) < mp.mpf("1e-25")          # KVL (L en corto)
    # el Newton de CI-9 para en ~10⁻¹⁶ relativo (medido: 3,5·10⁻¹⁶ A en 1,84 A)
    assert abs(mp.mpf("1e-14") * (mp.exp((vd - ve) / mp.mpf("0.025")) - 1) - i) \
        < mp.mpf("1e-12") * i
