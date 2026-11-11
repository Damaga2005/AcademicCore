# SPDX-License-Identifier: MIT
"""L7 (2026-11-10, decimonovena tanda): Laplace con diodos que cambian de estado.

`laplace_tramos.resolver_laplace_a_tramos` da la transformada como suma de trozos
con retardo. Aquí se contrasta con lo que **no** sale del motor:

* la transformada truncada de τ^m·e^{−qτ} contra `mpmath.quad`;
* tres circuitos de orden 1 resueltos a mano (τ, x∞ y t* por logaritmos; V(s) por
  su integral a mano, en s reales y complejos);
* la propiedad de escala en el tiempo (C → k·C ⇒ V'(s) = k·V(k·s));
* el oscilador de Van der Pol a tramos (ciclo límite) contra un RK4 propio en
  coma flotante integrado con e^{−st};
* los rechazos.

No prueba: órdenes altos con polos numéricos (Aberth), Zener, impulsos en un
trozo (no hay circuito a mano que los dé con estados continuos), ni la UI.
"""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction as F

import mpmath as mp
import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import laplace_tramos as LT
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.invariantes import InvarianteRota
from academic_core.domain.circuits.circuits.laplace_circuito import (
    resolver_laplace_con_diodos,
)
from academic_core.domain.circuits.circuits.tramos import ModeloDiodo
from academic_core.domain.circuits.units import parse_quantity as q


@pytest.fixture(autouse=True)
def _precision_mp():
    previo = mp.mp.dps
    mp.mp.dps = 70
    yield
    mp.mp.dps = previo


def comp(ref, tipo, valor, pines, params=None):
    return Component(ref, tipo, None if valor is None else q(valor), pines, params or {})


def _mpc(par):
    return mp.mpc(mp.mpf(str(par[0])), mp.mpf(str(par[1])))


def _s(z):
    z = mp.mpc(z)
    return (Decimal(mp.nstr(z.real, 60)), Decimal(mp.nstr(z.imag, 60)))


VG = ModeloDiodo("D1", "VGAMMA", F(7, 10))
PUNTOS_S = [mp.mpf(100), mp.mpc(50, 2000), mp.mpc(3000, -700), mp.mpf("0.5")]


# --------------------------------------------------------------------------- #
# La transformada truncada, contra la cuadratura de mpmath
# --------------------------------------------------------------------------- #

@pytest.mark.parametrize("q_, m, delta", [
    ((F(3), F(0)), 0, F(2)),
    ((F(3), F(7)), 2, F(1, 3)),
    ((F(-2), F(5)), 1, F(4)),             # modo que crece: la truncada sigue valiendo
    ((F(1, 10**12), F(0)), 3, F(5)),      # z → 0: la forma cerrada pierde todo, la serie no
    ((F(0), F(0)), 4, F(3)),              # q = 0: Δ^(m+1)/(m+1)
    ((F(13), F(1)), 1, F(3)),             # |z| justo por debajo de 40: serie
    ((F(14), F(1)), 1, F(3)),             # |z| justo por encima: forma cerrada
    ((F(0), F(200)), 2, F(1)),            # imaginario puro, |z| grande
])
def test_transformada_truncada_contra_quad(q_, m, delta):
    from decimal import localcontext
    qm = mp.mpc(mp.mpf(q_[0].numerator) / q_[0].denominator,
                mp.mpf(q_[1].numerator) / q_[1].denominator)
    d = mp.mpf(delta.numerator) / delta.denominator
    partes = max(8, int(abs(qm.imag) * d))
    nudos = mp.linspace(0, d, partes + 1)
    esperado = mp.quad(lambda t: t ** m * mp.exp(-qm * t), nudos)
    with localcontext() as ctx:
        ctx.prec = 95
        got = LT.transformada_truncada(
            (Decimal(q_[0].numerator) / q_[0].denominator,
             Decimal(q_[1].numerator) / q_[1].denominator), m,
            Decimal(delta.numerator) / delta.denominator)
    assert abs(_mpc(got) - esperado) <= mp.mpf(10) ** -45 * max(1, abs(esperado))


def test_transformada_sin_truncar_y_su_dominio():
    from decimal import localcontext
    with localcontext() as ctx:
        ctx.prec = 95
        got = LT.transformada_truncada((Decimal(2), Decimal(3)), 2, None)
    assert abs(_mpc(got) - 2 / mp.mpc(2, 3) ** 3) < mp.mpf(10) ** -60
    with pytest.raises(EntradaInvalida, match="no converge"):
        LT.transformada_truncada((Decimal(0), Decimal(3)), 0, None)


