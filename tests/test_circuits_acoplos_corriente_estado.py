# SPDX-License-Identifier: MIT
"""L4 (2026-11-10, decimosexta tanda): la corriente de una bobina acoplada con
|k| = 1 **con ondas no DC y con diodos** (`acoplos.corriente_acoplada_estado`).

Antes solo salía por Laplace con fuentes DC por tramo y redes lineales
(`corriente_acoplada_tramos`). El camino nuevo la lee del estado: x(t) de cada
almacenador del equivalente por modos y, en cada t, el DC exacto de la red del
instante.

Oráculos **independientes** del equivalente por modos y del motor:

* **a mano** (red V1 → R1 → a, L1 de a a masa, L2 ‖ R2, M = 2, k = 1): con el
  flujo φ = L1·i1 + M·i2 = i1 + 2·i2, v_a = φ', v_b = 2·φ', i1 = (V − φ')/R1 e
  i2 = −2·φ'/R2, así que φ' = (V/R1 − φ)/(1/R1 + 4/R2): una EDO escalar con
  forma cerrada para seno, rampa y escalón (mpmath, 50 cifras);
* un **nodal propio en sympy con las M directas** (cada bobina con su corriente
  como incógnita) y la fuente como E(s) cualquiera, invertido con Talbot
  (`mpmath.invertlaplace`): tres bobinas con L de rango 1 (dos modos nulos);
* con diodo, la solución a mano por tramos (ON → OFF en t* = 1 + 2·ln((φ1 +
  Vγ)/(2·Vγ)));
* diferenciales contra otros caminos del motor: `corriente_acoplada_tramos`
  (Laplace con sonda H, fuentes DC) y `solve_transitorio_acoplado` con k < 1
  (i = Λ⁻ᵀ·m).

No cubre: transistores, almacenadores que cambian entre tramos, redes donde el
estado y las fuentes no fijan la corriente (se rehúsa: hay una prueba), ni más
ondas, topologías o instantes que los de aquí. El coste (un transitorio por
almacenador) no está medido para N grande.
"""

from __future__ import annotations

from decimal import Decimal as D
from fractions import Fraction as F

import mpmath as mp
import pytest
import sympy as sp

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import acoplos as A
from academic_core.domain.circuits.circuits import transitorio as T
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.tramos import ModeloDiodo
from academic_core.domain.circuits.units import parse_quantity as q

MUT = [("L1", "L2", F(2))]          # L1 = 1 H, L2 = 4 H: k = 1
CERO = T.EstadoInicial("valores", valores={"L1": 0, "L2": 0})


@pytest.fixture(autouse=True)
def _precision():
    with mp.workdps(50):
        yield


def seno(va, f):
    return {"wave": {"type": "sine", "vo": q("0 V"), "va": q(f"{va} V"), "freq": D(f),
                     "td": D(0)}}


def red(v="0", onda=None, r1="1", diodo=False):
    c = Circuit("k1")
    c.add(Component("V1", "V", q(f"{v} V"), {"+": "s", "-": "0"}, onda or {}))
    if diodo:
        c.add(Component("D1", "D", None, {"A": "s", "K": "d"}))
    c.add(Component("R1", "R", q(f"{r1} ohm"), {"1": "d" if diodo else "s", "2": "a"}))
    c.add(Component("L1", "L", q("1 H"), {"1": "a", "2": "0"}))
    c.add(Component("L2", "L", q("4 H"), {"1": "b", "2": "0"}))
    c.add(Component("R2", "R", q("4 ohm"), {"1": "b", "2": "0"}))
    return c


def _mp(x) -> mp.mpf:
    return mp.mpf(str(x))


def _i(phi_p, v, bobina, r1=1):
    """i1 = (V − φ')/R1, i2 = −2·φ'/R2 con R2 = 4."""
    return (v - phi_p) / r1 if bobina == "L1" else -phi_p / 2


# --------------------------------------------------------------------------- #
# Seno, a mano: φ' = (V − φ)/2, V = A·sin(ωt)
# --------------------------------------------------------------------------- #

