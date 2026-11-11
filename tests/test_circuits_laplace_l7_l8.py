# SPDX-License-Identifier: MIT
"""CI-2, límites L7 y L8 (2026-11-08): lo que antes se rehusaba y ya no.

**L8 (`laplace.fracciones_parciales`).** Antes: como mucho **una** cuadrática
irreducible simple; una cuadrática repetida, dos o más, o una de raíces reales
irracionales (s² + 3s + 1) se rehusaban. Ahora `factoriza_completa` las separa
todas (Yun + raíces racionales + cuadráticas por candidato redondeado y
comprobado dividiendo) y cada bloque `q^m` sale por Taylor exacto en Q(√d).

Oráculos independientes:

* **Talbot** (`mpmath.invertlaplace`, otro método: integral de contorno) en
  denominadores sembrados con cuadráticas repetidas, mezcladas y de raíces reales;
* **formas cerradas a mano**: 1/(s²+1)² = (sin t − t·cos t)/2,
  1/(s² − 2) = sinh(√2·t)/√2, s/((s²+1)(s²+4)) = (cos t − cos 2t)/3;
* la **reconstrucción exacta** del denominador desde `factoriza_completa`;
* en circuito: **exponencial de matriz** (`mpmath.expm`) de las ecuaciones de
  estado de la escalera RC de dos etapas (polos reales irracionales) y la forma
  cerrada de dos tanques LC (cuadrática repetida, y dos distintas).

**L7 (`laplace_circuito`).** Antes: razón 0 de un T, control circular F ↔ F y H/F
controladas por un T se rehusaban. Ahora:

* razón 0 entra (como en DC);
* un ciclo de F con Π(−β) ≠ 1 da corriente 0 en el ciclo (única solución de
  I = Π(−β)·I) y Π(−β) = 1 se rehúsa por **indeterminado**;
* ``control_ref = "T1:1"`` / ``"T1:2"`` (primario 1→2 / secundario 3→4) por un
  amperímetro de 0 V intercalado; ``"T1"`` a secas sigue rehusándose (ambiguo).

Oráculos: formas cerradas a mano (divisor reflejado por el T, RC con el
primario abierto, RC sin las F del ciclo) y el sello del MNA en `s` real.

No cubre: factores irreducibles de grado ≥ 3 (van al Laplace numérico, L9); ω
irracional en `laplace.py` (100π no es un `Fraction`; la senoide va por fasores
en L6); la H/F controlada por un T en los motores de DC y AC (solo aquí).
"""

from __future__ import annotations

import math
import random
from decimal import Decimal
from fractions import Fraction

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import laplace as L
from academic_core.domain.circuits.circuits import laplace_circuito as LC
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.units import parse_quantity as q

mp = pytest.importorskip("mpmath")
F = Fraction


def P(*c):
    return tuple(F(x) for x in c)


def mul(*ps):
    out = (F(1),)
    for p in ps:
        out = L.multiplica(out, p)
    return out


def x_t(terms, t):
    return sum((x.evalua(Decimal(str(t))) for x in terms if x.kind != "delta"), Decimal(0))


def talbot(num, den, t):
    with mp.workdps(45):
        a = [mp.mpf(c.numerator) / c.denominator for c in num]
        b = [mp.mpf(c.numerator) / c.denominator for c in den]
        return mp.invertlaplace(lambda s: mp.polyval(a, s) / mp.polyval(b, s),
                                mp.mpf(str(t)), method="talbot")


# --------------------------------------------------------------------------- L8

