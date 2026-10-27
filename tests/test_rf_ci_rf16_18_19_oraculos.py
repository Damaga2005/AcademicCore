"""CI-RF-16/18/19: lo que la matriz daba por «no verificado».

* CI-RF-18, círculos de estabilidad (``rf.margins.stability_circles``):
  el oráculo es la **definición** del borde, |Γ_in(Γ_L)| = 1, evaluada con
  numpy en puntos del círculo y a ambos lados de él.
* CI-RF-19, ``available_gain``/``power_gain``/``unilateral_gain`` y
  ``unilateral_figure_of_merit``: el oráculo resuelve con numpy el sistema
  lineal de ondas de potencia (fuente, red y carga) y mide potencias; no usa
  ninguna fórmula cerrada de ganancia.
* CI-RF-16, ``rf.multiport`` (recíproca, sin pérdidas, pasiva, adaptada):
  el oráculo es numpy (``SᴴS``, ``eigvalsh``) sobre redes construidas desde
  Z (reactiva ⇒ sin pérdidas; con R ⪰ 0 ⇒ pasiva).

Límites: numpy trabaja en doble precisión, así que el contraste es a ~1e-10;
las muestras son sembradas (no exhaustivas) dentro de los rangos del §21 del
spec para amplificadores de RF.
"""

from __future__ import annotations

from decimal import Decimal as D

import numpy as np
import pytest

from academic_core.domain.engineering.control.errors import ControlError
from academic_core.domain.engineering.math import DecimalComplex, make_context
from academic_core.domain.engineering.rf import margins as MG
from academic_core.domain.engineering.rf import multiport as MP
from academic_core.domain.engineering.rf import sparams as SP


def dc(z) -> DecimalComplex:
    z = complex(z)
    return DecimalComplex(D(repr(z.real)), D(repr(z.imag)))


def cx(z: DecimalComplex) -> complex:
    return complex(float(z.re), float(z.im))


def s_like(s11, s12, s21, s22) -> MG.SParametersLike:
    return MG.SParametersLike(dc(s11), dc(s12), dc(s21), dc(s22))


def _polar(rng, lo, hi):
    return rng.uniform(lo, hi) * np.exp(1j * rng.uniform(-np.pi, np.pi))


def muestras(seed: int, n: int):
    """S de transistor con los rangos del spec (§21, RF amplificadores)."""
    rng = np.random.default_rng(seed)
    for _ in range(n):
        yield (_polar(rng, 0.2, 0.9), _polar(rng, 0.0, 0.2), _polar(rng, 1.0, 6.0), _polar(rng, 0.2, 0.9))


# -- oráculo de ondas de potencia ---------------------------------------------


def ondas(S, gs, gl, bs=1.0):
    """Resuelve a1 = bs + Γs·b1, b = S·a, a2 = ΓL·b2 (incógnitas a1, a2, b1, b2)."""
    s11, s12, s21, s22 = S
    A = np.array([
        [1, 0, -gs, 0],
        [-s11, -s12, 1, 0],
        [-s21, -s22, 0, 1],
        [0, 1, 0, -gl],
    ], dtype=complex)
    a1, a2, b1, b2 = np.linalg.solve(A, np.array([bs, 0, 0, 0], dtype=complex))
    return a1, a2, b1, b2


def potencias(S, gs, gl):
    a1, a2, b1, b2 = ondas(S, gs, gl)
    p_l = abs(b2) ** 2 - abs(a2) ** 2
    p_in = abs(a1) ** 2 - abs(b1) ** 2
    p_avs = 1.0 / (1 - abs(gs) ** 2)
    return p_l, p_in, p_avs


def gamma_out_oraculo(S, gs):
    """Γ_out midiendo b2/a2 con la fuente apagada y Γs en la entrada."""
    s11, s12, s21, s22 = S
    # a1 = Γs·b1, b1 = s11 a1 + s12 a2, b2 = s21 a1 + s22 a2, a2 = 1
    A = np.array([[1, -gs, 0], [-s11, 1, 0], [-s21, 0, 1]], dtype=complex)
    a1, b1, b2 = np.linalg.solve(A, np.array([0, s12, s22], dtype=complex))
    return b2


def gamma_in_oraculo(S, gl):
    a1, a2, b1, b2 = ondas(S, 0.0, gl)
    return b1 / a1


