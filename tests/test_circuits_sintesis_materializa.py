# SPDX-License-Identifier: MIT
"""L14 (2026-11-09): la síntesis desde Bode se materializa con valores.

Antes `sketch_rc` dejaba una esquina de orden ≥ 2 o con Q como «biquad activo
(CI-9)», sin circuito ni valores. Ahora `sintesis.materializa` monta las etapas
(op-amps ideales: sin carga entre etapas) para polos y ceros reales de cualquier
orden, pares de polos y de ceros con Q, integradores/derivadores y K de cualquier
signo. Defecto corregido de paso: `bode._h_compleja` (y con ella `magnitud_real`
y `errores`) ignoraba Q y evaluaba un par como dos polos reales en ω.

Oráculos **independientes**:

* la H(s) del circuito montado por el MNA en s exacto (`laplace_circuito.
  tension_en_s`, otro motor) contra la H(s) de la forma escrita aquí como
  polinomios (igualdad exacta de racionales), en 40 formas sembradas;
* con valores no decimales (ω = 3), la evaluación en jω a 50 cifras;
* |H(jω0)| = Q de un par de polos (1/Q de ceros) a mano y H(jω) por mpmath.

No cubre: el redondeo a series E (CI-8), op-amps reales (GBW, saturación), la
sensibilidad a tolerancias, la UI.
"""

from __future__ import annotations

import random
from decimal import Decimal
from fractions import Fraction

import pytest

from academic_core.domain.circuits.circuits import bode as B
from academic_core.domain.circuits.circuits import laplace_circuito as LC
from academic_core.domain.circuits.circuits import sintesis as S
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida

mp = pytest.importorskip("mpmath")
F = Fraction


def _mul(a, b):
    out = [F(0)] * (len(a) + len(b) - 1)
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            out[i + j] += x * y
    return out


def h_de_la_forma(h: B.FormaBode) -> LC.Racional:
    """H(s) de la forma, a mano (coeficientes de mayor a menor grado)."""
    num, den = [h.k], [F(1)]
    for e in h.esquinas:
        if e.q is None:
            f, veces = [1 / e.w, F(1)], e.orden
        else:
            f, veces = [1 / (e.w * e.w), 1 / (e.q * e.w), F(1)], e.orden // 2
        for _ in range(veces):
            if e.cero:
                num = _mul(num, f)
            else:
                den = _mul(den, f)
    for _ in range(abs(h.integradores)):
        if h.integradores > 0:
            num = _mul(num, [F(1), F(0)])
        else:
            den = _mul(den, [F(1), F(0)])
    return LC.Racional.de(num, den)


def _forma_al_azar(rng: random.Random, ws) -> B.FormaBode:
    esquinas = []
    for _ in range(rng.randint(1, 4)):
        w = rng.choice(ws)
        if rng.random() < 0.4:
            esquinas.append(B.Esquina(w, 2 * rng.randint(1, 2), rng.random() < 0.4,
                                      rng.choice([F(1, 2), F(7, 10), F(1), F(5), F(10)])))
        else:
            esquinas.append(B.Esquina(w, rng.randint(1, 3), rng.random() < 0.4))
    return B.FormaBode(rng.choice([F(-3), F(-1, 2), F(1, 4), F(1), F(7)]),
                       tuple(esquinas), rng.randint(-2, 2))


def _en_jw(r, w):
    s = mp.mpc(0, mp.mpf(w))
    return (mp.polyval([mp.mpf(c.numerator) / c.denominator for c in r.num], s)
            / mp.polyval([mp.mpf(c.numerator) / c.denominator for c in r.den], s))


def _coincide(m, h):
    """Exacta si todos los valores son decimales finitos; si no (redondeados a 50
    cifras, `exacto = False`), en jω a 10⁻⁴⁰ relativo."""
    v = LC.tension_en_s(m.circuito, m.salida, escalon=False)
    ref = h_de_la_forma(h)
    if m.exacto:
        assert v == ref
        return True
    with mp.workdps(60):
        for w in ("0.1", "3", "17", "900"):
            assert abs(_en_jw(v, w) - _en_jw(ref, w)) < mp.mpf("1e-40") * abs(_en_jw(ref, w)), w
    return False


_WS = [F(1, 2), F(1), F(2), F(10), F(25), F(100), F(1000)]