def test_un_trozo_con_modos_complejos_contra_quad():
    """Dos trozos puestos a mano con modos oscilantes (polo complejo, también doble):
    v(τ) = Re(c·τ^m·e^{pτ}). Sin esto, el término conjugado de `_trozo_en_s` solo lo
    ejercitaba la prueba lenta del ciclo límite (una mutación de su signo sobrevivía)."""
    D_ = Decimal
    m1 = (((D_("1.5"), D_("-0.5")), (D_("-3"), D_("40")), 0),
          ((D_("2"), D_("0.25")), (D_("-1"), D_("7")), 1))
    m2 = (((D_("-0.7"), D_("0.3")), (D_("-5"), D_("11")), 0),)
    tr = LT.TransformadaATramos("x", (
        LT.TrozoLaplace(D_(0), D_("0.25"), {}, {}, None, m1),
        LT.TrozoLaplace(D_("0.25"), None, {}, {}, None, m2)))

    def v(modos, tau):
        return sum((mp.mpc(*map(str, c)) * tau ** m * mp.exp(mp.mpc(*map(str, p)) * tau)).real
                   for c, p, m in modos)
    for s in (mp.mpf(2), mp.mpc(1, 30), mp.mpc("0.5", -9)):
        a = mp.quad(lambda t: v(m1, t) * mp.exp(-s * t), mp.linspace(0, mp.mpf("0.25"), 9))
        b = mp.quad(lambda t: v(m2, t - mp.mpf("0.25")) * mp.exp(-s * t),
                    list(mp.linspace(mp.mpf("0.25"), 6, 60)) + [mp.inf])
        got = _mpc(tr.en_s(_s(s)))
        assert abs(got - (a + b)) < mp.mpf(10) ** -40 * abs(a + b), s


# --------------------------------------------------------------------------- #
# Un diodo, un cambio: R1-C con el diodo y R2 en paralelo con C
# --------------------------------------------------------------------------- #
#
# V1 = 5 V, R1 = 3 kΩ de n1 a n2, C1 = 1 µF de n2 a masa, D1 (Vγ = 0,7 V) de n2 a
# n3 y R2 = 7 kΩ de n3 a masa; v_C(0) = 1/3 V.
#   OFF: τ1 = R1·C = 3 ms, v_C → 5.     t* = τ1·ln((5 − 1/3)/(5 − 0,7))
#   ON : C ve R1 ∥ R2 = 2,1 kΩ, τ2 = 2,1 ms, v_C(∞) = 0,7 + (5 − 0,7)·7/10 = 3,71
#   n3 = 0 antes de t*; después v_C − 0,7.

def _clamp(c_uf="1 uF"):
    c = Circuit("clamp")
    c.add(comp("V1", "V", "5 V", {"+": "n1", "-": "0"}))
    c.add(comp("R1", "R", "3 kohm", {"1": "n1", "2": "n2"}))
    c.add(comp("C1", "C", c_uf, {"1": "n2", "2": "0"}))
    c.add(comp("D1", "D", None, {"A": "n2", "K": "n3"}))
    c.add(comp("R2", "R", "7 kohm", {"1": "n3", "2": "0"}))
    return c


def _clamp_mano(k=1):
    x0 = mp.mpf(1) / 3
    tau1 = k * mp.mpf(3) / 1000
    tau2 = k * mp.mpf(21) / 10000
    ts = tau1 * mp.log((5 - x0) / (5 - mp.mpf("0.7")))

    def vc_s(s):
        # ∫₀^{t*} (5 + (x0 − 5)·e^{−t/τ1})·e^{−st} dt + e^{−s·t*}·L{3,71 − 3,01·e^{−τ/τ2}}
        a = 1 / tau1
        antes = 5 * (1 - mp.exp(-s * ts)) / s + (x0 - 5) * (1 - mp.exp(-(s + a) * ts)) / (s + a)
        despues = mp.exp(-s * ts) * (mp.mpf("3.71") / s - mp.mpf("3.01") / (s + 1 / tau2))
        return antes + despues

    def n3_s(s):
        return mp.exp(-s * ts) * (mp.mpf("3.01") / s - mp.mpf("3.01") / (s + 1 / tau2))

    def vc_t(t):
        if t < ts:
            return 5 + (x0 - 5) * mp.exp(-t / tau1)
        return mp.mpf("3.71") - mp.mpf("3.01") * mp.exp(-(t - ts) / tau2)

    return ts, vc_s, n3_s, vc_t


@pytest.fixture(scope="module")
def clamp_n2():
    return LT.resolver_laplace_a_tramos(_clamp(), "n2", {"D1": VG}, {"C1": F(1, 3)})


def test_un_cambio_el_instante_y_los_estados_a_mano(clamp_n2):
    ts, _vc_s, _n3_s, _vc_t = _clamp_mano()
    assert [tr.estados for tr in clamp_n2.trozos] == [{"D1": "OFF"}, {"D1": "ON"}]
    assert len(clamp_n2.instantes) == 1
    assert abs(mp.mpf(str(clamp_n2.instantes[0])) - ts) < mp.mpf(10) ** -45 * ts
    assert clamp_n2.trozos[-1].t_fin is None
    assert clamp_n2.exacto is False           # t* es numérico: nunca exacto
    assert clamp_n2.ciclo is None
    assert "Gauss-Legendre" in clamp_n2.comprobacion