def test_formas_cerradas_a_mano():
    ts, _ = L.fracciones_parciales(P(1), mul(P(1, 0, 1), P(1, 0, 1)))
    ts2, _ = L.fracciones_parciales(P(1), P(1, 0, -2))
    ts3, _ = L.fracciones_parciales(P(1, 0), mul(P(1, 0, 1), P(1, 0, 4)))
    for t in (0.0, 0.4, 1.7, 5.0):
        assert abs(float(x_t(ts, t)) - (math.sin(t) - t * math.cos(t)) / 2) < 1e-14
        assert abs(float(x_t(ts2, t)) - math.sinh(math.sqrt(2) * t) / math.sqrt(2)) < 1e-12 * max(1, math.exp(1.5 * t))
        assert abs(float(x_t(ts3, t)) - (math.cos(t) - math.cos(2 * t)) / 3) < 1e-14
    assert [x.kind for x in ts] == ["modo", "sen_cos"]
    assert [x.kind for x in ts2] == ["modo"] and ts2[0].params[3] < 0  # cosh/sinh


@pytest.mark.parametrize("semilla", range(12))
def test_denominadores_sembrados_contra_talbot(semilla):
    rnd = random.Random(semilla)
    piezas = []
    for _ in range(rnd.randint(1, 3)):
        sig, w2 = F(rnd.randint(-3, 0), rnd.randint(1, 2)), F(rnd.randint(1, 9), rnd.randint(1, 3))
        if rnd.random() < 0.25:
            w2 = -F(rnd.choice([2, 3, 5, 7]), rnd.choice([1, 4, 9]))      # reales irracionales
        quad = P(1, -2 * sig, sig * sig + w2)
        piezas += [quad] * rnd.choice([1, 1, 2])
    if rnd.random() < 0.6:
        piezas.append(P(1, rnd.randint(0, 3)))
    den = mul(*piezas)
    num = tuple(F(rnd.randint(-4, 4)) for _ in range(rnd.randint(1, len(den) - 1)))
    if not any(num):
        num = P(1)
    lin, cuads = L.factoriza_completa(den)
    # reconstrucción exacta
    rec = (den[0],)
    for r, m in lin:
        for _ in range(m):
            rec = L.multiplica(rec, P(1, -r))
    for c, m in cuads:
        for _ in range(m):
            rec = L.multiplica(rec, tuple(x / c[0] for x in c))
    assert rec == den
    ts, _ = L.fracciones_parciales(num, den)
    for t in ("0.3", "1.1", "2.6"):
        ref = talbot(num, den, t)
        with mp.workdps(45):
            v = mp.mpf(str(x_t(ts, t)))
            assert abs(v - ref) <= mp.mpf("1e-20") * max(1, abs(ref)), (semilla, t, v, ref)


def test_recombina_exacto_en_s():
    num, den = P(1, 2, 3), mul(P(1, 1, 1), P(1, 1, 1), P(1, 1, 1), P(1, 0, -3), P(1, 3))
    ts, _ = L.fracciones_parciales(num, den)
    for s in (F(2), F(1, 3), F(-7, 2)):
        assert sum(LC._termino_en_s(x, s) for x in ts) == L.evalua(num, s) / L.evalua(den, s)


def test_cuadraticas_escondidas_en_un_cuartico_y_cubico_irreducible():
    lin, cuads = L.factoriza_completa(mul(P(1, 0, 1), P(2, 1, 5), P(1, -3)))
    monico = lambda c: tuple(x / c[0] for x in c)
    assert lin == [(F(3), 1)]
    assert sorted(monico(c) for c, _ in cuads) == sorted([P(1, 0, 1), monico(P(2, 1, 5))])
    # desde el 2026-11-11 esto va por la suma sobre raíces
    # (tests/test_circuits_laplace_raices.py); el rechazo queda con `raices=False`
    with pytest.raises(EntradaInvalida, match="grado 3"):
        L.fracciones_parciales(P(1), P(1, 0, 1, 1), raices=False)
    with pytest.raises(EntradaInvalida, match="grado 4"):     # s⁴ + 3s² + 1: irreducible
        L.fracciones_parciales(P(1), P(1, 0, 3, 0, 1), raices=False)
    assert [t.kind for t in L.fracciones_parciales(P(1), P(1, 0, 3, 0, 1))[0]] == ["raices"]