# -- CI-RF-19: ganancias -------------------------------------------------------


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_ga_gp_gt_contra_potencias_medidas(seed):
    rng = np.random.default_rng(100 + seed)
    probadas = 0
    for S in muestras(seed, 40):
        gs, gl = _polar(rng, 0.0, 0.8), _polar(rng, 0.0, 0.8)
        s = s_like(*S)
        p_l, p_in, p_avs = potencias(S, gs, gl)
        gt = MG.transducer_gain(s, dc(gs), dc(gl))
        assert gt.status == "FINITE"
        assert float(gt.value) == pytest.approx(p_l / p_avs, rel=1e-9)
        # G_P = P_L / P_in, si la entrada es pasiva
        gp = MG.power_gain(s, dc(gl))
        if p_in > 0 and abs(gamma_in_oraculo(S, gl)) < 1 - 1e-9:
            assert gp.status == "FINITE"
            assert float(gp.value) == pytest.approx(p_l / p_in, rel=1e-8)
        # G_A = potencia disponible a la salida / disponible de la fuente:
        # se mide con la carga conjugada de Γ_out (máximo de G_T sobre Γ_L)
        g_out = gamma_out_oraculo(S, gs)
        ga = MG.available_gain(s, dc(gs))
        if abs(g_out) < 1 - 1e-9:
            p_l2, _p, p_avs2 = potencias(S, gs, np.conj(g_out))
            assert ga.status == "FINITE"
            assert float(ga.value) == pytest.approx(p_l2 / p_avs2, rel=1e-8)
            assert float(ga.value) >= float(gt.value) * (1 - 1e-12)
            probadas += 1
        else:
            assert ga.status == "UNSUPPORTED"
    assert probadas >= 10  # el muestreo no se queda vacío


def test_gamma_out_coincide_con_el_oraculo():
    for S in muestras(7, 20):
        gs = 0.3 - 0.2j
        got = MG.output_reflection_loaded(s_like(*S), dc(gs))
        assert cx(got) == pytest.approx(gamma_out_oraculo(S, gs), rel=1e-10, abs=1e-12)


def test_ga_y_gp_fallan_cerrado_con_puerta_activa():
    # |S22| > 1 con S12 = 0 ⇒ |Γ_out| = |S22| > 1: sin potencia disponible
    s = s_like(0.5, 0.0, 2.0, 1.2)
    assert MG.available_gain(s, dc(0.1)).status == "UNSUPPORTED"
    s = s_like(1.3, 0.0, 2.0, 0.5)
    assert MG.power_gain(s, dc(0.1)).status == "UNSUPPORTED"


def test_unilateral_igual_a_gt_si_s12_es_cero():
    rng = np.random.default_rng(5)
    for S in muestras(5, 20):
        S0 = (S[0], 0.0, S[2], S[3])
        gs, gl = _polar(rng, 0, 0.8), _polar(rng, 0, 0.8)
        u = MG.unilateral_gain(s_like(*S0), dc(gs), dc(gl))
        gt = MG.transducer_gain(s_like(*S0), dc(gs), dc(gl)).value
        assert abs(u.gtu - gt) <= gt * D("1e-40")
        p_l, _p, p_avs = potencias(S0, gs, gl)
        assert float(u.gtu) == pytest.approx(p_l / p_avs, rel=1e-9)
        assert float(u.g_device) == pytest.approx(abs(S[2]) ** 2, rel=1e-12)


def test_cota_unilateral_en_el_diseno_conjugado():
    """1/(1+U)² ≤ G_T/G_TU ≤ 1/(1−U)² con Γs = S11*, ΓL = S22* (su dominio)."""
    vistos = 0
    for S in muestras(11, 60):
        s = s_like(*S)
        fig = MG.unilateral_figure_of_merit(s)
        gs, gl = np.conj(S[0]), np.conj(S[3])
        ratio = potencias(S, gs, gl)[0] / potencias(S, gs, gl)[2] / float(
            MG.unilateral_gain(s, dc(gs), dc(gl)).gtu)
        assert ratio >= float(fig.lower) * (1 - 1e-12)
        if fig.upper is not None:
            assert ratio <= float(fig.upper) * (1 + 1e-12)
            vistos += 1
    assert vistos >= 30


def test_u_del_ejemplo_del_spec_y_dominio():
    # S11 = 0,5, S22 = 0,4, S21 = 2, S12 = 0,05: U = 0,02/(0,75·0,84) = 2/63
    fig = MG.unilateral_figure_of_merit(s_like(0.5, 0.05, 2, 0.4))
    assert abs(fig.u - make_context().divide(D(2), D(63))) < D("1e-45")
    with pytest.raises(ControlError):
        MG.unilateral_figure_of_merit(s_like(1.0, 0.05, 2, 0.4))