@pytest.mark.parametrize("s", PUNTOS_S)
def test_un_cambio_v_de_s_del_condensador_a_mano(clamp_n2, s):
    _ts, vc_s, _n3_s, _vc_t = _clamp_mano()
    got = _mpc(clamp_n2.en_s(_s(s)))
    assert abs(got - vc_s(s)) < mp.mpf(10) ** -42 * abs(vc_s(s))


def test_un_cambio_v_de_t(clamp_n2):
    ts, _vc_s, _n3_s, vc_t = _clamp_mano()
    for t in ("0", "0.0001", "0.0002", "0.0003", "0.002", "0.05"):
        assert abs(mp.mpf(str(clamp_n2.evalua(Decimal(t)))) - vc_t(mp.mpf(t))) < mp.mpf(10) ** -42
    assert clamp_n2.estados_en(Decimal("0.0001")) == {"D1": "OFF"}
    assert clamp_n2.estados_en(Decimal("0.01")) == {"D1": "ON"}
    with pytest.raises(EntradaInvalida, match="unilateral"):
        clamp_n2.evalua(Decimal("-1"))
    with pytest.raises(EntradaInvalida, match="float"):
        clamp_n2.evalua(0.5)


def test_un_nudo_que_no_es_de_estado():
    """n3 (entre el diodo y R2) vale 0 mientras el diodo está OFF y v_C − 0,7 después."""
    _ts, _vc_s, n3_s, _vc_t = _clamp_mano()
    tr = LT.resolver_laplace_a_tramos(_clamp(), "n3", {"D1": VG}, {"C1": F(1, 3)})
    assert tr.trozos[0].modos == ()
    for s in PUNTOS_S:
        assert abs(_mpc(tr.en_s(_s(s))) - n3_s(s)) < mp.mpf(10) ** -42 * abs(n3_s(s))
    assert tr.evalua(Decimal("0.0001")) == 0


def test_no_converge_a_la_izquierda_del_polo_del_ultimo_trozo(clamp_n2):
    # el último trozo tiene el escalón (polo en 0): Re s ≤ 0 no converge
    with pytest.raises(EntradaInvalida, match="no converge"):
        clamp_n2.en_s(Decimal(0))
    with pytest.raises(EntradaInvalida, match="no converge"):
        clamp_n2.en_s((Decimal(-1), Decimal(5)))
    with pytest.raises(EntradaInvalida, match="complex"):
        clamp_n2.en_s(1 + 2j)


def test_escala_en_el_tiempo_metamorfica(clamp_n2):
    """C → 3·C estira el tiempo por 3: v'(t) = v(t/3) ⇒ V'(s) = 3·V(3·s)."""
    tr3 = LT.resolver_laplace_a_tramos(_clamp("3 uF"), "n2", {"D1": VG}, {"C1": F(1, 3)})
    with __import__("decimal").localcontext() as ctx:
        ctx.prec = 60
        assert abs(tr3.instantes[0] - 3 * clamp_n2.instantes[0]) < Decimal("1e-45")
    for s in (mp.mpf(40), mp.mpc(20, 300)):
        a = _mpc(tr3.en_s(_s(s)))
        b = 3 * _mpc(clamp_n2.en_s(_s(3 * s)))
        assert abs(a - b) < mp.mpf(10) ** -42 * abs(b)
    # y contra la fórmula a mano con las τ por 3 (no solo contra el propio motor)
    _ts, vc_s3, _n3, _vt = _clamp_mano(3)
    assert abs(_mpc(tr3.en_s(_s(mp.mpf(40)))) - vc_s3(mp.mpf(40))) < mp.mpf(10) ** -42


# --------------------------------------------------------------------------- #
# Dos diodos, dos cambios
# --------------------------------------------------------------------------- #
#
# V1 = 10 V, R1 = 1 kΩ, C1 = 1 µF en n2, v_C(0) = 0. D1 (Vγ = 1 V) con R2 = 1 kΩ a
# masa y D2 (Vγ = 4 V) con R3 = 1 kΩ a masa. Con G1 = 1 mS:
#   fase 0 (OFF, OFF): τ = 1 ms,   v∞ = 10                → hasta v = 1
#   fase 1 (ON, OFF) : τ = 1/2 ms, v∞ = (10 + 1)/2 = 5,5  → hasta v = 4
#   fase 2 (ON, ON)  : τ = 1/3 ms, v∞ = (10 + 1 + 4)/3 = 5

def _dos_diodos():
    c = Circuit("dos")
    c.add(comp("V1", "V", "10 V", {"+": "n1", "-": "0"}))
    c.add(comp("R1", "R", "1 kohm", {"1": "n1", "2": "n2"}))
    c.add(comp("C1", "C", "1 uF", {"1": "n2", "2": "0"}))
    c.add(comp("D1", "D", None, {"A": "n2", "K": "a"}))
    c.add(comp("R2", "R", "1 kohm", {"1": "a", "2": "0"}))
    c.add(comp("D2", "D", None, {"A": "n2", "K": "b"}))
    c.add(comp("R3", "R", "1 kohm", {"1": "b", "2": "0"}))
    return c


