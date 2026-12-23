"""Auditoria fina de oraculos (gate de evidencia seccion 15): los 8 casos debiles/generico/sin evidencia.

Cada test contrasta el motor con un oraculo independiente declarado en el propio test
(formula analitica con math/Fraction, tabla t de Student, factorizacion conocida),
sin reutilizar el camino del motor bajo prueba:
- CI-AC-21 / CI-DEV-17 / CI-PW-02 (mismo simbolo calc_rectificador): puente con filtro C,
  Vp=sqrt(2).Vs, rizado=I/(2fC), Vdc=Vp-rizado/2 (modelo clasico de filtro capacitivo).
- CI-AC-37 (sintesis_inversa): la H(s) reconstruida es la conocida por construccion
  (ganancia y esquinas leidas de las pendientes +-20 dB/dec).
- CI-CT-02 (dominant_poles): polos del lazo cerrado por la formula cuadratica.
- CI-CT-03 (steady_state_error/error_constants): e_ss de rampa = 1/Kv con Kv=K/2.
- CI-CCE-09 (Thevenin): divisor con carga en el puerto, Vth/Rth por fracciones a mano.
- CI-ME-02 (GUM): una entrada normal, uc=u exacta y U=k*u con k de la tabla t (95%):
  nu=infinito k=1.959964 (redondeo a 6 decimales del motor) y nu=10 k=2.228139.
"""
import math
from decimal import Decimal as D
from fractions import Fraction

from academic_core.domain.circuits import gum as G
from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import calc_dispositivos as d
from academic_core.domain.circuits.circuits import sintesis as S
from academic_core.domain.circuits.circuits import solver as SOL
from academic_core.domain.circuits.control import response as RESP
from academic_core.domain.circuits.control import steady_state as SS
from academic_core.domain.circuits.control import tf as TF
from academic_core.domain.circuits.metrology import build_model, evaluate_budget
from academic_core.domain.circuits.units import parse_quantity as q


def _comp(ref, tipo, valor, pines):
    return Component(ref, tipo, q(valor) if valor else None, pines)


def _tf(num, den):
    return TF.make_tf(tuple(D(v) for v in num), tuple(D(v) for v in den))


def test_rectificador_puente_oraculo_analitico():
    r = d.calc_rectificador("puente", "12 V", "50 Hz", "10mF", "1 A")
    vp_esp = 12 * math.sqrt(2)
    rizado_esp = 1.0 / (2 * 50 * 0.01)
    assert abs(float(r.valor["Vp"]) - vp_esp) / vp_esp < 1e-9
    assert abs(float(r.valor["rizado"]) - rizado_esp) < 1e-9
    assert abs(float(r.valor["Vdc"]) - (vp_esp - rizado_esp / 2)) < 1e-9


def test_sintesis_inversa_esquinas_conocidas():
    h = S.sintesis_inversa([(Fraction(10), -20), (Fraction(1000), 20)],
                           Fraction(100), D(20))
    assert h.forma.k == 100
    assert h.forma.integradores == 0
    assert {(e.w, e.orden, e.cero) for e in h.forma.esquinas} == {(10, 1, False), (1000, 1, True)}


def test_dominant_poles_factorizacion_conocida():
    rep = RESP.dominant_poles(_tf((10,), (1, 11, 0)))
    def _re(p):
        if isinstance(p, tuple):
            return float(p[0])
        return float(p.re) if hasattr(p, "re") else float(p)
    assert sorted(round(_re(p), 6) for p in rep.poles) == [-10.0, -1.0]
    assert [round(_re(p), 6) for p in rep.dominant] == [-1.0]


def test_error_regimen_permanente_oraculo():
    loop = _tf((2,), (1, 3, 2, 0))
    c = SS.error_constants(loop)
    assert c.kv == D(1)
    r = SS.steady_state_error(loop, "rampa")
    assert r.e_ss == D(1)
    assert SS.steady_state_error(loop, "escalon").e_ss == D(0)


def test_thevenin_puerto_con_carga_oraculo():
    c = Circuit("div2")
    c.add(_comp("V1", "V", "10 V", {"+": "n1", "-": "0"}))
    c.add(_comp("R1", "R", "1 kohm", {"1": "n1", "2": "n2"}))
    c.add(_comp("R2", "R", "3 kohm", {"1": "n2", "2": "0"}))
    c.add(_comp("R3", "R", "6 kohm", {"1": "n2", "2": "0"}))
    inf = SOL.resolver_dc(c, objetivo="THEVENIN", puerto=("n2", "0"))
    assert inf.equivalente["Vth"] == Fraction(20, 3)
    assert inf.equivalente["Rth"] == Fraction(2000, 3)
    assert inf.sello.ok


def test_gum_una_entrada_k_tabla_t():
    for dof, k_esp in [(float("inf"), D("1.959964")), (10.0, D("2.228139"))]:
        inputs = {"X": G.InputQuantity("X", D("100"), standard_uncertainty=D("2"),
                                       degrees_of_freedom=dof)}
        model = build_model("Y", equation="X", input_names=("X",))
        r = evaluate_budget(model, inputs)
        assert r.combined_standard_uncertainty == D("2")
        assert abs(float(r.coverage_factor) - float(k_esp)) < 1e-5
        assert abs(float(r.expanded_uncertainty) - 2 * float(k_esp)) < 1e-4