def test_factoriza_antigua_sigue_igual_y_rehusa_lo_que_no_cabe():
    assert L.factoriza(mul(P(1, 2), P(1, 0, 1))) == ([(F(-2), 1)], P(1, 0, 1))
    with pytest.raises(EntradaInvalida, match="factoriza_completa"):
        L.factoriza(mul(P(1, 0, 1), P(1, 0, 2)))


def comp(ref, tipo, valor, pines, par=None):
    return Component(ref, tipo, q(valor), pines, par or {})


def test_escalera_rc_polos_reales_irracionales_contra_expm():
    c = Circuit("escalera")
    c.add(comp("V1", "V", "1 V", {"+": "a", "-": "0"}))
    c.add(comp("R1", "R", "1 ohm", {"1": "a", "2": "b"}))
    c.add(comp("C1", "C", "1 F", {"1": "b", "2": "0"}))
    c.add(comp("R2", "R", "1 ohm", {"1": "b", "2": "d"}))
    c.add(comp("C2", "C", "1 F", {"1": "d", "2": "0"}))
    r = LC.resolver_laplace(c, "d")
    assert r.estado == "SOLVED" and r.sello is not None and r.sello.ok, r.motivo
    assert "cosh" in r.xt_texto
    A = mp.matrix([[-2, 1], [1, -1]])
    Bv = mp.matrix([1, 0])
    with mp.workdps(40):
        for t in ("0.5", "2", "7"):
            # x(t) = A⁻¹(e^{At} − I)·B (escalón desde el reposo)
            x = mp.inverse(A) * (mp.expm(A * mp.mpf(t)) - mp.eye(2)) * Bv
            assert abs(mp.mpf(str(r.evalua(F(t)))) - x[1]) < mp.mpf("1e-25"), t


def _tanque(c, ent, sal, k):
    c.add(comp(f"L{k}", "L", "1 H", {"1": ent, "2": sal}))
    c.add(comp(f"C{k}", "C", "1 F", {"1": sal, "2": "0"}))


def test_dos_tanques_lc_en_cascada_dan_cuadratica_repetida():
    c = Circuit("tanques")
    c.add(comp("V1", "V", "1 V", {"+": "a", "-": "0"}))
    _tanque(c, "a", "b", 1)
    c.add(Component("E1", "E", q("1"), {"+": "e", "-": "0"}, {"cp": "b", "cn": "0"}))
    _tanque(c, "e", "d", 2)
    r = LC.resolver_laplace(c, "d")
    assert r.estado == "SOLVED" and r.sello is not None and r.sello.ok, r.motivo
    assert "^2" in r.polos
    for t in (0.3, 2.0, 9.0):
        # 1/(s·(s²+1)²): 1 − cos t − (t/2)·sin t
        assert abs(float(r.evalua(F(str(t)))) - (1 - math.cos(t) - t / 2 * math.sin(t))) < 1e-13


def test_dos_tanques_distintos_sumados():
    c = Circuit("tanques2")
    c.add(comp("V1", "V", "1 V", {"+": "a", "-": "0"}))
    _tanque(c, "a", "b", 1)
    c.add(comp("L2", "L", "1 H", {"1": "a", "2": "d"}))
    c.add(comp("C2", "C", "0.25 F", {"1": "d", "2": "0"}))
    c.add(Component("E1", "E", q("1"), {"+": "e", "-": "0"}, {"cp": "b", "cn": "d"}))
    r = LC.resolver_laplace(c, "e")
    assert r.estado == "SOLVED" and r.sello is not None and r.sello.ok, r.motivo
    for t in (0.3, 2.0, 9.0):
        # V(b) − V(d) = (1 − cos t) − (1 − cos 2t)
        assert abs(float(r.evalua(F(str(t)))) - (math.cos(2 * t) - math.cos(t))) < 1e-13


# --------------------------------------------------------------------------- L7

def rc(nombre):
    c = Circuit(nombre)
    c.add(comp("V1", "V", "1 V", {"+": "a", "-": "0"}))
    c.add(comp("R1", "R", "1 kohm", {"1": "a", "2": "b"}))
    c.add(comp("C1", "C", "1 uF", {"1": "b", "2": "0"}))
    return c