def _dos_mano():
    fases = [(mp.mpf(1) / 1000, mp.mpf(10), mp.mpf(0)),
             (mp.mpf(1) / 2000, mp.mpf("5.5"), mp.mpf(1)),
             (mp.mpf(1) / 3000, mp.mpf(5), mp.mpf(4))]
    t1 = fases[0][0] * mp.log(mp.mpf(10) / 9)
    t2 = t1 + fases[1][0] * mp.log(mp.mpf("4.5") / mp.mpf("1.5"))
    cortes = [mp.mpf(0), t1, t2, None]

    def v_s(s):
        total = 0
        for k, (tau, vinf, v0) in enumerate(fases):
            a, ini, fin = 1 / tau, cortes[k], cortes[k + 1]
            if fin is None:
                total += mp.exp(-s * ini) * (vinf / s + (v0 - vinf) / (s + a))
            else:
                d = fin - ini
                total += mp.exp(-s * ini) * (vinf * (1 - mp.exp(-s * d)) / s
                                             + (v0 - vinf) * (1 - mp.exp(-(s + a) * d)) / (s + a))
        return total

    def v_t(t):
        for k, (tau, vinf, v0) in enumerate(fases):
            if cortes[k + 1] is None or t < cortes[k + 1]:
                return vinf + (v0 - vinf) * mp.exp(-(t - cortes[k]) / tau)
    return t1, t2, v_s, v_t


def test_dos_cambios_instantes_transformada_y_tiempo_a_mano():
    modelos = {"D1": ModeloDiodo("D1", "VGAMMA", F(1)), "D2": ModeloDiodo("D2", "VGAMMA", F(4))}
    tr = LT.resolver_laplace_a_tramos(_dos_diodos(), "n2", modelos)
    t1, t2, v_s, v_t = _dos_mano()
    assert [x.estados for x in tr.trozos] == [
        {"D1": "OFF", "D2": "OFF"}, {"D1": "ON", "D2": "OFF"}, {"D1": "ON", "D2": "ON"}]
    assert abs(mp.mpf(str(tr.instantes[0])) - t1) < mp.mpf(10) ** -45
    assert abs(mp.mpf(str(tr.instantes[1])) - t2) < mp.mpf(10) ** -45
    for s in PUNTOS_S:
        assert abs(_mpc(tr.en_s(_s(s))) - v_s(s)) < mp.mpf(10) ** -42 * abs(v_s(s))
    for t in ("0.00005", "0.0003", "0.0008", "0.01"):
        assert abs(mp.mpf(str(tr.evalua(Decimal(t)))) - v_t(mp.mpf(t))) < mp.mpf(10) ** -42
    # la transformada del nudo a (v − 1 con D1 ON, 0 antes) por diferencia de las de a mano
    tra = LT.resolver_laplace_a_tramos(_dos_diodos(), "a", modelos)
    s = mp.mpf(700)
    esperado = v_s(s) - (mp.mpf(1) / 1000 * 0)  # v_s incluye la fase OFF: se quita abajo
    fase0 = 10 * (1 - mp.exp(-s * t1)) / s - 10 * (1 - mp.exp(-(s + 1000) * t1)) / (s + 1000)
    esperado = esperado - fase0 - mp.exp(-s * t1) / s
    assert abs(_mpc(tra.en_s(_s(s))) - esperado) < mp.mpf(10) ** -42 * abs(esperado)


# --------------------------------------------------------------------------- #
# Sin cambio: lo mismo que el camino de estado fijo
# --------------------------------------------------------------------------- #

def test_sin_cambio_coincide_con_la_racional_de_estado_fijo():
    c = Circuit("fijo")
    c.add(comp("V1", "V", "5 V", {"+": "n1", "-": "0"}))
    c.add(comp("D1", "D", None, {"A": "n1", "K": "n2"}))
    c.add(comp("R1", "R", "1 kohm", {"1": "n2", "2": "n3"}))
    c.add(comp("C1", "C", "1 uF", {"1": "n3", "2": "0"}))
    c.add(comp("R2", "R", "1 kohm", {"1": "n3", "2": "0"}))
    tr = LT.resolver_laplace_a_tramos(c, "n3", {"D1": VG})
    assert len(tr.trozos) == 1 and tr.trozos[0].estados == {"D1": "ON"}
    assert tr.exacto is True
    fijo = resolver_laplace_con_diodos(c, "n3", {"D1": VG})
    assert fijo.ok and fijo.vs_texto == tr.trozos[0].informe.vs_texto
    # a mano: v∞ = 4,3/2, τ = (1k ∥ 1k)·C = 0,5 ms
    s = mp.mpf(321)
    esperado = mp.mpf("2.15") / s - mp.mpf("2.15") / (s + 2000)
    assert abs(_mpc(tr.en_s(_s(s))) - esperado) < mp.mpf(10) ** -45