def _phi_seno(t, amp, om, phi0):
    k = amp / (1 + 4 * om ** 2)
    return k * (mp.sin(om * t) - 2 * om * mp.cos(om * t)) + (phi0 + 2 * om * k) * mp.exp(-t / 2)


@pytest.mark.parametrize("ini", [
    {"L1": F(0), "L2": F(0)},
    {"L1": F(1), "L2": F(1, 2)},          # φ(0) = 2
    {"L1": F(3), "L2": F(-1, 2)},         # el mismo flujo: difiere en (2, −1) ∈ ker L
])
def test_seno_con_k_uno_a_mano(ini):
    amp, om = 3, mp.pi / 2                # f = 0,25 Hz
    phi0 = _mp(ini["L1"] + 2 * ini["L2"])
    tr = [T.Tramo(red(onda=seno(3, "0.25")), F(0), None)]
    sol = A.corriente_acoplada_estado(tr, "L1", MUT, T.EstadoInicial("valores", valores=ini))
    assert not sol.exacto and sorted(sol.soluciones) == ["L9500"]
    for b in ("L1", "L2"):
        for t in ("0", "0.3", "1", "2.5", "7", "20"):
            x = mp.mpf(t)
            phi = _phi_seno(x, amp, om, phi0)
            v = amp * mp.sin(om * x)
            ref = _i((v - phi) / 2, v, b)
            assert abs(_mp(sol.evalua(F(t), b)) - ref) < mp.mpf("1e-45"), (b, t)
    assert sol.evalua(F(1)) == sol.evalua(F(1), "L1") != sol.evalua(F(1), "L2")


def test_la_corriente_no_es_el_modo():
    """Mutación de concepto: con k = 1 la corriente no es función solo del estado.
    Con el mismo flujo, i1 cambia con la fuente: i1 = (V + φ)/2."""
    tr = [T.Tramo(red(onda=seno(3, "0.25")), F(0), None)]
    sol = A.corriente_acoplada_estado(tr, "L1", MUT, CERO)
    phi = sol.soluciones["L9500"]
    for t in ("0.3", "1", "2.5"):
        v = 3 * mp.sin(mp.pi / 2 * mp.mpf(t))
        assert abs(_mp(sol.evalua(F(t))) - (v + _mp(phi.evalua(F(t)))) / 2) < mp.mpf("1e-45")


# --------------------------------------------------------------------------- #
# Escalón y rampa: los saltos de la fuente pasan a la corriente
# --------------------------------------------------------------------------- #

def test_escalon_la_corriente_salta_con_la_fuente():
    onda = {"wave": {"type": "step", "v1": q("0 V"), "v2": q("5 V"), "t0": D(1)}}
    tr = [T.Tramo(red(onda=onda), F(0), None)]
    sol = A.corriente_acoplada_estado(tr, "L1", MUT, CERO)
    for t in ("0", "0.5", "0.999999"):
        assert sol.evalua(F(t)) == 0 and sol.evalua(F(t), "L2") == 0
    # en t0 la onda vale ya v2 (convenio de `solve_transient`): i1(1⁺) = V/2, i2 = −V/4
    assert abs(_mp(sol.evalua(F(1))) - mp.mpf("2.5")) < mp.mpf("1e-45")
    assert abs(_mp(sol.evalua(F(1), "L2")) + mp.mpf("1.25")) < mp.mpf("1e-45")
    for t in ("1.7", "4"):
        e = mp.exp(-(mp.mpf(t) - 1) / 2)
        assert abs(_mp(sol.evalua(F(t))) - (5 - mp.mpf(5) / 2 * e)) < mp.mpf("1e-45")
        assert abs(_mp(sol.evalua(F(t), "L2")) + mp.mpf(5) / 4 * e) < mp.mpf("1e-45")