def test_razon_cero_deja_el_primario_abierto():
    c = rc("t0")
    c.add(Component("T1", "T", q("0"), {"1": "b", "2": "0", "3": "d", "4": "0"}))
    c.add(comp("R2", "R", "1 kohm", {"1": "d", "2": "0"}))
    r = LC.resolver_laplace(c, "b")
    assert r.estado == "SOLVED" and r.sello is not None and r.sello.ok, r.motivo
    rd = LC.resolver_laplace(c, "d")
    assert rd.estado == "SOLVED" and rd.vs_texto == "0"
    for t in (0.0002, 0.003):
        assert abs(float(r.evalua(F(str(t)))) - (1 - math.exp(-1000 * t))) < 1e-13


def _lazo(b1, b2, h=False):
    c = Circuit("lazo")
    c.add(comp("V1", "V", "1 V", {"+": "a", "-": "0"}))
    c.add(comp("R1", "R", "1 kohm", {"1": "a", "2": "0"}))
    c.add(comp("C1", "C", "1 uF", {"1": "a", "2": "b"}))
    c.add(comp("R2", "R", "1 kohm", {"1": "b", "2": "0"}))
    c.add(Component("F1", "F", q(b1), {"+": "0", "-": "b"}, {"control_ref": "F2"}))
    c.add(Component("F2", "F", q(b2), {"+": "0", "-": "b"}, {"control_ref": "F1"}))
    if h:
        c.add(Component("H1", "H", q("1 kohm"), {"+": "h", "-": "0"}, {"control_ref": "F1"}))
        c.add(comp("R3", "R", "1 kohm", {"1": "h", "2": "0"}))
    return c


def test_ciclo_de_f_con_producto_distinto_de_uno_lleva_cero():
    r = LC.resolver_laplace(_lazo("2", "2", h=True), "b")
    assert r.estado == "SOLVED" and r.sello is not None and r.sello.ok, r.motivo
    assert any("Π(−β) = 4" in (p.despues or "") for p in r.traza.pasos)
    for t in (0.0001, 0.002):
        assert abs(float(r.evalua(F(str(t)))) - math.exp(-1000 * t)) < 1e-13   # RC sin las F
    rh = LC.resolver_laplace(_lazo("2", "2", h=True), "h")
    assert rh.estado == "SOLVED" and rh.vs_texto == "0"
    uno = Circuit("auto")
    for x in rc("x").components:
        uno.add(x)
    uno.add(Component("F1", "F", q("3"), {"+": "0", "-": "b"}, {"control_ref": "F1"}))
    ru = LC.resolver_laplace(uno, "b")
    assert ru.estado == "SOLVED" and ru.vs_texto == LC.resolver_laplace(rc("y"), "b").vs_texto


def test_ciclo_de_f_con_producto_uno_es_indeterminado():
    r = LC.resolver_laplace(_lazo("-1", "-1"), "b")
    assert r.estado == "INVALID_INPUT" and "indeterminada" in r.motivo
    r2 = LC.resolver_laplace(_lazo("1", "-1"), "b")       # Π(−β) = −1: cero, resuelve
    assert r2.estado == "SOLVED"


def _trafo(ctrl):
    c = Circuit("tctrl")
    c.add(comp("V1", "V", "1 V", {"+": "a", "-": "0"}))
    c.add(comp("R1", "R", "100 ohm", {"1": "a", "2": "p"}))
    c.add(Component("T1", "T", q("2"), {"1": "p", "2": "0", "3": "s", "4": "0"}))
    c.add(comp("R2", "R", "400 ohm", {"1": "s", "2": "0"}))
    c.add(Component("H1", "H", q("1 kohm"), {"+": "h", "-": "0"}, {"control_ref": ctrl}))
    c.add(comp("R3", "R", "1 kohm", {"1": "h", "2": "0"}))
    return c