def test_sin_almacenadores_es_el_dc_del_estado_como_escalon():
    c = Circuit("dc")
    c.add(comp("V1", "V", "5 V", {"+": "n1", "-": "0"}))
    c.add(comp("D1", "D", None, {"A": "n1", "K": "n2"}))
    c.add(comp("R1", "R", "1 kohm", {"1": "n2", "2": "0"}))
    tr = LT.resolver_laplace_a_tramos(c, "n2", {"D1": VG})
    assert len(tr.trozos) == 1
    assert abs(_mpc(tr.en_s(Decimal(4))) - mp.mpf("4.3") / 4) < mp.mpf(10) ** -45


# --------------------------------------------------------------------------- #
# Ciclo límite: Van der Pol a tramos contra un RK4 propio
# --------------------------------------------------------------------------- #

def _vdp():
    c = Circuit("vdp")
    c.add(comp("C1", "C", "100 uF", {"1": "x", "2": "0"}))
    c.add(comp("L1", "L", "10 mH", {"1": "x", "2": "y"}))
    c.add(comp("R9", "R", "1 ohm", {"1": "y", "2": "0"}))
    c.add(Component("G1", "G", q("50 mS"), {"+": "x", "-": "0"}, {"cp": "x", "cn": "0"}))
    c.add(comp("D1", "D", None, {"A": "x", "K": "p"}))
    c.add(comp("V8", "V", "1 V", {"+": "p", "-": "0"}))
    c.add(comp("D2", "D", None, {"A": "m", "K": "x"}))
    c.add(comp("V9", "V", "-1 V", {"+": "m", "-": "0"}))
    return c


def _vdp_laplace_rk4(s, t_fin, h=2e-7):
    """∫₀^{t_fin} v(t)·e^{−st} dt con un RK4 propio en coma flotante (Simpson
    compuesto sobre los pasos) de la misma red: nada del motor."""
    import math
    C, L, RL, g, Rd, VG_, VB = 100e-6, 10e-3, 1.0, 0.05, 5.0, 0.7, 1.0

    def der(v, i):
        idd = (v - VB - VG_) / Rd if v > VB + VG_ else (v + VB + VG_) / Rd if v < -VB - VG_ else 0.0
        return (g * v - i - idd) / C, (v - RL * i) / L
    v, i = 0.1, 0.0
    n = int(round(t_fin / h))
    n += n % 2
    acc = v
    for k in range(1, n + 1):
        a = der(v, i)
        b = der(v + h / 2 * a[0], i + h / 2 * a[1])
        c = der(v + h / 2 * b[0], i + h / 2 * b[1])
        d = der(v + h * c[0], i + h * c[1])
        v, i = (v + h / 6 * (a[0] + 2 * b[0] + 2 * c[0] + d[0]),
                i + h / 6 * (a[1] + 2 * b[1] + 2 * c[1] + d[1]))
        peso = 1 if k == n else (4 if k % 2 else 2)
        acc += peso * v * math.exp(-s * k * h)
    return acc * h / 3


@pytest.mark.slow
def test_ciclo_limite_factor_geometrico_contra_rk4_propio():
    modelos = {r: ModeloDiodo(r, "VGAMMA_RS", F(7, 10), F(5)) for r in ("D1", "D2")}
    tr = LT.resolver_laplace_a_tramos(_vdp(), "x", modelos, {"C1": F(1, 10), "L1": F(0)})
    assert tr.ciclo is not None
    i_a, per = tr.ciclo
    t_a = tr.trozos[i_a].t_ini
    assert tr.trozos[-1].t_fin is not None            # el último trozo cierra el ciclo
    with __import__("decimal").localcontext() as ctx:
        ctx.prec = 60
        assert abs((tr.trozos[-1].t_fin - t_a) - per) < Decimal("1e-40")
    # s tal que lo de después del cierre pese (e^{−s·t_a} ≈ e^{−2}) y la cola del
    # RK4 no (e^{−s·t_fin} = e^{−24})
    s = round(2 / float(t_a), 3)
    esperado = _vdp_laplace_rk4(s, 24 / s)
    got = float(tr.en_s(Decimal(repr(s)))[0])
    assert abs(got - esperado) < 2e-6 * abs(esperado), (got, esperado)
    # el tiempo, periódico tras el cierre
    with __import__("decimal").localcontext() as ctx:
        ctx.prec = 60                       # (a 28 cifras, t ya no caería en el mismo punto)
        t3, t0 = t_a + per * Decimal("3.25"), t_a + per * Decimal("0.25")
    # (2026-11-11) antes < 10⁻³⁰: el ciclo sin refinar era periódico exacto, un
    # artefacto del cierre a 10⁻²⁵; refinado, v(t) lleva el resto del transitorio
    # (≈ 10⁻²⁵, que decae), así que se repite a ese nivel y no a 10⁻³⁰. El contraste a
    # 50 cifras está en `test_circuits_laplace_tramos_ondas`
    assert abs(tr.evalua(t3) - tr.evalua(t0)) < Decimal("1e-20")
    with pytest.raises(EntradaInvalida, match="Re s > 0"):
        tr.en_s(Decimal(0))