def test_rampa_pwl_a_mano():
    # V = 2·t en [0, 1] y 2 V después. φ = 2(t − 2) + 4·e^(−t/2); luego φ = 2 +
    # (φ(1) − 2)·e^(−(t−1)/2)
    onda = {"wave": {"type": "pwl", "points": ((D(0), q("0 V")), (D(1), q("2 V")))}}
    tr = [T.Tramo(red(onda=onda), F(0), None)]
    phi1 = -2 + 4 * mp.exp(-mp.mpf(1) / 2)
    sol = A.corriente_acoplada_estado(tr, "L1", MUT, CERO)
    for b in ("L1", "L2"):
        for t in ("0.25", "1", "1.5", "6"):
            x = mp.mpf(t)
            if x <= 1:
                v, phi = 2 * x, 2 * (x - 2) + 4 * mp.exp(-x / 2)
            else:
                v, phi = mp.mpf(2), 2 + (phi1 - 2) * mp.exp(-(x - 1) / 2)
            assert abs(_mp(sol.evalua(F(t), b)) - _i((v - phi) / 2, v, b)) < mp.mpf("1e-45"), (b, t)


# --------------------------------------------------------------------------- #
# Dos tramos: seno y luego otra red (R1 = 3 Ω) sin fuente
# --------------------------------------------------------------------------- #

def test_dos_tramos_con_seno_y_cambio_de_red():
    amp, om = 3, mp.pi / 2
    tr = [T.Tramo(red(onda=seno(3, "0.25")), F(0), F(2)), T.Tramo(red(r1="3"), F(2), None)]
    phi2 = _phi_seno(mp.mpf(2), amp, om, 0)
    sol = A.corriente_acoplada_estado(tr, "L1", MUT, CERO)
    for b in ("L1", "L2"):
        for t in ("0.7", "2", "2.000001", "3", "9"):
            x = mp.mpf(t)
            if x <= 2:                    # en t = 2, la red del tramo que acaba
                phi = _phi_seno(x, amp, om, 0)
                v = amp * mp.sin(om * x)
                ref = _i((v - phi) / 2, v, b)
            else:                         # τ = 1/R1 + 4/R2 = 4/3, V = 0
                phi = phi2 * mp.exp(-(x - 2) * 3 / 4)
                ref = _i(-phi * 3 / 4, 0, b, r1=3)
            assert abs(_mp(sol.evalua(F(t), b)) - ref) < mp.mpf("1e-45"), (b, t)
    # i1 salta en t = 2 (cambia la red) aunque el flujo es continuo
    assert abs(sol.evalua(F(2)) - sol.evalua(F("2.000001"))) > D("0.1")


# --------------------------------------------------------------------------- #
# Nodal propio con las M directas y la fuente E(s); Talbot
# --------------------------------------------------------------------------- #

S = sp.Symbol("s")


def _sym(x):
    x = F(x)
    return sp.Rational(x.numerator, x.denominator)


def nodal_i(elems, mutuas, fuente_s, bobina):
    """I_bobina(s). elems: (ref, tipo, valor, n1, n2); la V vale `fuente_s` (n1 = +);
    reposo. Cada bobina lleva su corriente (n1 → n2) como incógnita y
    v_n1 − v_n2 = s·Σ_j L_ij·I_j."""
    nets = sorted({n for e in elems for n in e[3:]} - {"0"})
    v = {n: sp.Symbol(f"v_{n}") for n in nets}
    v["0"] = 0
    corr = {e[0]: sp.Symbol(f"i_{e[0]}") for e in elems if e[1] in ("L", "V")}
    kcl = {n: 0 for n in nets}
    eqs = []
    lmat = {(e[0], e[0]): _sym(e[2]) for e in elems if e[1] == "L"}
    for a, b, m in mutuas:
        lmat[(a, b)] = lmat[(b, a)] = _sym(m)
    for ref, t, x, n1, n2 in elems:
        i = ((v[n1] - v[n2]) / _sym(x) if t == "R" else
             (v[n1] - v[n2]) * S * _sym(x) if t == "C" else corr[ref])
        if n1 != "0":
            kcl[n1] += i
        if n2 != "0":
            kcl[n2] -= i
        if t == "V":
            eqs.append(sp.Eq(v[n1] - v[n2], fuente_s))
        if t == "L":
            eqs.append(sp.Eq(v[n1] - v[n2], sum(lmat.get((ref, r2), 0) * S * corr[r2]
                                                for r2 in corr if r2.startswith("L"))))
    eqs += [sp.Eq(kcl[n], 0) for n in nets]
    sol = sp.solve(eqs, [v[n] for n in nets] + list(corr.values()), dict=True)
    assert len(sol) == 1
    return sp.cancel(sol[0][corr[bobina]])