# -- CI-RF-18: círculos de estabilidad ----------------------------------------


def _gin(S, gl):
    s11, s12, s21, s22 = S
    return s11 + s12 * s21 * gl / (1 - s22 * gl)


def _gout(S, gs):
    s11, s12, s21, s22 = S
    return s22 + s12 * s21 * gs / (1 - s11 * gs)


@pytest.mark.parametrize("seed", [21, 22, 23])
def test_circulos_son_el_borde_y_el_lado_estable_es_correcto(seed):
    lados = {True: 0, False: 0}
    for S in muestras(seed, 40):
        load, source = MG.stability_circles(s_like(*S))
        for circ, f in ((load, _gin), (source, _gout)):
            assert circ.status == "CIRCLE"
            c, r = cx(circ.center), float(circ.radius)
            th = np.linspace(0, 2 * np.pi, 33)[:-1]
            borde = c + r * np.exp(1j * th)
            assert np.allclose(np.abs(f(S, borde)), 1.0, rtol=0, atol=1e-8)
            dentro = c + 0.9 * r * np.exp(1j * th)
            fuera = c + 1.1 * r * np.exp(1j * th)
            assert circ.stable_inside is not None
            estable, inestable = (dentro, fuera) if circ.stable_inside else (fuera, dentro)
            assert np.all(np.abs(f(S, estable)) < 1)
            assert np.all(np.abs(f(S, inestable)) > 1)
            lados[circ.stable_inside] += 1
    assert lados[True] > 0 and lados[False] > 0  # los dos casos aparecen


def test_ejemplo_del_spec_k3_circulos_fuera_de_la_carta():
    s = s_like(0.5, 0.05, 2, 0.4)
    assert MG.rollett_stability(s).k == D(3)
    load, source = MG.stability_circles(s)
    # incondicionalmente estable: el disco unidad entero queda en el lado estable
    for circ in (load, source):
        assert circ.stable_inside is False
        assert circ.center.modulus() - circ.radius > 1


def test_circulo_degenerado_en_recta_y_lado_indeciso():
    # S11 = 0 ⇒ Δ = −S12·S21; |S22| = |Δ| = 0,5 ⇒ borde de carga recto
    load, _src = MG.stability_circles(s_like(0, 0.5, 1, 0.5))
    assert load.status == "LINE" and load.center is None and load.stable_inside is None
    # |S11| = 1: el origen del plano de carga cae en el borde, no se decide
    load, _src = MG.stability_circles(s_like(1.0, 0.1, 2, 0.3))
    assert load.stable_inside is None and load.reason
    with pytest.raises(ControlError):
        MG.stability_circles(s_like(0.5, 0, 2, 0.4))  # unilateral: sin círculo
    with pytest.raises(ControlError):
        MG.available_gain(s_like(0.5, 0.05, 2, 0.4), 0.3)  # float rechazado


# -- CI-RF-16: multipuerto -----------------------------------------------------


def s_desde_z(Z):
    n = Z.shape[0]
    I = np.eye(n)
    return (Z - I) @ np.linalg.inv(Z + I)  # Z normalizada a Z0


def smatrix(S) -> MP.SMatrix:
    return MP.SMatrix(tuple(tuple(dc(v) for v in fila) for fila in S))


@pytest.mark.parametrize("n", [2, 3, 4, 6])
def test_reactiva_es_sin_perdidas_y_reciproca(n):
    rng = np.random.default_rng(n)
    X = rng.normal(size=(n, n))
    S = s_desde_z(1j * (X + X.T))
    p = MP.analyse(smatrix(S), tolerance=D("1e-12"))
    assert p.reciprocal and p.lossless and p.passive
    assert float(p.unitarity_residual) == pytest.approx(
        np.linalg.norm(S.conj().T @ S - np.eye(n)), abs=1e-13)


@pytest.mark.parametrize("seed", range(6))
def test_pasividad_coincide_con_eigvalsh(seed):
    rng = np.random.default_rng(50 + seed)
    n = 2 + seed % 3
    A = rng.normal(size=(n, n)) + 1j * rng.normal(size=(n, n))
    R = A @ A.conj().T / n + 0.05 * np.eye(n)  # R ≻ 0
    X = rng.normal(size=(n, n))
    S = s_desde_z(R + 1j * (X + X.T))
    for escala, esperado in ((1.0, True), (1.0 / np.sqrt(np.linalg.eigvalsh(S.conj().T @ S).max()) * 1.3, False)):
        Sk = S * escala
        lam = np.linalg.eigvalsh(np.eye(n) - Sk.conj().T @ Sk).min()
        assert (lam >= 0) == esperado and abs(lam) > 1e-6
        p = MP.analyse(smatrix(Sk), tolerance=D("1e-12"))
        assert p.passive == esperado
        assert not p.lossless


