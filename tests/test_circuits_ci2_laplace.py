# SPDX-License-Identifier: MIT
"""CI-2 ola 4 (§4.8, base): tabla, parciales exactas y antitransformada.

Cada descomposición se recombina en puntos sembrados con igualdad exacta
de fracciones (no tolerancia); la respuesta al escalón del RC se compara
con el canónico resuelto a mano; el valor final exige Routh estable.
"""

from __future__ import annotations

from fractions import Fraction

import pytest

from academic_core.domain.circuits.circuits import laplace as L
from academic_core.domain.circuits.circuits import canonicos as K
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.pasos import Traza


def _recombina(num, den, terms, s):
    """Suma de Laplace de los términos en s (exacta)."""
    s = Fraction(s)
    total = Fraction(0)
    for t in terms:
        if t.kind == "exp":
            k, a = t.params
            total += k / (s + a)
        elif t.kind == "t_exp":
            from math import factorial as f
            k, a, pot = t.params
            total += k * f(int(pot)) / (s + a) ** (int(pot) + 1)
        elif t.kind == "sen_cos":
            kc, ks, sig, w2 = t.params
            d = (s - sig) ** 2 + w2
            total += (kc * (s - sig) + ks) / d
        elif t.kind == "delta":
            total += t.params[0]
    ref = sum(n * s ** (len(num) - 1 - i) for i, n in enumerate(num))
    ref /= sum(d * s ** (len(den) - 1 - i) for i, d in enumerate(den))
    return total, ref


@pytest.mark.parametrize("num,den", [
    ((1,), (1, 3, 2)),
    ((1,), (1, 2, 1)),
    ((1,), (1, 2, 5)),
    ((2, 3), (1, 2, 5)),
    ((1,), (1, 0)),
    ((5,), (1, 1000, 0)),
])
def test_recombina_exacto_en_puntos(num, den):
    num = tuple(Fraction(c) for c in num)
    den = tuple(Fraction(c) for c in den)
    terms, _r = L.fracciones_parciales(num, den)
    assert terms, "sin términos"
    for s in (Fraction(3), Fraction(1, 2), Fraction(7, 3)):
        got, ref = _recombina(num, den, terms, s)
        assert got == ref, (s, got, ref)


def test_polos_simples_a_mano():
    terms, _r = L.fracciones_parciales((Fraction(1),), (Fraction(1),
                                                        Fraction(3),
                                                        Fraction(2)))
    d = {t.params[1]: t.params[0] for t in terms}
    assert d[Fraction(1)] == 1 and d[Fraction(2)] == -1  # 1/(s+1) − 1/(s+2)


def test_polo_doble_da_t():
    terms, _r = L.fracciones_parciales((Fraction(1),), (Fraction(1),
                                                        Fraction(2),
                                                        Fraction(1)))
    assert len(terms) == 1 and terms[0].kind == "t_exp"
    assert terms[0].evalua(Fraction(1)) > 0  # t·e^−t en t=1


def test_rc_al_escalon_contra_canonico():
    # 5/(s(0.001s+1)): carga del RC de 1 kΩ y 1 µF con 5 V
    terms, _r = L.fracciones_parciales(
        (Fraction(5),), (Fraction(1, 1000), Fraction(1), Fraction(0)))
    assert len(terms) == 2
    vals = sorted(t.evalua(Fraction(1, 1000)) for t in terms)
    v = sum(vals)
    mano = K.busca("rc_escalon").resuelve()["v_tau"]
    assert str(v)[:25] == str(mano)[:25]


def test_seno_amortiguado_evalua():
    terms, _r = L.fracciones_parciales((Fraction(1),), (Fraction(1),
                                                        Fraction(2),
                                                        Fraction(5)))
    assert terms[0].kind == "sen_cos"
    v = terms[0].evalua(Fraction(0))
    assert v == 0  # sin(0) = 0
    assert terms[0].evalua(Fraction(1)) > 0


def test_valor_inicial_y_final():
    assert L.valor_inicial((Fraction(1),), (Fraction(1), Fraction(1))) == 1
    assert L.valor_final((Fraction(1),), (Fraction(1), Fraction(1))) == 0
    assert L.valor_final((Fraction(1),), (Fraction(1), Fraction(1),
                                                  Fraction(0))) == 1


def test_final_inestable_se_niega():
    with pytest.raises(EntradaInvalida):
        L.valor_final((Fraction(1),), (Fraction(1), Fraction(0),
                                       Fraction(-1)))


def test_final_integrador_doble_se_niega():
    with pytest.raises(EntradaInvalida):
        L.valor_final((Fraction(1),), (Fraction(1), Fraction(0),
                                       Fraction(0)))


def test_grado_alto_sin_raices_se_niega_solo_con_raices_false():
    # s³+s+1 no tiene raíces racionales (±1 no anulan). Desde el 2026-11-11 va
    # por la suma sobre raíces (tests/test_circuits_laplace_raices.py); el
    # rechazo de antes queda con `raices=False`
    with pytest.raises(EntradaInvalida) as exc:
        L.fracciones_parciales((Fraction(1),), (Fraction(1), Fraction(0),
                                                 Fraction(1), Fraction(1)),
                               raices=False)
    assert "numérica" in str(exc.value)
    terminos, _ = L.fracciones_parciales((Fraction(1),), (Fraction(1), Fraction(0),
                                                           Fraction(1), Fraction(1)))
    assert [t.kind for t in terminos] == ["raices"]


def test_impropia_mas_alla_de_delta_se_niega_solo_con_impulsos_false():
    # desde el 2026-11-11 los impulsos son el comportamiento por defecto
    with pytest.raises(EntradaInvalida):
        L.fracciones_parciales((Fraction(1), Fraction(0), Fraction(0)),
                               (Fraction(1), Fraction(1)), impulsos=False)
    terminos, _ = L.fracciones_parciales((Fraction(1), Fraction(0), Fraction(0)),
                                         (Fraction(1), Fraction(1)))
    assert sorted(t.kind for t in terminos) == ["delta", "delta_n", "exp"]


def test_constante_da_delta():
    terms, _r = L.fracciones_parciales((Fraction(2), Fraction(2)),
                                       (Fraction(1), Fraction(1)))
    assert [t.kind for t in terms] == ["delta"]  # 2 exacta, resto nulo


def test_tabla_tiene_los_seis():
    assert len(L.TABLA) == 6


def test_traza_registra_residuos():
    t = Traza()
    L.fracciones_parciales((Fraction(1),), (Fraction(1), Fraction(3),
                                            Fraction(2)), t)
    assert any("residuo" in p.regla for p in t.pasos)
