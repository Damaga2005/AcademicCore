# SPDX-License-Identifier: MIT
"""L8/L7 (2026-11-10, decimosexta tanda): impulsos de orden superior exactos.

Antes `fracciones_parciales` rehusaba una impropia con cociente de grado ≥ 1
(«deltas de orden superior fuera de alcance») y `resolver_laplace` la daba por
`UNSUPPORTED` (solo salía con `numerico=True`, rotulada no exacta). Ahora
`fracciones_parciales(..., impulsos=True)` da `q_k·δ^(k)(t)` exactos (términos
`delta_n`) y `resolver_laplace` lo usa.

Oráculos **independientes** del motor:

* la división de polinomios de sympy (`sp.div`) para los pesos de los impulsos y
  `sp.apart` + `inverse_laplace_transform` a mano para la parte regular;
* la función de transferencia de libro del derivador inversor ideal,
  H = −Z_f·Y_in, escrita a mano (no sale del MNA del motor), en cascadas de dos y
  tres derivadores y con una carga R-L detrás, que añade una exponencial.

No cubre: el valor de un impulso «en» t = 0 (no lo tiene: `evalua` da la parte
regular, 0 para los impulsos), impulsos fuera de t = 0 (no hay fuentes que los
den), ni el camino por tramos (`transitorio_orden_n` sigue llamando sin
`impulsos`: el estado de un C o una L no lleva δ').
"""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction as F

import mpmath as mp
import pytest
import sympy as sp

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import laplace as L
from academic_core.domain.circuits.circuits import laplace_circuito as LC
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.units import parse_quantity as q

S = sp.Symbol("s")
T_ = sp.Symbol("t", positive=True)


def _suma(terms, t) -> Decimal:
    """Σ término(t) a 60 cifras (con el contexto por defecto, 28, se pierde la cola)."""
    import decimal
    with decimal.localcontext() as ctx:
        ctx.prec = 60
        return sum((term.evalua(F(t)) for term in terms), Decimal(0))


def _poli(expr) -> tuple:
    return tuple(F(int(c.p), int(c.q)) for c in sp.Poly(expr, S).all_coeffs())


def _impulsos(terminos) -> dict:
    """orden -> peso, de los términos `delta` (orden 0) y `delta_n`."""
    out = {}
    for t in terminos:
        if t.kind == "delta":
            out[0] = out.get(0, 0) + t.params[0]
        elif t.kind == "delta_n":
            assert t.params[1] >= 1
            out[int(t.params[1])] = out.get(int(t.params[1]), 0) + t.params[0]
    return out


def _oraculo_impulsos(num, den) -> dict:
    coc, _resto = sp.div(sp.Poly(num, S), sp.Poly(den, S))
    cs = coc.all_coeffs()
    g = len(cs) - 1
    return {g - i: F(int(c.p), int(c.q)) for i, c in enumerate(cs) if c != 0}


# --------------------------------------------------------------------------- #
# `fracciones_parciales(..., impulsos=True)`
# --------------------------------------------------------------------------- #

def test_s2_entre_s_mas_1_a_mano():
    # s²/(s + 1) = s − 1 + 1/(s + 1)  →  δ' − δ + e^(−t)
    terms, _ = L.fracciones_parciales((F(1), F(0), F(0)), (F(1), F(1)), impulsos=True)
    assert _impulsos(terms) == {1: F(1), 0: F(-1)}
    reg = [t for t in terms if t.kind not in ("delta", "delta_n")]
    assert [(t.kind, t.params) for t in reg] == [("exp", (F(1), F(1)))]
    assert "δ'(t)" in " ".join(t.formula for t in terms)
    # el término nuevo vale 0 en t > 0 y no tiene modos
    dn = next(t for t in terms if t.kind == "delta_n")
    assert dn.evalua(F(1, 2)) == 0 and dn.modos_complejos() == []


def test_sin_la_opcion_se_sigue_rehusando():
    # desde el 2026-11-11 los impulsos son el comportamiento por defecto y el
    # rechazo queda con `impulsos=False` (lo usan otros llamadores)
    with pytest.raises(EntradaInvalida, match="orden superior"):
        L.fracciones_parciales((F(1), F(0), F(0)), (F(1), F(1)), impulsos=False)
    por_defecto, _ = L.fracciones_parciales((F(1), F(0), F(0)), (F(1), F(1)))
    assert sorted(t.kind for t in por_defecto) == ["delta", "delta_n", "exp"]
    # y la impropia en una constante no cambia con la opción
    a, _ = L.fracciones_parciales((F(2), F(2)), (F(1), F(1)), impulsos=True)
    b, _ = L.fracciones_parciales((F(2), F(2)), (F(1), F(1)))
    assert [(t.kind, t.params) for t in a] == [(t.kind, t.params) for t in b] == [
        ("delta", (F(2),))]