def test_sylvester_necesita_todos_los_menores_principales():
    # I − SᴴS = diag(0, −1): los menores principales dominantes son 0 y 0
    # (parecería semidefinida) pero el menor {2} vale −1: no es pasiva
    s = MP.SMatrix(((DecimalComplex.one(), DecimalComplex.zero()),
                    (DecimalComplex.zero(), DecimalComplex(make_context().sqrt(D(2)), D(0)))))
    assert abs(MP.passivity_minimum(s) + 1) < D("1e-45")
    assert not MP.analyse(s).passive


def test_canonicos_del_spec():
    w = MP.analyse(MP.wilkinson())
    assert w.reciprocal and w.matched and w.passive and not w.lossless
    assert "cannot be lossless" in w.reason
    wil = MP.wilkinson()
    assert (wil.entry(2, 1).squared_modulus() + wil.entry(3, 1).squared_modulus() - 1).copy_abs() < D("1e-45")
    assert wil.entry(2, 3).is_zero_exact()  # aislamiento
    for f in (MP.branch_line, MP.rat_race):
        p = MP.analyse(f(), tolerance=D("1e-45"))
        assert p.reciprocal and p.lossless and p.matched and p.passive
    c = MP.analyse(MP.circulator())
    assert c.lossless and c.matched and not c.reciprocal
    # numpy confirma las cuatro
    for f in (MP.branch_line, MP.rat_race, MP.circulator):
        S = np.array([[cx(v) for v in fila] for fila in f().rows])
        assert np.allclose(S.conj().T @ S, np.eye(S.shape[0]), atol=1e-14)


def test_teorema_de_los_tres_puertos_con_busqueda_aleatoria():
    """Ningún 3 puertos recíproco y adaptado sale sin pérdidas (muestreo)."""
    rng = np.random.default_rng(3)
    for _ in range(30):
        a, b, d = (rng.normal() + 1j * rng.normal() for _ in range(3))
        k = np.sqrt(2 / (abs(a) ** 2 + abs(b) ** 2 + abs(d) ** 2))
        a, b, d = a * k, b * k, d * k
        S = np.array([[0, a, b], [a, 0, d], [b, d, 0]])
        p = MP.analyse(smatrix(S), tolerance=D("1e-12"))
        assert p.reciprocal and p.matched and not p.lossless
        assert "cannot be lossless" in p.reason
        assert np.linalg.norm(S.conj().T @ S - np.eye(3)) > 1e-3


def test_acoplador_y_dos_puertos():
    z = DecimalComplex.zero()
    s31, s41 = DecimalComplex(D("0.1"), D(0)), DecimalComplex(D("0.001"), D(0))
    s = MP.SMatrix(((z, z, s31, s41), (z, z, s41, s31), (s31, s41, z, z), (s41, s31, z, z)))
    f = MP.coupler_figures(s)
    assert abs(f.coupling_db - 20) < D("1e-40") and abs(f.isolation_db - 60) < D("1e-40")
    assert abs(f.directivity_db - 40) < D("1e-40")
    assert abs(f.isolation_db - (f.coupling_db + f.directivity_db)) < D("1e-40")
    with pytest.raises(ControlError):
        MP.coupler_figures(MP.branch_line())  # S41 = 0: dB infinitos
    # dos puertos sin pérdidas (|0,6j|² + |0,8|² = 1): el residuo coincide con
    # el de SParameters.unitarity_residual, que es otro código
    two = SP.SParameters(DecimalComplex(D(0), D("0.6")), DecimalComplex(D("0.8"), D(0)),
                         DecimalComplex(D("0.8"), D(0)), DecimalComplex(D(0), D("0.6")))
    assert abs(MP.unitarity_residual(MP.from_two_port(two)) - two.unitarity_residual()) < D("1e-40")


def test_entradas_invalidas():
    z = DecimalComplex.zero()
    with pytest.raises(ControlError):
        MP.SMatrix(((z, z), (z,)))
    with pytest.raises(ControlError):
        MP.SMatrix(tuple(tuple(z for _ in range(9)) for _ in range(9)))
    with pytest.raises(ControlError):
        MP.analyse(MP.circulator(), tolerance=D(0))