@pytest.mark.parametrize("semilla", range(40))
def test_el_circuito_montado_tiene_la_h_de_la_forma(semilla):
    h = _forma_al_azar(random.Random(semilla), _WS)
    _coincide(S.materializa(S.HsCompatible(h)), h)


def test_la_mayoria_de_las_formas_sembradas_va_por_la_igualdad_exacta():
    exactas = sum(_coincide(S.materializa(h), h)
                  for h in (_forma_al_azar(random.Random(k), _WS) for k in range(40)))
    assert exactas >= 20, exactas


def test_valores_no_decimales_se_dicen_y_coinciden_en_jw():
    """ω = 3: C = 1/(3·R0) no es decimal finito; se redondea y se dice."""
    h = B.FormaBode(F(2), (B.Esquina(F(3), 2, False, F(7, 10)), B.Esquina(F(3), 1, True)))
    m = S.materializa(h)
    assert not m.exacto
    assert _coincide(m, h) is False


def test_solo_ganancia_y_casos_limite():
    m = S.materializa(B.FormaBode(F(1)))
    assert m.salida == "in" and m.etapas == []
    for k in (F(1, 4), F(1, 3), F(5), F(-2)):
        _coincide(S.materializa(B.FormaBode(k)), B.FormaBode(k))
    with pytest.raises(EntradaInvalida, match="R0"):
        S.materializa(B.FormaBode(F(1)), r0=F(0))


def test_sallen_key_valores_a_mano():
    """ω = 100, Q = 5, R0 = 10 kΩ: C1 = 2Q/(ωR) = 10 µF, C2 = 1/(2QωR) = 0,1 µF."""
    m = S.materializa(B.FormaBode(F(1), (B.Esquina(F(100), 2, False, F(5)),)))
    cs = sorted(Decimal(c.value.to_base()) for c in m.circuito.components if c.type == "C")
    assert cs == [Decimal("1E-7"), Decimal("0.00001")]


# ----------------------------------------------------------- bode con Q ---- #

@pytest.mark.parametrize("q", [F(1, 2), F(7, 10), F(5)])
def test_magnitud_real_con_q_en_la_esquina_a_mano(q):
    with mp.workdps(40):
        polo = B.FormaBode(F(1), (B.Esquina(F(100), 2, False, q),))
        db, fase = B.magnitud_real(polo, F(100))
        assert abs(mp.mpf(str(db)) - 20 * mp.log10(mp.mpf(q.numerator) / q.denominator)) \
            < mp.mpf("1e-20")
        assert abs(mp.mpf(str(fase)) + 90) < mp.mpf("1e-20")
        cero = B.FormaBode(F(1), (B.Esquina(F(100), 2, True, q),))
        db, _f = B.magnitud_real(cero, F(100))
        assert abs(mp.mpf(str(db)) + 20 * mp.log10(mp.mpf(q.numerator) / q.denominator)) \
            < mp.mpf("1e-20")
        # fuera de ω0, contra mpmath directo
        for w in (7, 250):
            u = mp.mpc(0, w) / 100
            ref = 20 * mp.log10(abs(1 / (1 + u / (mp.mpf(q.numerator) / q.denominator) + u * u)))
            assert abs(mp.mpf(str(B.magnitud_real(polo, F(w))[0])) - ref) < mp.mpf("1e-20")


def test_errores_con_q_es_el_pico_declarado():
    """Antes el par con Q = 0,7 daba 6 dB de error (dos polos reales) y no cuadraba."""
    h = B.FormaBode(F(1), (B.Esquina(F(100), 2, False, F(7, 10)),))
    err, esperado, ok = B.errores(h)[(F(100), 2, False)]
    assert ok and abs(err - esperado) < Decimal("1e-20")


def test_q_con_orden_impar_se_rehusa():
    with pytest.raises(EntradaInvalida, match="orden par"):
        B.Esquina(F(100), 1, False, F(2))


def test_sketch_ya_no_deja_orden_2_ni_q_como_biquad():
    h = S.HsCompatible(B.FormaBode(F(1), (B.Esquina(F(10), 2),
                                          B.Esquina(F(100), 2, False, F(3)))))
    etapas = S.sketch_rc(h)
    assert not any("CI-9" in e for e in etapas)
    assert any("2 etapas de primer orden" in e for e in etapas)
    assert any("Sallen-Key" in e for e in etapas)