CASOS = [
    # (N, D): cociente de grado 1, 2, 3 y 5; con huecos (coeficientes nulos),
    # con D de raíces racionales, múltiples y una cuadrática compleja
    (S ** 3 + 2 * S + 5, S ** 2 + 3 * S + 2),
    (3 * S ** 4 - S ** 3 + 7, (S + 1) ** 2),
    (S ** 5, S ** 2 + 2 * S + 5),
    (2 * S ** 6 + S, S * (S + 2)),
    (S ** 4 + 1, sp.Rational(1, 3) * S + sp.Rational(2, 7)),
    (S ** 7 - S ** 2, (S + 1) * (S ** 2 + 1)),
    (S ** 2 * (S + 1), S + 1),                 # múltiplo exacto: solo impulsos
]


@pytest.mark.parametrize("k", range(len(CASOS)))
def test_pesos_contra_la_division_de_sympy_y_recombinacion(k):
    num, den = (sp.expand(x) for x in CASOS[k])
    terms, _ = L.fracciones_parciales(_poli(num), _poli(den), impulsos=True)
    assert _impulsos(terms) == _oraculo_impulsos(num, den)
    # la descomposición entera, de vuelta en s, es N/D (igualdad exacta en 4 puntos)
    for s0 in (F(3), F(1, 2), F(7, 3), F(-5, 11)):
        suma = sum((LC._termino_en_s(t, s0) for t in terms), F(0))
        ref = (num / den).subs(S, sp.Rational(s0.numerator, s0.denominator))
        assert sp.Rational(suma.numerator, suma.denominator) == sp.nsimplify(ref)


def test_parte_regular_contra_la_antitransformada_de_sympy():
    num, den = S ** 3 + 2 * S + 5, S ** 2 + 3 * S + 2
    terms, _ = L.fracciones_parciales(_poli(num), _poli(den), impulsos=True)
    _coc, resto = sp.div(sp.Poly(num, S), sp.Poly(den, S))
    x = sp.inverse_laplace_transform(resto.as_expr() / den, S, T_)
    for t in ("0.1", "1", "3.7"):
        ref = sp.N(x.subs(T_, sp.Rational(t)), 45)
        got = _suma(terms, t)
        assert abs(sp.Float(str(got), 50) - ref) < sp.Float("1e-40")


# --------------------------------------------------------------------------- #
# El circuito: derivadores inversores ideales en cascada
# --------------------------------------------------------------------------- #
# Etapa k: C_k ‖ Ra_k de la entrada al nudo − (masa virtual), R_k de realimentación:
# H_k(s) = −R_k·(s·C_k + 1/Ra_k) (libro). Con un escalón V0/s a la entrada:
#   dos etapas  → V_o2 = V0·H1·H2/s: s¹, s⁰ y 1/s  → δ', δ y un escalón;
#   tres etapas → s², s¹, s⁰ y 1/s                  → δ'', δ', δ y un escalón;
#   dos etapas y una carga R3–L3 (salida en L3): V_x = V_o2·s·L3/(R3 + s·L3)
#                                                → δ', δ y una exponencial.

ETAPAS = [(F(2), F(1, 4), F(5)), (F(3), F(1, 2), F(4)), (F(1, 2), F(1), F(2))]   # (R, C, Ra)
V0 = F(10)


def _dec(x: F) -> str:
    d = Decimal(x.numerator) / Decimal(x.denominator)
    assert F(d) == x
    return format(d, "f")


