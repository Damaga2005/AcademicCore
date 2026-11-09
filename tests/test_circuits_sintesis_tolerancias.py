# SPDX-License-Identifier: MIT
"""L14 (2026-11-09): sensibilidad de H(jω) a las tolerancias de R, C y L.

Oráculos:

* **a mano**, RC paso bajo H = 1/(1 + jωRC): S_R = S_C = −jωRC/(1 + jωRC) (exacta,
  se compara con igualdad de racionales) y el peor caso sube |H| con R y C abajo:
  |H|² = 1/(1 + (ωRC(1 − t_R)(1 − t_C))²);
* **propiedades**: con tolerancia 0 no se mueve nada; la búsqueda exhaustiva de
  las 2^n esquinas nunca queda por debajo de la de primer orden; con n = 1 son lo
  mismo;
* **Sallen-Key con Q = 5** (de `materializa`): el pico es sensible; la sensibilidad
  exacta contra la derivada numérica de mpmath (`mp.diff`) de |H| evaluada por el
  MNA del motor en x·(1 + ε) (otro camino: diferencias, no Möbius).

No cubre: op-amps reales, tolerancias de ganancias, estadística (Monte Carlo).
"""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction as F

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import bode as B
from academic_core.domain.circuits.circuits import sintesis as S
from academic_core.domain.circuits.circuits import sintesis_tolerancias as ST
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.math.rational import RationalComplex
from academic_core.domain.circuits.units import parse_quantity as q

mp = pytest.importorskip("mpmath")


def rc():
    c = Circuit("rc")
    c.add(Component("V1", "V", q("1 V"), {"+": "in", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "in", "2": "out"}))
    c.add(Component("C1", "C", q("1 uF"), {"1": "out", "2": "0"}))
    return c


WS = (F(100), F(1000), F(5000))


def test_rc_sensibilidad_exacta_y_peor_caso_a_mano():
    t = ST.sensibilidad_tolerancias(rc(), "out", {"R": F(1, 100), "C": F(1, 20)}, WS)
    for i, w in enumerate(WS):
        jwrc = RationalComplex(F(0), w * F(1, 1000))
        esperada = -jwrc / (RationalComplex.one() + jwrc)
        assert t.sensibilidades["R1"][i] == esperada        # igualdad exacta
        assert t.sensibilidades["C1"][i] == esperada
        with mp.workdps(50):
            x = mp.mpf(w.numerator) / w.denominator / 1000
            sube = 10 * mp.log10((1 + x ** 2) / (1 + (x * mp.mpf("0.99") * mp.mpf("0.95")) ** 2))
            baja = 10 * mp.log10((1 + x ** 2) / (1 + (x * mp.mpf("1.01") * mp.mpf("1.05")) ** 2))
            assert abs(mp.mpf(str(t.sube_db[i])) - sube) < mp.mpf("1e-40"), w
            assert abs(mp.mpf(str(t.baja_db[i])) - baja) < mp.mpf("1e-40"), w
    assert t.desvio_db > 0 and not t.exhaustivo


def test_tolerancia_cero_no_mueve_nada_y_la_ref_manda_sobre_el_tipo():
    t = ST.sensibilidad_tolerancias(rc(), "out", {"R": F(1, 10), "R1": 0}, WS)
    assert t.sensibilidades == {} and t.desvio_db == 0


def test_exhaustivo_nunca_por_debajo_del_primer_orden():
    h = B.FormaBode(F(1), (B.Esquina(F(1000), 2, False, F(5)),))
    m = S.materializa(h)
    n = S.normaliza(m, "E24", h)
    ws = ST.rejilla_de_forma(h, por_decada=4)
    tol = {"R": F(1, 100), "C": F(1, 20)}
    a = ST.sensibilidad_tolerancias(n.circuito, n.salida, tol, ws)
    b = ST.sensibilidad_tolerancias(n.circuito, n.salida, tol, ws, exhaustivo=True)
    assert b.exhaustivo and b.esquinas == 2 ** len(a.sensibilidades)
    for i in range(len(ws)):
        assert b.sube_db[i] >= a.sube_db[i] and b.baja_db[i] <= a.baja_db[i]
    # el pico de Q = 5 es sensible: más de 0,5 dB con ±1 % / ±5 %
    assert b.desvio_db > Decimal("0.5")