# tres bobinas con L = g·gᵀ, g = (1, 2, 3): rango 1, dos modos nulos; una C y una L
# sin acoplar para que haya más estado que el modo
TRES = [("V1", "V", None, "s", "0"), ("R1", "R", F(2), "s", "a"), ("L1", "L", F(1), "a", "c"),
        ("C1", "C", F(1, 2), "c", "0"), ("R4", "R", F(5), "c", "0"),
        ("L2", "L", F(4), "b", "0"), ("R2", "R", F(3), "b", "0"),
        ("L3", "L", F(9), "e", "f"), ("R3", "R", F(1), "e", "0"),
        ("L4", "L", F(1, 2), "f", "0")]
MUT3 = [("L1", "L2", F(2)), ("L1", "L3", F(3)), ("L2", "L3", F(6))]


def _circuito(elems, onda):
    c = Circuit("tres")
    for ref, t, x, n1, n2 in elems:
        if t == "V":
            c.add(Component(ref, "V", q("0 V"), {"+": n1, "-": n2}, onda))
            continue
        u = {"R": "ohm", "L": "H", "C": "F"}[t]
        d = D(F(x).numerator) / D(F(x).denominator)
        assert F(d) == F(x)
        c.add(Component(ref, t, q(f"{format(d, 'f')} {u}"), {"1": n1, "2": n2}))
    return c


@pytest.mark.slow
def test_tres_bobinas_de_rango_uno_con_seno_contra_el_nodal():
    om = sp.pi / 2
    e_s = 3 * om / (S ** 2 + om ** 2)                 # 3·sin(ωt), f = 0,25 Hz
    tr = [T.Tramo(_circuito(TRES, seno(3, "0.25")), F(0), None)]
    ini = T.EstadoInicial("valores", valores={"L1": 0, "L2": 0, "L3": 0, "L4": 0, "C1": 0})
    sol = A.corriente_acoplada_estado(tr, "L1", MUT3, ini)
    eq = sol.tramos[0][2]
    assert len(eq.modos) == 1 and len(eq.bobinas) == 3      # dos modos nulos
    for bobina in ("L1", "L2", "L3"):
        i_s = sp.lambdify(S, nodal_i(TRES, MUT3, e_s, bobina), "mpmath")
        with mp.workdps(40):
            for t in ("0.4", "1.5", "4"):
                ref = mp.invertlaplace(i_s, mp.mpf(t), method="talbot")
                assert abs(_mp(sol.evalua(F(t), bobina)) - ref) < mp.mpf("1e-18"), (bobina, t)


# --------------------------------------------------------------------------- #
# Diferenciales contra los otros caminos del motor
# --------------------------------------------------------------------------- #

def test_dc_por_tramos_contra_laplace_con_sonda():
    """k = 1, fuentes DC: `corriente_acoplada_tramos` (Laplace, sonda H) da la misma
    corriente por otro camino."""
    tr = [T.Tramo(red("5"), F(0), F(1)), T.Tramo(red("-2", r1="3"), F(1), None)]
    ini = {"L1": F(1), "L2": F(1, 2)}
    sol = A.corriente_acoplada_estado(tr, "L1", MUT, T.EstadoInicial("valores", valores=ini))
    for b in ("L1", "L2"):
        ref = A.corriente_acoplada_tramos(tr, b, MUT, ini)
        for t in ("0", "0.4", "1", "1.5", "5"):
            d = sol.evalua(F(t), b) - ref.evalua(F(t))
            assert abs(d) < D("1e-40"), (b, t, d)