# --------------------------------------------------------------------------- #
# Rechazos
# --------------------------------------------------------------------------- #

def test_rechaza_sin_diodos():
    with pytest.raises(EntradaInvalida, match="sin diodos"):
        LT.resolver_laplace_a_tramos(_clamp(), "n2", {})
    with pytest.raises(EntradaInvalida, match="horizonte"):
        LT.resolver_laplace_a_tramos(_clamp(), "n2", {"D1": VG}, horizonte=0)
    with pytest.raises(EntradaInvalida, match="float"):
        LT.resolver_laplace_a_tramos(_clamp(), "n2", {"D1": VG}, horizonte=0.5)


# --------------------------------------------------------------------------- #
# Fuentes con onda (vigésima tanda, 2026-11-10): antes se rehusaban
# --------------------------------------------------------------------------- #

def _seno(va="5 V", f="50"):
    return {"wave": {"type": "sine", "vo": q("0 V"), "va": q(va), "freq": Decimal(f),
                     "td": Decimal(0)}}


def test_media_onda_sin_almacenadores_regimen_periodico_contra_quad():
    """V1 = 5·sin(2π50t) → D1 (Vγ = 0,7) → R: v_o = max(0, v_s − 0,7), periódica desde
    t = 0. A mano: V(s) = [∫ de un periodo]/(1 − e^{−sT}), la integral con `quad`."""
    c = Circuit("media onda")
    c.add(Component("V1", "V", q("0 V"), {"+": "s", "-": "0"}, _seno()))
    c.add(comp("D1", "D", None, {"A": "s", "K": "o"}))
    c.add(comp("R1", "R", "1 kohm", {"1": "o", "2": "0"}))
    tr = LT.resolver_laplace_a_tramos(c, "o", {"D1": VG})
    assert tr.ciclo is not None and tr.ciclo[1] == Decimal("0.02")
    assert tr.exacto is False and tr.trozos[0].absoluto
    w = 2 * mp.pi * 50
    per = mp.mpf(1) / 50
    t1 = mp.asin(mp.mpf("0.7") / 5) / w
    assert abs(mp.mpf(str(tr.trozos[1].t_ini)) - t1) < mp.mpf(10) ** -45
    for s in (mp.mpf(30), mp.mpc(10, 200), mp.mpc(400, -50)):
        uno = mp.quad(lambda t: (5 * mp.sin(w * t) - mp.mpf("0.7")) * mp.exp(-s * t),
                      [t1, per / 4, per / 2 - t1])
        esperado = uno / (1 - mp.exp(-s * per))
        assert abs(_mpc(tr.en_s(_s(s))) - esperado) < mp.mpf(10) ** -40 * abs(esperado)
    # en el tiempo, también tras muchos periodos
    for t in ("0.003", "0.012", "0.7231"):
        esperado = max(mp.mpf(0), 5 * mp.sin(w * mp.mpf(t)) - mp.mpf("0.7"))
        assert abs(mp.mpf(str(tr.evalua(Decimal(t)))) - esperado) < mp.mpf(10) ** -40


def test_regimen_periodico_que_empieza_conduciendo():
    """Con offset (v_s = 2 + 5·sin) el diodo conduce al empezar cada periodo: el
    primer trozo del bloque que se repite no vale 0, y a s pequeño pesa (si el bloque
    empezara un trozo más tarde, la mutación que sobrevivía, V(s) cambiaría)."""
    c = Circuit("media onda con offset")
    c.add(Component("V1", "V", q("0 V"), {"+": "s", "-": "0"}, {"wave": {
        "type": "sine", "vo": q("2 V"), "va": q("5 V"), "freq": Decimal(50), "td": Decimal(0)}}))
    c.add(comp("D1", "D", None, {"A": "s", "K": "o"}))
    c.add(comp("R1", "R", "1 kohm", {"1": "o", "2": "0"}))
    tr = LT.resolver_laplace_a_tramos(c, "o", {"D1": VG})
    assert tr.ciclo is not None and tr.trozos[tr.ciclo[0]].estados == {"D1": "ON"}
    w = 2 * mp.pi * 50
    per = mp.mpf(1) / 50
    # deja de conducir cuando 2 + 5·sin = 0,7: sin = −0,26
    x = mp.asin(mp.mpf("0.26"))
    ta, tb = (mp.pi + x) / w, (2 * mp.pi - x) / w

    def v(t):
        return max(mp.mpf(0), 2 + 5 * mp.sin(w * t) - mp.mpf("0.7"))
    for s in (mp.mpf(3), mp.mpc(1, 40)):
        uno = mp.quad(lambda t: v(t) * mp.exp(-s * t), [0, per / 4, ta]) \
            + mp.quad(lambda t: v(t) * mp.exp(-s * t), [tb, per])
        esperado = uno / (1 - mp.exp(-s * per))
        assert abs(_mpc(tr.en_s(_s(s))) - esperado) < mp.mpf(10) ** -40 * abs(esperado)