def test_sallen_key_sensibilidad_contra_la_derivada_numerica_de_mpmath():
    h = B.FormaBode(F(1), (B.Esquina(F(1000), 2, False, F(5)),))
    m = S.materializa(h)
    n = S.normaliza(m, "E24", h)
    w = F(1000)
    t = ST.sensibilidad_tolerancias(n.circuito, n.salida, {"R": F(1, 100), "C": F(1, 100)}, (w,))
    for ref, (s,) in t.sensibilidades.items():
        x0 = next(F(Decimal(c.value.to_base())) for c in n.circuito.components if c.ref == ref)

        def ln_mod(eps):
            # |H| por el MNA del motor en x0·(1 + eps), eps racional decimal
            e = F(mp.nstr(eps, 30))
            (hv,) = ST._h_en(n.circuito, n.salida, {ref: x0 * (1 + e)}, (w,))
            m2 = hv.squared_modulus()
            return mp.log(mp.mpf(m2.numerator) / m2.denominator) / 2
        with mp.workdps(30):
            d = mp.diff(ln_mod, 0, h=mp.mpf("1e-8"))         # ∂ln|H|/∂ln x = Re S
        assert abs(d - mp.mpf(s.re.numerator) / s.re.denominator) < mp.mpf("1e-10"), ref


def test_entradas_invalidas():
    with pytest.raises(EntradaInvalida, match="ω > 0"):
        ST.sensibilidad_tolerancias(rc(), "out", {"R": F(1, 100)}, ())
    with pytest.raises(EntradaInvalida, match=r"\[0, 1\)"):
        ST.sensibilidad_tolerancias(rc(), "out", {"R": F(3, 2)}, WS)
    with pytest.raises(EntradaInvalida, match="R9"):
        ST.sensibilidad_tolerancias(rc(), "out", {"R9": F(1, 100)}, WS)
    with pytest.raises(EntradaInvalida, match="decimal finito"):
        ST.sensibilidad_tolerancias(rc(), "out", {"R": F(1, 3)}, WS)


def test_normaliza_respeta_la_unidad_del_componente():
    """Defecto corregido de paso: `normaliza` ponía el valor en base con la unidad
    original (1,2 kΩ salía 1,2 MΩ si el Materializado venía en kΩ)."""
    from academic_core.domain.circuits.circuits import laplace_circuito as LC
    c = Circuit("k")
    c.add(Component("V1", "V", q("1 V"), {"+": "in", "-": "0"}))
    c.add(Component("R1", "R", q("1.23 kohm"), {"1": "in", "2": "out"}))
    c.add(Component("C1", "C", q("1 uF"), {"1": "out", "2": "0"}))
    n = S.normaliza(S.Materializado(c, "in", "out"), "E24")
    r = next(x for x in n.circuito.components if x.ref == "R1")
    assert F(Decimal(r.value.to_base())) == 1200
    assert n.h == LC.tension_en_s(_rc_con(1200), "out", escalon=False)


def _rc_con(r):
    c = Circuit("rc")
    c.add(Component("V1", "V", q("1 V"), {"+": "in", "-": "0"}))
    c.add(Component("R1", "R", q(f"{r} ohm"), {"1": "in", "2": "out"}))
    c.add(Component("C1", "C", q("1 uF"), {"1": "out", "2": "0"}))
    return c


def test_si_h_no_fuera_de_mobius_se_rehusa(monkeypatch):
    """El control (2 evaluaciones fuera del ajuste) falla cerrado: se inyecta una H
    que no es de Möbius en R1 (con el MNA real no puede pasar: rango 1)."""
    from academic_core.domain.circuits.circuits.invariantes import InvarianteRota
    real = ST._h_en

    def falsa(circuito, salida, valores, ws):
        hs = real(circuito, salida, valores, ws)
        if valores and next(iter(valores.values())) == F(1000) * (1 - F(1, 200)):
            return tuple(h * RationalComplex(F(1001, 1000), F(0)) for h in hs)
        return hs
    monkeypatch.setattr(ST, "_h_en", falsa)
    with pytest.raises(InvarianteRota, match="control"):
        ST.sensibilidad_tolerancias(rc(), "out", {"R1": F(1, 100)}, WS)