def _red_dif(onda):
    c = Circuit("d")
    c.add(Component("V1", "V", q("0 V"), {"+": "s", "-": "0"}, onda))
    c.add(Component("R1", "R", q("1 ohm"), {"1": "s", "2": "a"}))
    c.add(Component("L1", "L", q("1 H"), {"1": "a", "2": "c"}))
    c.add(Component("C1", "C", q("0.5 F"), {"1": "c", "2": "0"}))
    c.add(Component("R3", "R", q("2 ohm"), {"1": "c", "2": "0"}))
    c.add(Component("L2", "L", q("2 H"), {"1": "b", "2": "0"}))
    c.add(Component("R2", "R", q("1 ohm"), {"1": "b", "2": "0"}))
    return c


@pytest.mark.slow
def test_k_menor_que_uno_con_ondas_contra_el_transitorio():
    """k < 1: `solve_transitorio_acoplado` da la corriente como i = Λ⁻ᵀ·m (variable
    de estado); aquí sale del DC del instante. Seno y pulso, con una C."""
    pulso = {"wave": {"type": "pulse", "v1": q("0 V"), "v2": q("4 V"), "td": D("0.5"),
                      "tr": D("0.25"), "tf": D("0.5"), "width": D(1), "period": D(0)}}
    mut = [("L1", "L2", F(1))]
    ini = T.EstadoInicial("valores", valores={"L1": F(1, 2), "L2": F(-1), "C1": F(1)})
    for onda in (seno(3, "0.25"), pulso):
        tr = [T.Tramo(_red_dif(onda), F(0), None)]
        sol = A.corriente_acoplada_estado(tr, "L1", mut, ini)
        for b in ("L1", "L2"):
            ref = A.solve_transitorio_acoplado(tr, b, mut, ini)
            for t in ("0", "0.6", "1", "2.4", "5"):
                d = sol.evalua(F(t), b) - ref.evalua(F(t))
                assert abs(d) < D("1e-40"), (onda["wave"]["type"], b, t, d)


# --------------------------------------------------------------------------- #
# Diodo con k = 1, a mano
# --------------------------------------------------------------------------- #
# V1 → D1 (Vγ = 0,7) → R1 → a. ON: φ' = (V − Vγ − φ)/2, i1 = (V − Vγ + φ)/2.
# V = 5 en [0, 1]: ON. V = 0 después: sigue ON (i1 = (φ − Vγ)/2 > 0) hasta φ = Vγ,
# t* = 1 + 2·ln((φ1 + Vγ)/(2·Vγ)); luego OFF: i1 = 0, φ = 2·i2 y φ' = −φ.

def _ref_diodo(x, b):
    g = mp.mpf("0.7")
    phi1 = (5 - g) * (1 - mp.exp(-mp.mpf(1) / 2))
    ts = 1 + 2 * mp.log((phi1 + g) / (2 * g))
    if x <= 1:
        phi = (5 - g) * (1 - mp.exp(-x / 2))
        return _i((5 - g - phi) / 2, 5 - g, b)
    if x <= ts:
        phi = -g + (phi1 + g) * mp.exp(-(x - 1) / 2)
        return _i((-g - phi) / 2, -g, b)
    phi = g * mp.exp(-(x - ts))
    return mp.mpf(0) if b == "L1" else phi / 2


def test_diodo_con_k_uno_a_mano():
    mods = {"D1": ModeloDiodo("D1", kind="VGAMMA", vgamma=F(7, 10))}
    tr = [T.Tramo(red("5", diodo=True), F(0), F(1)), T.Tramo(red("0", diodo=True), F(1), None)]
    g = mp.mpf("0.7")
    ts = 1 + 2 * mp.log(((5 - g) * (1 - mp.exp(-mp.mpf(1) / 2)) + g) / (2 * g))
    sol = A.corriente_acoplada_estado(tr, "L1", MUT, CERO, modelos=mods)
    modo = sol.soluciones["L9500"]
    assert [x.estados for x in modo.tramos] == [{"D1": "ON"}, {"D1": "ON"}, {"D1": "OFF"}]
    # t* del motor (camino de un almacenador: DC a 28 cifras) contra el de mano
    assert abs(_mp(modo.tramos[2].t_ini) - ts) < mp.mpf("1e-26")
    for b in ("L1", "L2"):
        for t in ("0", "0.5", "1", "1.2", "2", "3", "6"):
            x = mp.mpf(t)
            # antes de t* el estado no depende de t*; después, t* va a ~10⁻²⁸
            tol = mp.mpf("1e-45") if x < 2 else mp.mpf("1e-25")
            assert abs(_mp(sol.evalua(F(t), b)) - _ref_diodo(x, b)) < tol, (b, t)
    # con el diodo en OFF la corriente de L1 es 0 exacta, no «pequeña»
    assert sol.evalua(F(4)) == 0