def _cascada(n: int, carga: bool = False) -> tuple:
    c = Circuit("deriv")
    c.add(Component("V1", "V", q(f"{_dec(V0)} V"), {"+": "e0", "-": "0"}))
    for k in range(n):
        r, cap, ra = ETAPAS[k]
        ent, m, sal = f"e{k}", f"m{k}", f"e{k + 1}"
        c.add(Component(f"C{k}", "C", q(f"{_dec(cap)} F"), {"1": ent, "2": m}))
        c.add(Component(f"R{k + 10}", "R", q(f"{_dec(ra)} ohm"), {"1": ent, "2": m}))
        c.add(Component(f"R{k}", "R", q(f"{_dec(r)} ohm"), {"1": m, "2": sal}))
        c.add(Component(f"O{k}", "O", None, {"+": "0", "-": m, "o": sal}))
    nodo = f"e{n}"
    if carga:
        c.add(Component("R9", "R", q("3 ohm"), {"1": nodo, "2": "x"}))
        c.add(Component("L9", "L", q("0.5 H"), {"1": "x", "2": "0"}))
        nodo = "x"
    return c, nodo


def _a_mano(n: int, carga: bool = False):
    v = sp.Rational(V0.numerator, V0.denominator) / S
    for k in range(n):
        r, cap, ra = (sp.Rational(x.numerator, x.denominator) for x in ETAPAS[k])
        v = v * (-r * (S * cap + 1 / ra))
    if carga:
        v = v * (S * sp.Rational(1, 2)) / (3 + S * sp.Rational(1, 2))
    return sp.cancel(v)


def _vs(inf) -> sp.Expr:
    return sp.cancel(sp.sympify(inf.vs_texto.replace("^", "**"), locals={"s": S}))


@pytest.mark.parametrize("n, carga", [(2, False), (3, False), (2, True)])
def test_derivadores_en_cascada_a_mano(n, carga):
    circ, nodo = _cascada(n, carga)
    inf = LC.resolver_laplace(circ, nodo)
    assert inf.ok and inf.exacto, inf.motivo
    assert inf.sello.veredicto == "verificado"
    ref = _a_mano(n, carga)
    assert sp.cancel(_vs(inf) - ref) == 0
    num, den = sp.fraction(ref)
    esperado = _oraculo_impulsos(sp.expand(num), sp.expand(den))
    assert max(esperado) == (n - 1)                   # δ' con dos etapas, δ'' con tres
    assert _impulsos(inf.terminos) == esperado
    # la parte regular (t > 0) contra la antitransformada del resto, en sympy
    _coc, resto = sp.div(sp.Poly(sp.expand(num), S), sp.Poly(sp.expand(den), S))
    x = sp.inverse_laplace_transform(resto.as_expr() / sp.expand(den), S, T_)
    for t in ("0.05", "0.4", "2"):
        r = sp.N(x.subs(T_, sp.Rational(t)), 45)
        assert abs(sp.Float(str(inf.evalua(F(t))), 50) - r) < sp.Float("1e-40"), (n, carga, t)


def test_dos_derivadores_los_pesos_escritos_a_mano():
    """Sin sympy: V_o2 = V0·R1·R2·(s·C1 + 1/Ra1)(s·C2 + 1/Ra2)/s, así que
    δ': V0·R1·R2·C1·C2; δ: V0·R1·R2·(C1/Ra2 + C2/Ra1); escalón: V0·R1·R2/(Ra1·Ra2)."""
    (r1, c1, a1), (r2, c2, a2) = ETAPAS[0], ETAPAS[1]
    circ, nodo = _cascada(2)
    inf = LC.resolver_laplace(circ, nodo)
    assert _impulsos(inf.terminos) == {1: V0 * r1 * r2 * c1 * c2,
                                       0: V0 * r1 * r2 * (c1 / a2 + c2 / a1)}
    assert "δ'(t)" in inf.xt_texto
    with mp.workdps(50):
        k0 = V0 * r1 * r2 / (a1 * a2)
        ref = mp.mpf(k0.numerator) / k0.denominator
        for t in ("0.001", "5"):
            assert abs(mp.mpf(str(inf.evalua(F(t)))) - ref) < mp.mpf("1e-45")


def test_el_camino_numerico_da_los_mismos_impulsos():
    """`laplace_numerico` (L9) ya daba los impulsos; ahora el exacto llega antes y
    los dos coinciden en los pesos (camino distinto para la parte regular)."""
    from academic_core.domain.circuits.circuits import laplace_numerico as LN
    num, den = S ** 5, S ** 2 + 2 * S + 5
    terms, _ = L.fracciones_parciales(_poli(num), _poli(den), impulsos=True)
    r = LN.antitransformada_numerica(_poli(num), _poli(den))
    assert dict(r.impulsos) == _impulsos(terms)
    for t in ("0.2", "1.5"):
        d = _suma(terms, t) - r.evalua(F(t))
        assert abs(d) < Decimal("1e-28"), (t, d)