def test_h_controlada_por_un_devanado_del_transformador():
    # R2/n² = 100 Ω reflejado: i₁ = 1/200 A (1→2); i₂ = −i₁/n = −1/400 A (3→4)
    r1 = LC.resolver_laplace(_trafo("T1:1"), "h")
    r2 = LC.resolver_laplace(_trafo("T1:2"), "h")
    for r, v in ((r1, "5/s"), (r2, "(-5/2)/s")):
        assert r.estado == "SOLVED" and r.sello is not None and r.sello.ok, r.motivo
        assert r.vs_texto == v
    # la tensión del secundario no cambia por el amperímetro
    rs = LC.resolver_laplace(_trafo("T1:1"), "s")
    assert rs.vs_texto == "1/s"


def test_control_por_t_a_secas_sigue_rehusado_con_la_indicacion():
    r = LC.resolver_laplace(_trafo("T1"), "h")
    assert r.estado == "INVALID_INPUT" and "T1:1" in r.motivo and "T1:2" in r.motivo
    r = LC.resolver_laplace(_trafo("T7:1"), "h")
    assert r.estado == "INVALID_INPUT"


# ----------------------------------------------- consumidores del término nuevo

class _Resp:
    """Lo mínimo de una `Respuesta` que leen `cruces.modos`/`deriva`/`chorro`."""

    def __init__(self, terminos):
        self.terminos, self.t0, self.senos = terminos, Decimal(0), ()

    def evalua(self, t):
        return x_t(self.terminos, t)


def _terminos_mezcla():
    num, den = P(1, -2, 3), mul(P(1, 1, 1), P(1, 1, 1), P(1, 0, -3), P(1, 4, 1))
    return L.fracciones_parciales(num, den)[0]


def test_modos_complejos_reproducen_cada_termino():
    for term in _terminos_mezcla():
        for t in ("0.2", "1.3", "3.1"):
            td = Decimal(t)
            with mp.workdps(45):
                s = mp.mpf(0)
                for (cr, ci), (pr, pi), m in term.modos_complejos():
                    c = mp.mpc(mp.mpf(str(cr)), mp.mpf(str(ci)))
                    p = mp.mpc(mp.mpf(str(pr)), mp.mpf(str(pi)))
                    s += mp.re(c * mp.mpf(t) ** m * mp.exp(p * mp.mpf(t)))
                assert abs(s - mp.mpf(str(term.evalua(td)))) < mp.mpf("1e-30"), (term.kind, t)


def test_cruces_deriva_y_cota_con_el_termino_modo():
    from academic_core.domain.circuits.circuits import cruces
    resp = _Resp(_terminos_mezcla())
    assert any(x.kind == "modo" for x in resp.terminos)
    ms = cruces.modos(resp)
    for t in ("0.4", "1.7", "4.2"):
        td = Decimal(t)
        from academic_core.domain.circuits.circuits.contrato import con_precision
        with con_precision():
            h = Decimal("1e-12")
            num = (resp.evalua(td + h) - resp.evalua(td - h)) / (2 * h)
        assert abs(cruces.deriva(resp, td) - num) < Decimal("1e-15"), t
        ch = cruces.chorro(resp, td, 1)
        assert abs(ch[1][0] - cruces.deriva(resp, td)) < Decimal("1e-35")
        # la cota de |x| y de |x'| en un intervalo que contiene a t
        assert abs(resp.evalua(td)) <= cruces.cota(ms, td - Decimal("0.1"), td + Decimal("0.1"), 0)
        assert abs(num) <= cruces.cota(ms, td - Decimal("0.1"), td + Decimal("0.1"), 1)


def test_autociclo_f_con_ganancia_uno_lleva_cero():
    # Π(−β) = −1 ≠ 1: I = −I solo admite 0 (con β = −1 sería indeterminado)
    for beta, estado in (("1", "SOLVED"), ("-1", "INVALID_INPUT")):
        c = rc("auto1")
        c.add(Component("F1", "F", q(beta), {"+": "0", "-": "b"}, {"control_ref": "F1"}))
        r = LC.resolver_laplace(c, "b")
        assert r.estado == estado, (beta, r.motivo)