# --------------------------------------------------------------------------- #
# Rechazos (falla cerrado)
# --------------------------------------------------------------------------- #

def test_entradas_invalidas():
    tr = [T.Tramo(red("5"), F(0), F(1))]
    with pytest.raises(EntradaInvalida, match="sin tramos"):
        A.corriente_acoplada_estado([], "L1", MUT, CERO)
    with pytest.raises(EntradaInvalida, match="no es una bobina acoplada"):
        A.corriente_acoplada_estado(tr, "R1", MUT, CERO)
    with pytest.raises(EntradaInvalida, match="diodos sin modelo"):
        A.corriente_acoplada_estado([T.Tramo(red("5", diodo=True), F(0), None)], "L1", MUT, CERO)
    c = red("5")
    c.add(Component("M1", "M", None, {"D": "a", "G": "s", "S": "0", "B": "0"}))
    # tramo con final: sin el rechazo, el transitorio numérico sí arrancaría
    with pytest.raises(EntradaInvalida, match="sin camino por el estado"):
        A.corriente_acoplada_estado([T.Tramo(c, F(0), F(1))], "L1", MUT, CERO)
    con_c = red("5")
    con_c.add(Component("C1", "C", q("1 F"), {"1": "a", "2": "0"}))
    with pytest.raises(EntradaInvalida, match="almacenadores cambian"):
        A.corriente_acoplada_estado([T.Tramo(red("5"), F(0), F(1)),
                                     T.Tramo(con_c, F(1), None)], "L1", MUT, CERO)
    sol = A.corriente_acoplada_estado(tr, "L1", MUT, CERO)
    with pytest.raises(EntradaInvalida, match="fuera de los tramos"):
        sol.evalua(F(2))
    with pytest.raises(EntradaInvalida, match="float"):
        sol.evalua(0.5)
    with pytest.raises(EntradaInvalida, match="no es una bobina acoplada"):
        sol.evalua(F(1, 2), "R1")


def test_corriente_que_el_estado_no_fija_se_rehusa():
    """Dos bobinas iguales con k = 1 **en paralelo**: solo i1 + i2 está fijada (el
    reparto es indeterminado: el vector (1, −1) está en ker L y la red no lo ata).
    No se inventa un reparto."""
    c = Circuit("par")
    c.add(Component("V1", "V", q("5 V"), {"+": "s", "-": "0"}))
    c.add(Component("R1", "R", q("1 ohm"), {"1": "s", "2": "a"}))
    c.add(Component("L1", "L", q("1 H"), {"1": "a", "2": "0"}))
    c.add(Component("L2", "L", q("1 H"), {"1": "a", "2": "0"}))
    mut = [("L1", "L2", F(1))]
    # el transitorio ya lo rehúsa (la Rth vista por el modo es singular)
    from academic_core.domain.circuits.mna.errors import UnsupportedElementError
    with pytest.raises(UnsupportedElementError, match="singular"):
        A.corriente_acoplada_estado([T.Tramo(c, F(0), None)], "L1", mut, CERO)

    # y la lectura del instante también, por su cuenta: se le **inyecta** un estado
    # (no hay una red que pase el transitorio y deje la corriente sin fijar)
    class _Fijo:
        def evalua(self, t):
            return D(1)

    eq = A.equivalente_acoplado(c, mut)
    sol = A.CorrienteAcopladaEstado("L1", [(F(0), None, eq)], {"L9500": _Fijo()})
    with pytest.raises(EntradaInvalida, match="no fijan la corriente"):
        sol.evalua(F(1))