def test_pulso_unico_sobre_el_clamp_a_mano():
    """El clamp de arriba con V1 = pulso de 5 V entre 1 y 3 ms (una sola vez) y C a 0:
    0 hasta 1 ms; carga OFF hasta 0,7 V; ON hasta 3 ms; después descarga ON hacia
    0,49 V (0,7·3/10·… por el divisor) hasta que v = 0,7 y OFF hacia 0."""
    c = Circuit("pulso")
    c.add(Component("V1", "V", q("0 V"), {"+": "n1", "-": "0"}, {"wave": {
        "type": "pulse", "v1": q("0 V"), "v2": q("5 V"), "td": Decimal("0.001"),
        "tr": Decimal(0), "tf": Decimal(0), "width": Decimal("0.002"), "period": Decimal(0)}}))
    for x in _clamp().components:
        if x.ref != "V1":
            c.add(x)
    tr = LT.resolver_laplace_a_tramos(c, "n2", {"D1": VG})
    assert [x.estados["D1"] for x in tr.trozos] == ["OFF", "OFF", "ON", "ON", "OFF"]
    tau1, tau2 = mp.mpf(3) / 1000, mp.mpf(21) / 10000
    ta = mp.mpf(1) / 1000
    tb = ta + tau1 * mp.log(5 / mp.mpf("4.3"))            # v llega a 0,7
    tc = mp.mpf(3) / 1000
    vc = mp.mpf("3.71") + (mp.mpf("0.7") - mp.mpf("3.71")) * mp.exp(-(tc - tb) / tau2)
    # tras el pulso, ON: v∞ = 0,7·3/10 = 0,21 (fuente a 0: Thévenin de 0,7 V por R2 ∥ R1)
    vinf = mp.mpf("0.21")
    td = tc + tau2 * mp.log((vc - vinf) / (mp.mpf("0.7") - vinf))
    assert abs(mp.mpf(str(tr.trozos[2].t_ini)) - tb) < mp.mpf(10) ** -44
    assert abs(mp.mpf(str(tr.trozos[4].t_ini)) - td) < mp.mpf(10) ** -44

    def v(t):
        if t < ta:
            return mp.mpf(0)
        if t < tb:
            return 5 * (1 - mp.exp(-(t - ta) / tau1))
        if t < tc:
            return mp.mpf("3.71") + (mp.mpf("0.7") - mp.mpf("3.71")) * mp.exp(-(t - tb) / tau2)
        if t < td:
            return vinf + (vc - vinf) * mp.exp(-(t - tc) / tau2)
        return mp.mpf("0.7") * mp.exp(-(t - td) / tau1)
    for t in ("0.0005", "0.0012", "0.002", "0.004", "0.02"):
        assert abs(mp.mpf(str(tr.evalua(Decimal(t)))) - v(mp.mpf(t))) < mp.mpf(10) ** -40, t
    for s in (mp.mpf(200), mp.mpc(50, 900)):
        esperado = mp.quad(lambda t: v(t) * mp.exp(-s * t), [ta, tb, tc, td, td + 0.01, mp.inf])
        assert abs(_mpc(tr.en_s(_s(s))) - esperado) < mp.mpf(10) ** -30 * abs(esperado)


def _rectificador():
    c = Circuit("rect")
    c.add(Component("V1", "V", q("0 V"), {"+": "s", "-": "0"}, _seno()))
    c.add(comp("D1", "D", None, {"A": "s", "K": "o"}))
    c.add(comp("C1", "C", "10 uF", {"1": "o", "2": "0"}))
    c.add(comp("R2", "R", "1 kohm", {"1": "o", "2": "0"}))
    return c, {"D1": ModeloDiodo("D1", "VGAMMA_RS", F(7, 10), F(100))}


def _rect_scipy(s, t_fin):
    """∫₀^{t_fin} v·e^{−st} dt de C·v' = max(0, (v_s − 0,7 − v)/Rs) − v/R, con Radau."""
    import numpy as np
    from scipy.integrate import solve_ivp

    def rhs(t, y):
        vs = 5 * np.sin(2 * np.pi * 50 * t)
        return [(max(0.0, (vs - 0.7 - y[0]) / 100.0) - y[0] / 1e3) / 10e-6,
                y[0] * np.exp(-s * t)]
    sol = solve_ivp(rhs, (0, t_fin), [0.0, 0.0], method="Radau", rtol=1e-11, atol=1e-14,
                    max_step=1e-5)
    return sol.y[1, -1]


def test_rectificador_con_filtro_regimen_periodico_contra_scipy():
    """Con condensador el régimen se cierra tras unos periodos; el factor geométrico y
    los trozos, contra la EDO integrada por Radau con el peso e^{−st} (e^{−40} al final)."""
    c, m = _rectificador()
    tr = LT.resolver_laplace_a_tramos(c, "o", m)
    assert tr.ciclo is not None and tr.ciclo[1] == Decimal("0.02") and tr.ciclo[0] > 0
    esperado = _rect_scipy(100.0, 0.4)
    assert abs(float(tr.en_s(Decimal(100))[0]) - esperado) < 1e-9 * abs(esperado)