# --------------------------------------------------------------------------- #
# Defectos previos hallados al contrastar (regresión)
# --------------------------------------------------------------------------- #

def test_regresion_regimen_senoidal_a_50_cifras():
    """`transitorio_general.resuelve_tramo` sumaba los fasores con el contexto
    ambiente (28 cifras): el transitorio con seno quedaba en ~10⁻²⁹ aunque se
    documentaba a 50. RL serie (R = 1 Ω, L = 2 H) con 3·sin(πt/2): i' = (V − i)/2."""
    c = Circuit("rl")
    c.add(Component("V1", "V", q("0 V"), {"+": "s", "-": "0"}, seno(3, "0.25")))
    c.add(Component("R1", "R", q("1 ohm"), {"1": "s", "2": "a"}))
    c.add(Component("L1", "L", q("2 H"), {"1": "a", "2": "0"}))
    sol = T.solve_transitorio([T.Tramo(c, F(0), None)], "L1", T.EstadoInicial("valor", F(0)))
    for t in ("0.3", "2.5", "11"):
        ref = _phi_seno(mp.mpf(t), 3, mp.pi / 2, 0)
        assert abs(_mp(sol.evalua(F(t))) - ref) < mp.mpf("1e-45"), t


def test_regresion_diodos_con_estado_valores_y_un_almacenador():
    """`solve_con_diodos` con un almacenador tomaba el estado «valores» por
    «permanente» y reventaba con AttributeError."""
    mods = {"D1": ModeloDiodo("D1", kind="VGAMMA", vgamma=F(7, 10))}
    c = Circuit("rc")
    c.add(Component("V1", "V", q("5 V"), {"+": "s", "-": "0"}))
    c.add(Component("D1", "D", None, {"A": "s", "K": "d"}))
    c.add(Component("R1", "R", q("2 ohm"), {"1": "d", "2": "a"}))
    c.add(Component("C1", "C", q("0.5 F"), {"1": "a", "2": "0"}))
    tr = [T.Tramo(c, F(0), None)]
    a = T.solve_con_diodos(tr, "C1", mods, T.EstadoInicial("valores", valores={"C1": F(1)}))
    b = T.solve_con_diodos(tr, "C1", mods, T.EstadoInicial("valor", F(1)))
    for t in ("0", "0.4", "3"):
        assert a.evalua(F(t)) == b.evalua(F(t))
        # a mano: v = 4,3 + (1 − 4,3)·e^(−t), τ = R·C = 1 s
        ref = mp.mpf("4.3") - mp.mpf("3.3") * mp.exp(-mp.mpf(t))
        assert abs(_mp(a.evalua(F(t))) - ref) < mp.mpf("1e-45")
    with pytest.raises(EntradaInvalida, match="sin la condición de C1"):
        T.solve_con_diodos(tr, "C1", mods, T.EstadoInicial("valores", valores={"C9": F(1)}))


def _rc_seno(r, c, f):
    k = Circuit("rc")
    k.add(Component("V1", "V", q("0 V"), {"+": "s", "-": "0"}, seno(10, f)))
    k.add(Component("R1", "R", q(f"{r} ohm"), {"1": "s", "2": "a"}))
    k.add(Component("C1", "C", q(f"{c} F"), {"1": "a", "2": "0"}))
    return k


def _vc_rc(t, amp, om, tau):
    """v' = (A·sin(ωt) − v)/τ, v(0) = 0."""
    k = amp / (1 + (om * tau) ** 2)
    return k * (mp.sin(om * t) - om * tau * mp.cos(om * t)) + k * om * tau * mp.exp(-t / tau)


@pytest.mark.parametrize("c, tau", [("0.001", "1"), ("0.0001", "0.1")])
@pytest.mark.parametrize("fin", [None, F(2)])
def test_regresion_rc_lento_con_seno_no_se_rehusa_en_falso(c, tau, fin):
    """L6: R = 1 kΩ con C = 1 mF o 100 µF y un seno de 50 Hz. El contraste interno
    con `solve_transient` iba con 600 pasos para 40 periodos (sin final) o para
    todo el tramo (con final, 100 periodos): 15 y 6 pasos por periodo; el TR se
    apartaba 1,5·10⁻² y 5,7·10⁻³ (> 10⁻³) y **se rehusaba una respuesta correcta**
    («se aparta del numérico»)."""
    from academic_core.domain.circuits.circuits.pasos import Traza
    traza = Traza()
    sol = T.solve_transitorio([T.Tramo(_rc_seno("1000", c, "50"), F(0), fin)], "C1",
                              T.EstadoInicial("valor", F(0)), traza)
    om = 100 * mp.pi
    for t in ("0.001", "0.0137", "0.5", "1.9"):
        ref = _vc_rc(mp.mpf(t), 10, om, mp.mpf(tau))
        assert abs(_mp(sol.evalua(F(t))) - ref) < mp.mpf("1e-45"), t
    # el contraste se hizo (no «sin contraste») y dice que fue parcial
    reglas = [p.regla for p in traza.pasos if p.fase == "VERIFY"]
    assert any("contraste numérico parcial" in r for r in reglas), reglas
    assert any("contra transitorio numérico" in r for r in reglas), reglas
    assert not any("sin contraste numérico" in r for r in reglas), reglas


def test_ventana_senoidal():
    from academic_core.domain.circuits.circuits import transitorio_general as G
    assert (G.PASOS_POR_PERIODO, G.PASOS_SENOS) == (150, 1500)
    w = D(2) * D("3.14159265358979323846")           # 1 Hz
    uno = D(1)
    # sin senoides, o con duración nula: nada cambia
    assert G.ventana_senoidal((), D(7)) == (D(7), 0, False)
    assert G.ventana_senoidal(((w, uno, D(0)),), D(0)) == (D(0), 0, False)
    # 3 periodos: 450 pasos (el suelo de 600 lo pone `contrasta_numerico`), entera
    assert G.ventana_senoidal(((w, uno, D(0)),), D(3)) == (D(3), 450, False)
    # 10 periodos justos caben; 40 no: se contrastan 10 con 1500 pasos
    dur, pasos, corta = G.ventana_senoidal(((w, uno, D(0)),), D(10))
    assert (pasos, corta) == (1500, False) and dur == D(10)
    dur, pasos, corta = G.ventana_senoidal(((w, uno, D(0)),), D(40))
    assert (pasos, corta) == (1500, True) and abs(dur - D(10)) < D("1e-9")
    # manda la senoide más rápida **que pesa**: una de 1000 Hz con 10⁻⁶ de la
    # amplitud no acorta la ventana; con 10⁻² sí
    rapida = w * 1000
    assert G.ventana_senoidal(((w, uno, D(0)), (rapida, D("1e-6"), D(0))), D(3)) == (
        D(3), 450, False)
    dur, pasos, corta = G.ventana_senoidal(((w, uno, D(0)), (rapida, D(0), D("0.01"))), D(3))
    assert (pasos, corta) == (1500, True) and abs(dur - D("0.01")) < D("1e-12")


def test_el_contraste_usa_los_pasos_por_periodo(monkeypatch):
    """6 periodos (24 s a 0,25 Hz) caben sin recortar: el contraste tiene que ir con
    150 pasos por periodo (900), no con los 600 de antes. Se espía el paso con el
    que se llama a `solve_transient` (el resultado no distingue: con 100 pasos por
    periodo este RC también pasa el umbral)."""
    from academic_core.domain.circuits.mna import transient as MT
    vistos = []
    real = MT.solve_transient

    def espia(circuito, cfg, *a, **k):
        vistos.append((cfg.tstop, cfg.h_init))
        return real(circuito, cfg, *a, **k)

    monkeypatch.setattr(MT, "solve_transient", espia)
    c = _rc_seno("1", "1", "0.25")
    T.solve_transitorio([T.Tramo(c, F(0), F(24))], "C1", T.EstadoInicial("valor", F(0)))
    # la primera llamada es la del contraste (`solve_transient` se llama a sí mismo
    # después para arrancar)
    tstop, h = vistos[0]
    assert tstop == 24 and round(tstop / h) == 900