def test_horizonte_da_la_transformada_finita():
    c, m = _rectificador()
    tr = LT.resolver_laplace_a_tramos(c, "o", m, horizonte="0.05")
    assert tr.truncada_en == Decimal("0.05") and tr.ciclo is None
    assert tr.trozos[-1].t_fin == Decimal("0.05")
    assert "finita" in tr.comprobacion and "FINITA" in tr.texto
    esperado = _rect_scipy(100.0, 0.05)
    assert abs(float(tr.en_s(Decimal(100))[0]) - esperado) < 1e-9 * abs(esperado)
    # la finita converge en cualquier s (también a la izquierda del eje)
    esperado = _rect_scipy(-20.0, 0.05)
    assert abs(float(tr.en_s(Decimal(-20))[0]) - esperado) < 1e-9 * abs(esperado)
    with pytest.raises(EntradaInvalida, match="pasa del horizonte"):
        tr.evalua(Decimal("0.06"))
    # la cola: M·e^{−σT}/σ con la cota de |v| que da quien llama
    cota = tr.cota_cola(Decimal(100), 5)
    assert abs(mp.mpf(str(cota)) - 5 * mp.exp(-5) / 100) < mp.mpf(10) ** -45
    with pytest.raises(EntradaInvalida, match="Re s > 0"):
        tr.cota_cola(Decimal(0), 5)
    # sin horizonte no hay cola que acotar
    entera = LT.resolver_laplace_a_tramos(_clamp(), "n2", {"D1": VG}, {"C1": F(1, 3)})
    assert entera.truncada_en is None and entera.cota_cola(Decimal(1), 5) == 0


def test_horizonte_con_fuentes_constantes_a_mano():
    """El clamp de arriba, finito hasta T = 2 ms: la integral a mano truncada."""
    tr = LT.resolver_laplace_a_tramos(_clamp(), "n2", {"D1": VG}, {"C1": F(1, 3)},
                                      horizonte="0.002")
    ts, _vc_s, _n3, vc_t = _clamp_mano()
    for s in (mp.mpf(100), mp.mpc(-30, 400)):
        esperado = mp.quad(lambda t: vc_t(t) * mp.exp(-s * t), [0, ts, mp.mpf("0.002")])
        assert abs(_mpc(tr.en_s(_s(s))) - esperado) < mp.mpf(10) ** -40 * abs(esperado)


def test_el_camino_de_estado_fijo_remite_a_la_transformada_a_tramos():
    with pytest.raises(EntradaInvalida, match="resolver_laplace_a_tramos"):
        resolver_laplace_con_diodos(_clamp(), "n2", {"D1": VG}, {"C1": F(1, 3)})


def test_bajo_demanda_se_rehusa(monkeypatch):
    """Cambios sin fin que no se cierran en un ciclo: se inyecta (los circuitos
    reales que lo dan, dos tanques sin pérdidas, tardan minutos)."""
    from academic_core.domain.circuits.circuits import transitorio_ondas as TO
    from academic_core.domain.circuits.circuits.transitorio import (
        SolucionTransitorio, TramoResuelto,
    )

    class _Sigue:
        def evalua(self, dt):
            return Decimal(0)

    def falso(tramos, ref, estado, traza=None, modelos=None, verifica=True):
        return SolucionTransitorio(ref, "C", "V", [TramoResuelto(
            Decimal(0), None, None, None, Decimal(0), None, "bajo demanda",
            {"D1": "OFF"}, terminos=(_Sigue(),), exacto=False)])
    monkeypatch.setattr(TO, "a_tramos", falso)
    with pytest.raises(EntradaInvalida, match="bajo demanda.*horizonte=T"):
        LT.resolver_laplace_a_tramos(_clamp(), "n2", {"D1": VG})


def test_el_contraste_por_cuadratura_falla_cerrado(monkeypatch):
    real = LT._cuadratura

    def torcida(trozos, ciclo, s):
        v, n = real(trozos, ciclo, s)
        return v * (1 + Decimal("1e-20")), n
    monkeypatch.setattr(LT, "_cuadratura", torcida)
    with pytest.raises(InvarianteRota, match="no cuadra con la cuadratura"):
        LT.resolver_laplace_a_tramos(_clamp(), "n2", {"D1": VG}, {"C1": F(1, 3)})


def test_sin_contraste_se_dice_y_no_se_rehusa(monkeypatch):
    monkeypatch.setattr(LT, "_TOPE_PANELES", 0)
    tr = LT.resolver_laplace_a_tramos(_clamp(), "n2", {"D1": VG}, {"C1": F(1, 3)})
    assert tr.comprobacion.startswith("sin contraste por cuadratura")
    _ts, vc_s, _n3, _vt = _clamp_mano()
    assert abs(_mpc(tr.en_s(Decimal(100))) - vc_s(mp.mpf(100))) < mp.mpf(10) ** -42
