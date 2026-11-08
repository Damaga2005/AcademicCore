# SPDX-License-Identifier: MIT
"""CI-2, diodos sin límites (2026-11-08): Zener con Rs, respaldo exhaustivo del LCP,
cruces certificados entre muestras y cola certificada del tramo sin final.

Oráculos independientes del motor:

* **Zener con Rs**: el regulador Vi —R— o —[Zener]— V1 tiene forma cerrada por tramos
  (corriente de ruptura (V1 − Vz − Vi)/(R + Rs), directa (Vi − V1 − Vγ)/(R + Rs), si no 0),
  en `Fraction`.
* **Respaldo del LCP**: un `resuelve_lcp` falso que no concluye o da un punto falso; la
  enumeración tiene que dar lo mismo que la forma cerrada.
* **Cruces y cola**: formas cerradas de redes RC y LC de primer y segundo orden y RK4.

No prueba: que Lemke falle de verdad en un circuito real con dependientes (solo con el
falso); el coste de la enumeración para N grande (exponencial).
"""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction as F

import pytest

from academic_core.domain.circuits.circuits import tramos_lcp
from academic_core.domain.circuits.circuits.pasos import Traza
from academic_core.domain.circuits.circuits.tramos import ModeloDiodo, solve_piecewise
from academic_core.domain.circuits.mna.errors import UnsupportedElementError
from tests.test_circuits_altet import red

VG, VZ, R = F(7, 10), F(5), F(1000)


def _num(x) -> str:
    x = F(x)
    return str(Decimal(x.numerator) / Decimal(x.denominator))


def _vo_mano(vi, v1, rs, vg=VG, vz=VZ, r=R):
    """Salida del regulador con Zener con Rs, a mano."""
    vi, v1 = F(vi), F(v1)
    i_brk = (v1 - vz - vi) / (r + rs)       # K→A
    if i_brk > 0:
        return vi + r * i_brk, "BRK"
    i_on = (vi - v1 - vg) / (r + rs)        # A→K
    if i_on > 0:
        return vi - r * i_on, "ON"
    return vi, "OFF"


def _reguladores(entradas, v1=10):
    cuerpo = ""
    for j, vi in enumerate(entradas, 1):
        cuerpo += (f"VI{j} a{j} 0 {_num(vi)}\nR{j} a{j} o{j} {R}\nD{j} o{j} k{j} DZ\n"
                   f"VK{j} k{j} 0 {v1}\n")
    return red(cuerpo + ".model DZ D\n")


@pytest.mark.parametrize("rs", [F(0), F(10), F(250), F(33, 2)])
@pytest.mark.parametrize("vi", [-20, -3, F(49, 10), 5, 6, F(107, 10), F(108, 10), 11, 30])
def test_zener_con_rs_contra_la_forma_cerrada(vi, rs):
    c = _reguladores([vi])
    s = solve_piecewise(c, {"D1": ModeloDiodo("D1", "ZENER", VG, rs, VZ)})
    vo, est = _vo_mano(vi, 10, rs)
    assert F(s.solucion.tensiones["o1"]) == vo
    assert s.estados["D1"] == est or vo == F(vi)   # en la frontera exacta, OFF y BRK/ON valen


def test_zener_con_rs_cambia_el_resultado():
    """Sensibilidad: con Rs la salida en ruptura deja de ser V1 − Vz."""
    c = _reguladores([0])
    s0 = solve_piecewise(c, {"D1": ModeloDiodo("D1", "ZENER", VG, F(0), VZ)})
    s1 = solve_piecewise(c, {"D1": ModeloDiodo("D1", "ZENER", VG, F(100), VZ)})
    assert F(s0.solucion.tensiones["o1"]) == 5
    assert F(s1.solucion.tensiones["o1"]) == F(1000) * 5 / 1100


def test_nueve_zener_con_rs_por_lcp_contra_la_forma_cerrada():
    """3⁹ estados: va por Lemke con el par inverso con Rs."""
    entradas = [-20, -3, 0, F(49, 10), 5, 6, F(108, 10), 11, 30]
    rss = [F(10), F(0), F(250), F(1), F(7), F(100), F(3), F(50), F(20)]
    c = _reguladores(entradas)
    modelos = {f"D{j}": ModeloDiodo(f"D{j}", "ZENER", VG, rs, VZ)
               for j, rs in enumerate(rss, 1)}
    traza = Traza()
    s = solve_piecewise(c, modelos, traza)
    assert s.metodo == "lcp"
    for j, (vi, rs) in enumerate(zip(entradas, rss), 1):
        assert F(s.solucion.tensiones[f"o{j}"]) == _vo_mano(vi, 10, rs)[0], j


def _diodos(entradas):
    cuerpo = ""
    for j, vi in enumerate(entradas, 1):
        cuerpo += f"VI{j} a{j} 0 {_num(vi)}\nR{j} a{j} o{j} 1000\nD{j} o{j} 0 DF\n"
    return red(cuerpo)


def _vo_diodo(vi):
    return F(7, 10) if F(vi) > F(7, 10) else F(vi)


ENTRADAS9 = [-5, 0, F(1, 2), F(7, 10), 1, 2, 5, -1, 10]


def _modelos9():
    return {f"D{j}": ModeloDiodo(f"D{j}") for j in range(1, 10)}


def test_exhaustivo_por_encima_de_ocho_decide_la_unicidad():
    s = solve_piecewise(_diodos(ENTRADAS9), _modelos9(), exhaustivo=True)
    assert s.metodo == "enumeracion" and s.unicidad == "exhaustiva"
    # D4 con vi = Vγ está en la frontera exacta: ON y OFF dan el mismo punto
    assert s.alternativas == 1
    for j, vi in enumerate(ENTRADAS9, 1):
        assert F(s.solucion.tensiones[f"o{j}"]) == _vo_diodo(vi)


def test_lemke_sin_conclusion_pasa_a_la_enumeracion(monkeypatch):
    def falso(*_a, **_k):
        raise UnsupportedElementError("rayo con M no semidefinida (falso)")
    monkeypatch.setattr(tramos_lcp, "resuelve_lcp", falso)
    traza = Traza()
    s = solve_piecewise(_diodos(ENTRADAS9), _modelos9(), traza)
    assert s.metodo == "enumeracion"
    assert any("respaldo" in p.regla for p in traza.pasos)
    for j, vi in enumerate(ENTRADAS9, 1):
        assert F(s.solucion.tensiones[f"o{j}"]) == _vo_diodo(vi)


def test_punto_de_lemke_falso_no_se_muestra(monkeypatch):
    """Un punto que no pasa el comprobador no se muestra: decide la enumeración."""
    def falso(_c, modelos, _t):
        return [{r: "ON" for r in modelos}], "no_comprobada"
    monkeypatch.setattr(tramos_lcp, "resuelve_lcp", falso)
    s = solve_piecewise(_diodos(ENTRADAS9), _modelos9())
    assert s.metodo == "enumeracion"
    for j, vi in enumerate(ENTRADAS9, 1):
        assert F(s.solucion.tensiones[f"o{j}"]) == _vo_diodo(vi)


def test_holgura_inversa_del_lcp_lleva_rs():
    """w = Vz + Rs·i + v_AK del par inverso, a mano: con i(K→A) = 1 mA por la fuente
    de corriente del estado base, V(o) = R·i y v_AK = R·i − V1."""
    c = _reguladores([0])
    modelos = {"D1": ModeloDiodo("D1", "ZENER", VG, F(100), VZ)}
    pares = tramos_lcp.pares_de(modelos)
    inverso = tramos_lcp.Par("D1", "R")
    i = F(1, 1000)
    y = tramos_lcp._dependientes(c, modelos, set(), pares, {inverso: i})
    assert y[pares.index(inverso)] == VZ + 100 * i + (R * i - 10)


def test_par_inverso_activo_del_lcp_lleva_rs():
    """Con el par inverso activo (fuente Vz − w en serie con Rs), i(K→A) a mano."""
    c = _reguladores([0])
    modelos = {"D1": ModeloDiodo("D1", "ZENER", VG, F(100), VZ)}
    pares = tramos_lcp.pares_de(modelos)
    inverso = tramos_lcp.Par("D1", "R")
    for w in (F(0), F(1, 2)):
        y = tramos_lcp._dependientes(c, modelos, {inverso}, pares, {inverso: w})
        assert y[pares.index(inverso)] == (10 - (VZ - w) - 0) / (R + 100)


# --------------------------------------------------------------------------- #
# Cruces certificados y cola (cruces.py)
# --------------------------------------------------------------------------- #

import math  # noqa: E402

from academic_core.domain.circuits.circuits import cruces  # noqa: E402
from academic_core.domain.circuits.circuits.laplace import Termino  # noqa: E402
from academic_core.domain.circuits.circuits.transitorio_general import Respuesta  # noqa: E402

TOL = Decimal("1e-30")


def _resp(terminos=(), senos=()):
    return Respuesta(Decimal(0), tuple(terminos), tuple(senos))


def _cte(k):
    return Termino("exp", (F(k), F(0)))


def test_un_cruce_entre_dos_muestras_se_encuentra():
    """h(t) = c₀ + A·cos(ωt), c₀ = A(1 − 10⁻⁶): baja de 0 un instante (anchura ~3·10⁻⁶ s)
    alrededor de t = π. Las dos muestras (3,125 y 3,1875) son positivas: el muestreo solo
    lo perdía. El primer cruce, a mano: arccos(−c₀/A)."""
    A, c0 = Decimal(1), Decimal(1) - Decimal("1e-6")
    h = cruces.Holgura(_resp([_cte(F(999999, 1000000))], [(Decimal(1), A, Decimal(0))]),
                       1, 0, TOL)
    a, b = Decimal("3.125"), Decimal("3.1875")
    assert h(a) > 0 and h(b) > 0
    t = h.primer_cruce(a, b)
    assert t is not None
    assert abs(float(t) - math.acos(-float(c0 / A))) < 1e-9


def test_sin_cruce_se_certifica_aunque_roce_el_umbral():
    """1 + cos t toca 0 en t = π (tangente): no baja de −tol, se certifica."""
    h = cruces.Holgura(_resp([_cte(1)], [(Decimal(1), Decimal(1), Decimal(0))]), 1, 0, TOL)
    assert h.primer_cruce(Decimal(3), Decimal(4)) is None


def test_la_derivada_coincide_con_la_diferencia_finita():
    """Oráculo: diferencia centrada a 50 cifras, en los cuatro tipos de término."""
    r = _resp([Termino("exp", (F(3), F(2))), Termino("t_exp", (F(-1, 2), F(1), 2)),
               Termino("sen_cos", (F(1), F(2), F(-1, 3), F(9))), _cte(F(7, 10))],
              [(Decimal(5), Decimal("0.3"), Decimal("-0.2"))])
    from academic_core.domain.circuits.circuits.contrato import con_precision
    with con_precision():
        for t in (Decimal("0.1"), Decimal("1.7"), Decimal(4)):
            e = Decimal("1e-13")   # truncado ~e² = 1e-26, redondeo ~1e-37
            fd = (r.evalua(t + e) - r.evalua(t - e)) / (2 * e)
            assert abs(cruces.deriva(r, t) - fd) < Decimal("1e-23")


def test_las_cotas_acotan_la_derivada_en_una_malla():
    r = _resp([Termino("exp", (F(3), F(2))), Termino("t_exp", (F(-1, 2), F(1), 2)),
               Termino("sen_cos", (F(1), F(2), F(-1, 3), F(9)))],
              [(Decimal(5), Decimal("0.3"), Decimal("-0.2"))])
    ms = cruces.modos(r)
    a, b = Decimal("0.5"), Decimal("2.5")
    d1 = cruces.cota(ms, a, b, 1)
    for k in range(201):
        t = a + (b - a) * k / 200
        assert abs(cruces.deriva(r, t)) <= d1


@pytest.mark.parametrize("terminos,senos,esperado", [
    ([Termino("exp", (F(1), F(1)))], [], "seguro"),                      # e^{-t} → 0 desde arriba
    ([Termino("exp", (F(-1), F(1)))], [], "seguro"),                     # −e^{-t}: |h| < tol al final
    ([_cte(F(-1, 1000)), Termino("exp", (F(1), F(1)))], [], "cruza"),    # tiende a −10⁻³
    ([_cte(1)], [(Decimal(1), Decimal(1), Decimal(0))], "seguro"),       # 1 + cos t: mínimo 0
    ([_cte(F(1, 2))], [(Decimal(1), Decimal(1), Decimal(0))], "cruza"),  # ½ + cos t
    ([_cte(1)], [(Decimal(1), Decimal("0.4"), Decimal(0)),
                 (Decimal(2).sqrt(), Decimal("0.4"), Decimal(0))], "seguro"),
    ([_cte(F(1, 2))], [(Decimal(1), Decimal("0.4"), Decimal(0)),
                       (Decimal(2).sqrt(), Decimal("0.4"), Decimal(0))], "indecidible"),
    ([Termino("t_exp", (F(1), F(0), 1))], [], "seguro"),                 # t: crece en positivo
    ([_cte(3), Termino("t_exp", (F(-1), F(0), 1))], [], "cruza"),        # 3 − t
    ([_cte(-10), Termino("exp", (F(1), F(-1)))], [], "seguro"),          # e^{t} − 10, en τ = 100
    ([_cte(10), Termino("exp", (F(-1), F(-1)))], [], "cruza"),           # 10 − e^{t}
    ([Termino("sen_cos", (F(1), F(0), F(0), F(1))), Termino("t_exp", (F(1), F(0), 1))], [],
     "seguro"),                                                          # t + cos t, en τ = 100
])
def test_veredicto_de_la_cola(terminos, senos, esperado):
    h = cruces.Holgura(_resp(terminos, senos), 1, 0, TOL)
    assert h.cola(Decimal(100)) == esperado


def test_cola_que_aun_no_se_sabe_sigue():
    """e^{t} − 10 en τ = 1: aún no domina; en τ = 100, sí."""
    h = cruces.Holgura(_resp([_cte(-10), Termino("exp", (F(1), F(-1)))]), 1, 0, TOL)
    assert h.cola(Decimal(1)) == "sigue"


# --------------------------------------------------------------------------- #
# Tramo sin final con polos que no decaen (LC sin pérdidas): antes se rehusaba
# --------------------------------------------------------------------------- #

from academic_core.domain.circuits.circuit import Circuit, Component  # noqa: E402
from academic_core.domain.circuits.circuits import transitorio as T  # noqa: E402
from academic_core.domain.circuits.units import parse_quantity as _q  # noqa: E402

W = 1000.0          # 1/√(LC) con L = 10 mH y C = 100 µF


def _lc(vk):
    c = Circuit("lc")
    c.add(Component("V1", "V", _q("5 V"), {"+": "a", "-": "0"}))
    c.add(Component("L1", "L", _q("10 mH"), {"1": "a", "2": "b"}))
    c.add(Component("C1", "C", _q("100 uF"), {"1": "b", "2": "0"}))
    c.add(Component("D1", "D", None, {"A": "b", "K": "k"}))
    c.add(Component("V2", "V", _q(f"{vk} V"), {"+": "k", "-": "0"}))
    return T.solve_con_diodos([T.Tramo(c, F(0), None)], "C1",
                              {"D1": ModeloDiodo("D1", "VGAMMA", F(7, 10))},
                              T.EstadoInicial("valores", valores={"C1": F(0), "L1": F(0)}),
                              Traza())


def test_lc_sin_perdidas_y_diodo_que_nunca_conduce():
    """v_C = 5(1 − cos ωt) ≤ 10 < 12,7: el diodo no conduce nunca (forma cerrada)."""
    s = _lc(12)
    for t in (0.0005, 0.00314, 0.01, 1.0, 1000.0):
        assert abs(float(s.evalua(Decimal(repr(t)))) - 5 * (1 - math.cos(W * t))) < 1e-9


def test_lc_sin_perdidas_con_diodo_que_conduce_una_vez():
    """A mano: (1) v = 5(1 − cos ωt) hasta 8,7 V en t₁ = arccos(−0,74)/ω; (2) el diodo
    clava v en 8,7 y la corriente de L baja en recta, i = i₁ − 3,7·(t − t₁)/L, hasta 0
    en t₂; (3) v = 5 + 3,7·cos ω(t − t₂), que toca 8,7 sin pasarlo (tangente: la
    cola se certifica)."""
    s = _lc(8)
    t1 = math.acos(-0.74) / W
    i1 = 5 * 100e-6 * W * math.sin(W * t1)
    t2 = t1 + i1 * 10e-3 / 3.7

    def mano(t):
        if t <= t1:
            return 5 * (1 - math.cos(W * t))
        if t <= t2:
            return 8.7
        return 5 + 3.7 * math.cos(W * (t - t2))
    for t in (t1 / 2, (t1 + t2) / 2, t2 + 0.001, t2 + 0.0047, 10.0, 12345.678):
        assert abs(float(s.evalua(Decimal(repr(t)))) - mano(t)) < 1e-7, t
    estados = [tr.estados.get("D1") for tr in s.tramos if tr.estados]
    assert estados == ["OFF", "ON", "OFF"]


@pytest.mark.perf
def test_sffm_con_diodo_en_tramo_sin_final_contra_rk4():
    """Lenta (~8 min: ~45 componentes de Bessel, un fasor por componente y segmento).

    SFFM 10·sin(2π·1000t + sin 2π·250t) → D1 → R1 = 100 Ω → C1 = 10 µF ∥ R2 = 100 Ω,
    sin t_fin. Antes se rehusaba; ahora se repite con T = mcm(1 ms, 4 ms) = 4 ms.
    Oráculo: RK4 independiente (diodo Vγ = 0,7 ideal) hasta 80 ms, pasado el cierre."""
    c = Circuit("rsffm")
    c.add(Component("V1", "V", _q("0 V"), {"+": "s", "-": "0"},
                    {"wave": {"type": "sffm", "vo": _q("0 V"), "va": _q("10 V"),
                              "fc": Decimal(1000), "mdi": Decimal(1), "fs": Decimal(250)}}))
    c.add(Component("D1", "D", None, {"A": "s", "K": "a"}))
    c.add(Component("R1", "R", _q("100 ohm"), {"1": "a", "2": "o"}))
    c.add(Component("C1", "C", _q("10 uF"), {"1": "o", "2": "0"}))
    c.add(Component("R2", "R", _q("100 ohm"), {"1": "o", "2": "0"}))
    tz = Traza()
    s = T.solve_con_diodos([T.Tramo(c, F(0), None)], "C1",
                           {"D1": ModeloDiodo("D1", "VGAMMA", F(7, 10))},
                           T.EstadoInicial("valor", F(0)), tz)
    assert any("se repite" in p.regla for p in tz.pasos)
    assert s.tramos[-1].t_fin is None
    cierre = float(s.tramos[-1].t_ini)

    def deriv(t, v):
        vs = 10 * math.sin(2 * math.pi * 1000 * t + math.sin(2 * math.pi * 250 * t))
        i = max(0.0, (vs - 0.7 - v) / 100)
        return (i - v / 100) / 1e-5

    v, h, t = 0.0, 1e-7, 0.0
    fin = max(0.08, cierre + 0.02)
    n = int(round(fin / h))
    for j in range(1, n + 1):
        k1 = deriv(t, v)
        k2 = deriv(t + h / 2, v + h / 2 * k1)
        k3 = deriv(t + h / 2, v + h / 2 * k2)
        k4 = deriv(t + h, v + h * k3)
        v += h / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
        t = j * h
        if j % 7919 == 0:
            assert abs(float(s.evalua(Decimal(repr(round(t, 7))))) - v) < 1e-6, t


# --------------------------------------------------------------------------- #
# Lemke falla de verdad (2026-11-08, sexta ronda): transconductancias cruzadas
# --------------------------------------------------------------------------- #
#
# Núcleo de dos diodos con fuentes G (convenio SPICE del parser: «G n+ n- nc+ nc-
# gm» saca gm·v(nc) de n+ y la mete en n-) que hacen M no semidefinida, más 7
# ramas de relleno (9 diodos: va por Lemke). Lemke acaba en un rayo aunque haya
# solución: decide la enumeración. Oráculo: las 4 combinaciones del núcleo a mano
# con `Fraction` (sistema 2×2 propio, no el MNA del motor).

LEMKE_REAL = [(-1, 3, -2, -3, -2, 0), (-1, -2, -2, -3, -2, 0), (2, 1, -2, -3, -2, 0)]


def _nucleo(v1, v2, g12, g21, g11, g22):
    s = (f"V1 a1 0 {v1}\nR1 a1 n1 1\nD1 n1 0 DF\nV2 a2 0 {v2}\nR2 a2 n2 1\nD2 n2 0 DF\n"
         f"G1 0 n1 n2 0 {g12}\nG2 0 n2 n1 0 {g21}\nG3 0 n1 n1 0 {g11}\nG4 0 n2 n2 0 {g22}\n")
    s += "".join(f"VF{j} f{j} 0 {j}\nRF{j} f{j} g{j} 1\nD{j + 2} g{j} 0 DF\n" for j in range(1, 8))
    return red(s)


def _nucleo_mano(v1, v2, g12, g21, g11, g22, vg=F(7, 10)):
    """i_k = V_k − x_k + g_kj·x_j + g_kk·x_k (KCL en n_k); ON: x_k = Vγ, i_k ≥ 0;
    OFF: i_k = 0, x_k ≤ Vγ."""
    import itertools
    sols = []
    for s1, s2 in itertools.product(("ON", "OFF"), repeat=2):
        A, b = [[F(0)] * 2 for _ in range(2)], [F(0)] * 2
        for k, (s, V, gkj, gkk) in enumerate([(s1, v1, g12, g11), (s2, v2, g21, g22)]):
            if s == "ON":
                A[k][k], b[k] = F(1), vg
            else:
                A[k][k], A[k][1 - k], b[k] = F(gkk - 1), F(gkj), F(-V)
        det = A[0][0] * A[1][1] - A[0][1] * A[1][0]
        if det == 0:
            continue
        x = [(b[0] * A[1][1] - A[0][1] * b[1]) / det, (A[0][0] * b[1] - A[1][0] * b[0]) / det]
        i = [v1 - x[0] + g12 * x[1] + g11 * x[0], v2 - x[1] + g21 * x[0] + g22 * x[1]]
        if all((i[k] >= 0) if s == "ON" else (x[k] <= vg) for k, s in enumerate((s1, s2))):
            sols.append(((s1, s2), x))
    return sols


@pytest.mark.parametrize("p", LEMKE_REAL)
def test_lemke_acaba_en_rayo_en_un_circuito_real_y_decide_la_enumeracion(p):
    c = _nucleo(*p)
    modelos = _modelos9()
    with pytest.raises(UnsupportedElementError, match="rayo"):
        tramos_lcp.resuelve_lcp(c, modelos, Traza())   # el fallo es de Lemke, sin falso
    traza = Traza()
    s = solve_piecewise(c, modelos, traza)
    assert s.metodo == "enumeracion"
    assert any("respaldo" in p_.regla for p_ in traza.pasos)
    [(estados, x)] = _nucleo_mano(*p)                 # una sola solución a mano
    assert (s.estados["D1"], s.estados["D2"]) == estados
    assert [F(s.solucion.tensiones["n1"]), F(s.solucion.tensiones["n2"])] == x
    for j in range(1, 8):                              # relleno: VFj por 1 Ω a un diodo
        assert F(s.solucion.tensiones[f"g{j}"]) == F(7, 10)
    # la enumeración exhaustiva cuenta: ningún otro estado cuadra
    assert solve_piecewise(c, modelos, exhaustivo=True).alternativas == 0


def test_el_oraculo_del_nucleo_usa_el_convenio_del_parser():
    """Sensibilidad del oráculo: con la G al revés la solución a mano es otra."""
    p = LEMKE_REAL[0]
    q = (p[0], p[1], -p[2], -p[3], -p[4], -p[5])
    assert _nucleo_mano(*p) != _nucleo_mano(*q)


# --------------------------------------------------------------------------- #
# Ciclo límite real (2026-11-08, sexta ronda): oscilador con resistencia negativa
# --------------------------------------------------------------------------- #
#
# C1 = 100 µF ∥ (L1 = 10 mH + 1 Ω) ∥ G1 (−50 mS: inyecta 0,05·v_x en x) y dos
# diodos con Rs = 5 Ω a ±1 V que limitan la amplitud: oscilador de Van der Pol a
# tramos, con fuentes constantes. Antes conmutaba para siempre y no acababa.

def _vdp():
    c = Circuit("vdp")
    c.add(Component("C1", "C", _q("100 uF"), {"1": "x", "2": "0"}))
    c.add(Component("L1", "L", _q("10 mH"), {"1": "x", "2": "y"}))
    c.add(Component("R9", "R", _q("1 ohm"), {"1": "y", "2": "0"}))
    # convenio canónico (no el de SPICE): G entrega gm·v(cp, cn) por «+»
    c.add(Component("G1", "G", _q("50 mS"), {"+": "x", "-": "0"}, {"cp": "x", "cn": "0"}))
    c.add(Component("D1", "D", None, {"A": "x", "K": "p"}))
    c.add(Component("V8", "V", _q("1 V"), {"+": "p", "-": "0"}))
    c.add(Component("D2", "D", None, {"A": "m", "K": "x"}))
    c.add(Component("V9", "V", _q("-1 V"), {"+": "m", "-": "0"}))
    return c


def _vdp_rk4(t_fin, h=1e-7):
    """RK4 propio en float de la misma red (diodo Vγ + Rs como conductancia a tramos)."""
    C, L, RL, g, Rd, VG, VB = 100e-6, 10e-3, 1.0, 0.05, 5.0, 0.7, 1.0

    def der(v, i):
        idd = (v - VB - VG) / Rd if v > VB + VG else (v + VB + VG) / Rd if v < -VB - VG else 0.0
        return (g * v - i - idd) / C, (v - RL * i) / L
    v, i, t, out, cruces = 0.1, 0.0, 0.0, [], []
    for n in range(1, int(round(t_fin / h)) + 1):
        a = der(v, i)
        b = der(v + h / 2 * a[0], i + h / 2 * a[1])
        c = der(v + h / 2 * b[0], i + h / 2 * b[1])
        d = der(v + h * c[0], i + h * c[1])
        v2 = v + h / 6 * (a[0] + 2 * b[0] + 2 * c[0] + d[0])
        i = i + h / 6 * (a[1] + 2 * b[1] + 2 * c[1] + d[1])
        if v < 0 <= v2:
            cruces.append(t + h * (-v) / (v2 - v))
        v, t = v2, n * h
        if n % 997 == 0:
            out.append((t, v))
    return out, cruces


def test_ciclo_limite_de_un_oscilador_con_resistencia_negativa_contra_rk4():
    tz = Traza()
    s = T.solve_con_diodos([T.Tramo(_vdp(), F(0), None)], "C1",
                           {r: ModeloDiodo(r, "VGAMMA_RS", F(7, 10), F(5)) for r in ("D1", "D2")},
                           T.EstadoInicial("valores", valores={"C1": F(1, 10), "L1": F(0)}), tz)
    assert any("ciclo límite" in p.regla for p in tz.pasos)
    assert s.tramos[-1].t_fin is None
    cierre = float(s.tramos[-1].t_ini)
    muestras, cruces = _vdp_rk4(cierre + 0.05)
    # periodo: el del ciclo que se repite contra los cruces por cero del RK4
    periodo = float(s.tramos[-1].terminos[0].periodo)
    periodo_rk4 = cruces[-1] - cruces[-2]
    assert abs(periodo - periodo_rk4) < 1e-8, (periodo, periodo_rk4)
    # la forma de onda, también 50 ms después del cierre (ya con el ciclo repetido)
    for t, v in muestras:
        assert abs(float(s.evalua(Decimal(repr(t)))) - v) < 2e-6, t


def test_poincare_cierra_un_ciclo_que_converge():
    """Unidad: estados que convergen geométricamente en la misma sección."""
    from academic_core.domain.circuits.circuits.transitorio_general import _Poincare
    pc = _Poincare()
    for k in range(200):
        r = pc.anota("A", Decimal(k), {"C1": F(1) + F(1, 2) ** k}, k)
        if r is not None:
            q, (t_a, _i), cambio = r
            assert q == 1 and t_a == Decimal(k - 1) and cambio <= Decimal("1e-25")
            return
    pytest.fail("no cerró")


def test_poincare_cierra_un_ciclo_de_dos_vueltas():
    from academic_core.domain.circuits.circuits.transitorio_general import _Poincare
    pc = _Poincare()
    for k in range(400):
        x = (F(1) if k % 2 else F(3)) + F(1, 2) ** k
        r = pc.anota("A", Decimal(k), {"C1": x}, k)
        if r is not None:
            assert r[0] == 2
            return
    pytest.fail("no cerró")


def test_poincare_pasa_a_bajo_demanda_lo_que_no_converge():
    """Rotación irracional: el estado en la sección no se repite nunca. Antes se
    rehusaba; desde la séptima ronda `anota` pide seguir bajo demanda, con trozos
    del largo de las últimas `VENTANA` vueltas."""
    from academic_core.domain.circuits.circuits.transitorio_general import _Poincare
    pc = _Poincare()
    for k in range(1000):
        x = F(math.cos(k * math.sqrt(2))).limit_denominator(10 ** 12)
        r = pc.anota("A", Decimal(k), {"C1": x}, k)
        if r is not None:
            assert r[0] == "perezoso" and (k + 1) % 50 == 0 and r[1] == Decimal(50), (k, r)
            assert "no converge a un ciclo" in r[2]
            return
    pytest.fail("no pidió seguir bajo demanda")


# --------------------------------------------------------------------------- #
# Castañeteo real en la frontera (2026-11-08, sexta ronda)
# --------------------------------------------------------------------------- #
#
# I1 = 1 mA carga C1 = 1 µF (y R2 = 1 kΩ + C2 = 1 µF); el diodo cuelga de x por
# V0 = 0 V y F1 inyecta β·i(V0) en x. Con β = 2 (realimentación positiva), al
# llegar v_x a Vγ: ON exige i_D = (I1 − i_R2)/(1 − β) < 0 y OFF exige v_x > Vγ; los
# estados se alternan sin que avance t. Un modelo pasivo no lo hace (los sistemas
# de complementariedad pasivos no son de Zeno). A mano, hasta ahí:
# d = v − u: d' = 1000 − 2000·d, v + u = 1000·t → v = 500·t + (1 − e^(−2000t))/4.

def _realimentado(beta):
    c = Circuit("z")
    c.add(Component("I1", "I", _q("1 mA"), {"+": "x", "-": "0"}))
    c.add(Component("C1", "C", _q("1 uF"), {"1": "x", "2": "0"}))
    c.add(Component("V0", "V", _q("0 V"), {"+": "x", "-": "d"}))
    c.add(Component("D1", "D", None, {"A": "d", "K": "0"}))
    c.add(Component("R2", "R", _q("1 kohm"), {"1": "x", "2": "e"}))
    c.add(Component("C2", "C", _q("1 uF"), {"1": "e", "2": "0"}))
    c.add(Component("F1", "F", _q(beta), {"+": "x", "-": "0"}, {"control_ref": "V0"}))
    return T.solve_con_diodos([T.Tramo(c, F(0), F(1, 100))], "C1",
                              {"D1": ModeloDiodo("D1", "VGAMMA", F(7, 10))},
                              T.EstadoInicial("valores", valores={"C1": F(0), "C2": F(0)}),
                              Traza())


def _t_umbral():
    a, b = 0.0, 0.01                                   # v(t) = 0,7 por bisección propia
    for _ in range(200):
        m = (a + b) / 2
        a, b = (m, b) if 500 * m + (1 - math.exp(-2000 * m)) / 4 < 0.7 else (a, m)
    return a


def test_castaneteo_real_en_la_frontera_no_tiene_solucion_donde_dice_la_mano():
    """Séptima ronda: ya no se rehúsa porque los cambios den vueltas, sino porque se
    prueban los 2 estados y ninguno vale (la mano: ON pide i_D < 0, OFF pide v > Vγ)."""
    from academic_core.domain.circuits.circuits.invariantes import InvarianteRota
    a = _t_umbral()
    with pytest.raises(InvarianteRota, match="ningún estado de los diodos sigue valiendo"
                                             r" \(probados los 2") as exc:
        _realimentado("2")
    t = float(str(exc.value).split("t = ")[1].split(" ")[0])
    assert abs(t - a) < 1e-12, (t, a)


def test_con_realimentacion_negativa_no_castanetea():
    """Contraste: con β = −2, ON da i_D = (I1 − i_R2)/3 > 0 y el diodo conduce."""
    s = _realimentado("-2")
    assert [tr.estados.get("D1") for tr in s.tramos if tr.estados] == ["OFF", "ON"]
    assert abs(float(s.evalua(Decimal("0.005"))) - 0.7) < 1e-20


# --------------------------------------------------------------------------- #
# Subarmónico real (2026-11-08, sexta ronda): el oscilador de arriba, forzado
# --------------------------------------------------------------------------- #
#
# Una red pasiva de R, L, C y diodos (característica monótona) forzada por una
# senoide es incrementalmente pasiva: su régimen es único y del periodo de la
# fuente (un barrido en float no dio otro). Con la resistencia negativa sí hay
# subarmónicos: a 460 Hz (≈ 3 × 153,7 Hz, la del ciclo límite) y 30 V por 100 Ω,
# el oscilador se engancha 1:3.

def _vdp_forzado_rk4(A, f, t_fin, h=1e-7):
    C, L, RL, g, Rd, VG, VB, Rf = 100e-6, 10e-3, 1.0, 0.05, 5.0, 0.7, 1.0, 100.0
    w = 2 * math.pi * f

    def der(t, v, i):
        idd = (v - VB - VG) / Rd if v > VB + VG else (v + VB + VG) / Rd if v < -VB - VG else 0.0
        return (g * v - i - idd + (A * math.sin(w * t) - v) / Rf) / C, (v - RL * i) / L
    v, i, t, out = 0.1, 0.0, 0.0, []
    for n in range(1, int(round(t_fin / h)) + 1):
        a = der(t, v, i)
        b = der(t + h / 2, v + h / 2 * a[0], i + h / 2 * a[1])
        c = der(t + h / 2, v + h / 2 * b[0], i + h / 2 * b[1])
        d = der(t + h, v + h * c[0], i + h * c[1])
        v += h / 6 * (a[0] + 2 * b[0] + 2 * c[0] + d[0])
        i += h / 6 * (a[1] + 2 * b[1] + 2 * c[1] + d[1])
        t = n * h
        out.append((t, v))
    return out


@pytest.mark.perf
def test_subarmonico_de_orden_3_en_un_oscilador_forzado_contra_rk4():
    """Lenta (23–40 min: 101 periodos con 3–4 segmentos cada uno)."""
    c = _vdp()
    c.add(Component("V7", "V", _q("0 V"), {"+": "s", "-": "0"},
                    {"wave": {"type": "sine", "vo": _q("0 V"), "va": _q("30 V"),
                              "freq": Decimal(460), "td": Decimal(0)}}))
    c.add(Component("R7", "R", _q("100 ohm"), {"1": "s", "2": "x"}))
    tz = Traza()
    s = T.solve_con_diodos([T.Tramo(c, F(0), None)], "C1",
                           {r: ModeloDiodo(r, "VGAMMA_RS", F(7, 10), F(5)) for r in ("D1", "D2")},
                           T.EstadoInicial("valores", valores={"C1": F(1, 10), "L1": F(0)}), tz)
    assert any("cada 3 periodos" in p.regla for p in tz.pasos)
    cierre = float(s.tramos[-1].t_ini)
    rk = _vdp_forzado_rk4(30, 460, cierre + 0.03)
    for t, v in rk[::1009]:
        assert abs(float(s.evalua(Decimal(repr(round(t, 7))))) - v) < 1e-5, t
    # el orden es 3 de verdad: x(t + T) ≠ x(t) y x(t + 3T) = x(t), en el RK4
    paso = int(round(1 / 460 / 1e-7))
    assert max(abs(rk[-1 - j][1] - rk[-1 - j - paso][1]) for j in range(paso)) > 0.1


@pytest.mark.perf
def test_oscilador_forzado_sin_regimen_periodico_sigue_bajo_demanda_contra_rk4():
    """Lenta (~40 min: 200 periodos y unos pocos más). A 307 Hz y 3 V no hay
    enganche: el RK4 propio, 2000 periodos, no repite ningún q ≤ 200 mejor que
    0,05 V en la sección. Sexta ronda: se rehusaba; séptima: sigue bajo demanda y
    cada periodo pedido se contrasta con el RK4."""
    h, por = 1 / 307 / 800, 800
    rk = _vdp_forzado_rk4(3, 307, 2000 / 307, h=h)
    sec = [rk[j * por - 1][1] for j in range(1, 2001)]
    ult = sec[-400:]
    assert min(max(abs(ult[-1 - k] - ult[-1 - k - q]) for k in range(100))
               for q in range(1, 201)) > 0.01
    c = _vdp()
    c.add(Component("V7", "V", _q("0 V"), {"+": "s", "-": "0"},
                    {"wave": {"type": "sine", "vo": _q("0 V"), "va": _q("3 V"),
                              "freq": Decimal(307), "td": Decimal(0)}}))
    c.add(Component("R7", "R", _q("100 ohm"), {"1": "s", "2": "x"}))
    tz = Traza()
    s = T.solve_con_diodos([T.Tramo(c, F(0), None)], "C1",
                           {r: ModeloDiodo(r, "VGAMMA_RS", F(7, 10), F(5)) for r in ("D1", "D2")},
                           T.EstadoInicial("valores", valores={"C1": F(1, 10), "L1": F(0)}),
                           tz)
    assert any("bajo demanda" in p.regla for p in tz.pasos)
    inicio = float(s.tramos[-1].t_ini)
    rk = _vdp_forzado_rk4(3, 307, inicio + 3 / 307)
    for t, v in rk[int(inicio / 1e-7)::997]:
        assert abs(float(s.evalua(Decimal(repr(round(t, 7))))) - v) < 1e-4, t


# --------------------------------------------------------------------------- #
# Séptima ronda: el estado en la frontera se elige entre todos
# --------------------------------------------------------------------------- #
#
# Antes, en la frontera se cambiaban a ciegas los diodos cuya holgura fallaba; si
# eso daba vueltas o llevaba a un estado sin solución, se rehusaba. Ahora se prueban
# todos los estados y vale el que, para cada holgura, es ≥ 0 o, si es 0, tiene la
# primera derivada no nula positiva (`cruces.chorro`).

def _paralelo(ref):
    """I1 = 1 mA carga C1 (y R2 + C2, como `_realimentado`); D1 y D2 iguales, en
    paralelo con C1: llegan a Vγ a la vez. ON–ON son dos fuentes ideales en paralelo
    (sin solución); ON–OFF y OFF–ON valen y dan la misma x(t)."""
    c = Circuit("p")
    c.add(Component("I1", "I", _q("1 mA"), {"+": "x", "-": "0"}))
    c.add(Component("C1", "C", _q("1 uF"), {"1": "x", "2": "0"}))
    c.add(Component("R2", "R", _q("1 kohm"), {"1": "x", "2": "e"}))
    c.add(Component("C2", "C", _q("1 uF"), {"1": "e", "2": "0"}))
    c.add(Component("D1", "D", None, {"A": "x", "K": "0"}))
    c.add(Component("D2", "D", None, {"A": "x", "K": "0"}))
    tz = Traza()
    s = T.solve_con_diodos([T.Tramo(c, F(0), F(1, 100))], ref,
                           {d: ModeloDiodo(d, "VGAMMA", F(7, 10)) for d in ("D1", "D2")},
                           T.EstadoInicial("valores", valores={"C1": F(0), "C2": F(0)}), tz)
    return s, tz


def test_dos_diodos_iguales_en_paralelo_ya_no_dan_sistema_singular():
    """Antes: «sistema singular» (ON–ON). A mano: v = 500t + (1 − e^(−2000t))/4 hasta
    t* (v = 0,7) y luego v = 0,7; u = v_C2 = 500t − (1 − e^(−2000t))/4 hasta t* y luego
    u = 0,7 − (0,7 − u*)·e^(−(t − t*)/1 ms)."""
    ts = _t_umbral()
    s1, tz = _paralelo("C1")
    assert s1.continuacion_unica
    assert any("2 de 4 estados que valen" in p.regla for p in tz.pasos)
    assert abs(float(s1.tramos[1].t_ini) - ts) < 1e-12
    assert abs(float(s1.evalua(Decimal("0.005"))) - 0.7) < 1e-20
    s2, _ = _paralelo("C2")
    us = 500 * ts - (1 - math.exp(-2000 * ts)) / 4
    for t in (0.0005, 0.002, 0.008):
        u = (500 * t - (1 - math.exp(-2000 * t)) / 4 if t < ts
             else 0.7 - (0.7 - us) * math.exp(-(t - ts) / 1e-3))
        assert abs(float(s2.evalua(Decimal(repr(t)))) - u) < 1e-12, t


def _vuelta(ref):
    """Dos C de 1 µF cargadas con 1 mA llegan a Vγ = 0,7 V en t = 0,7 ms exactos; los
    diodos se acoplan con F (K = [[1, −2], [2, −3]]: C·v' = I − K·i). Cambiar los dos
    a la vez da vueltas: ON–ON pide i = K⁻¹·(1, 1) mA = (−1, −1) mA y vuelve a OFF–OFF.
    El único estado que vale es D1 ON, D2 OFF: i1 = 1 mA y v2' = (1 − 2) mA/C < 0."""
    c = Circuit("v")
    for k in ("1", "2"):
        c.add(Component("I" + k, "I", _q("1 mA"), {"+": "x" + k, "-": "0"}))
        c.add(Component("C" + k, "C", _q("1 uF"), {"1": "x" + k, "2": "0"}))
        c.add(Component("V0" + k, "V", _q("0 V"), {"+": "x" + k, "-": "d" + k}))
        c.add(Component("D" + k, "D", None, {"A": "d" + k, "K": "0"}))
    c.add(Component("F12", "F", _q("2"), {"+": "x1", "-": "0"}, {"control_ref": "V02"}))
    c.add(Component("F21", "F", _q("-2"), {"+": "x2", "-": "0"}, {"control_ref": "V01"}))
    c.add(Component("F22", "F", _q("4"), {"+": "x2", "-": "0"}, {"control_ref": "V02"}))
    tz = Traza()
    s = T.solve_con_diodos([T.Tramo(c, F(0), F(2, 1000))], ref,
                           {d: ModeloDiodo(d, "VGAMMA", F(7, 10)) for d in ("D1", "D2")},
                           T.EstadoInicial("valores", valores={"C1": F(0), "C2": F(0)}), tz)
    return s, tz


def test_cambiar_a_ciegas_da_vueltas_pero_un_estado_vale():
    """Antes: «los estados oscilan». A mano: v1 = 0,7 y v2 = 0,7 − 1000·(t − 0,7 ms)."""
    s1, tz = _vuelta("C1")
    assert [tr.estados for tr in s1.tramos] == [{"D1": "OFF", "D2": "OFF"},
                                                {"D1": "ON", "D2": "OFF"}]
    assert any("1 de 4 estados que valen" in p.regla for p in tz.pasos)
    assert abs(s1.evalua(Decimal("0.002")) - Decimal("0.7")) < Decimal("1e-40")
    s2, _ = _vuelta("C2")
    for t in ("0.0003", "0.0012", "0.002"):
        tt = Decimal(t)
        v = tt * 1000 if tt < Decimal("0.0007") else Decimal("0.7") - 1000 * (tt - Decimal("0.0007"))
        assert abs(s2.evalua(tt) - v) < Decimal("1e-30"), t


def test_el_oraculo_de_la_vuelta_por_algebra_exacta():
    """El LCP de velocidades en t* a mano en `Fraction`: los 4 estados, solo ON–OFF."""
    K = [[F(1), F(-2)], [F(2), F(-3)]]
    a = [F(1), F(1)]
    validos = []
    for on in ((0, 0), (1, 0), (0, 1), (1, 1)):
        idx = [k for k in (0, 1) if on[k]]
        i = [F(0), F(0)]
        if len(idx) == 1:
            k = idx[0]
            i[k] = a[k] / K[k][k]
        elif len(idx) == 2:
            det = K[0][0] * K[1][1] - K[0][1] * K[1][0]
            i = [(a[0] * K[1][1] - K[0][1] * a[1]) / det, (K[0][0] * a[1] - K[1][0] * a[0]) / det]
        dv = [a[k] - sum(K[k][j] * i[j] for j in (0, 1)) for k in (0, 1)]
        ok = all(i[k] >= 0 if on[k] else dv[k] < 0 for k in (0, 1))
        if ok:
            validos.append(on)
    assert validos == [(1, 0)]


def test_chorro_contra_diferencias_finitas_y_deriva():
    """`cruces.chorro` (derivadas sucesivas) en una respuesta con exponenciales,
    t·e^(−at), seno–coseno amortiguado y régimen senoidal, contra `deriva` (la
    primera) y contra diferencias finitas centradas a 50 cifras (las siguientes)."""
    from academic_core.domain.circuits.circuits.contrato import con_precision
    resp = Respuesta(Decimal("0.001"), (
        Termino("exp", (F(3), F(200))), Termino("t_exp", (F(-5), F(150), 2)),
        Termino("sen_cos", (F(2), F(7), F(-40), F(90000)))),
        senos=((Decimal(500), Decimal("0.3"), Decimal("-0.2")),))
    t = Decimal("0.0042")
    jet = cruces.chorro(resp, t, 4)
    assert abs(jet[0][0] - resp.evalua(t)) < Decimal("1e-40")
    assert abs(jet[1][0] - cruces.deriva(resp, t)) < Decimal("1e-35")
    with con_precision():
        h = Decimal("1e-9")
        f = [resp.evalua(t + k * h) for k in range(-2, 3)]
        d2 = (f[3] - 2 * f[2] + f[1]) / h ** 2
        d3 = (f[4] - 2 * f[3] + 2 * f[1] - f[0]) / (2 * h ** 3)
        d4 = (f[4] - 4 * f[3] + 6 * f[2] - 4 * f[1] + f[0]) / h ** 4
    for j, d in ((2, d2), (3, d3), (4, d4)):
        assert abs(jet[j][0] - d) <= Decimal("1e-6") * jet[j][1], (j, jet[j], d)


# --------------------------------------------------------------------------- #
# Séptima ronda: el tramo sin final que no se cierra sigue bajo demanda
# --------------------------------------------------------------------------- #

def test_lc_sin_perdidas_forzado_sigue_bajo_demanda_contra_la_forma_cerrada():
    """V1 = 0,2·sen(2π·1000·t) → L1 = 10 mH → C1 = 1 µF; D1 (Vγ = 0,7) en paralelo con
    C1 no llega a conducir. Sin pérdidas, la oscilación libre (ω0 = 10⁴) no se apaga:
    no hay régimen periódico y antes se rehusaba tras 100 periodos. A mano:
    v = A/(1 − ω²/ω0²)·(sen ωt − (ω/ω0)·sen ω0t), máximo 0,54 V < Vγ. Lenta (~3 min)."""
    import mpmath
    mpmath.mp.dps = 40
    c = Circuit("lc")
    c.add(Component("V1", "V", _q("0 V"), {"+": "s", "-": "0"},
                    {"wave": {"type": "sine", "vo": _q("0 V"), "va": _q("0.2 V"),
                              "freq": Decimal(1000), "td": Decimal(0)}}))
    c.add(Component("L1", "L", _q("10 mH"), {"1": "s", "2": "x"}))
    c.add(Component("C1", "C", _q("1 uF"), {"1": "x", "2": "0"}))
    c.add(Component("D1", "D", None, {"A": "x", "K": "0"}))
    tz = Traza()
    s = T.solve_con_diodos([T.Tramo(c, F(0), None)], "C1",
                           {"D1": ModeloDiodo("D1", "VGAMMA", F(7, 10))},
                           T.EstadoInicial("valores", valores={"C1": F(0), "L1": F(0)}), tz)
    assert any("bajo demanda" in p.regla for p in tz.pasos)
    assert s.tramos[-1].t_fin is None
    w, w0 = 2 * mpmath.pi * 1000, mpmath.mpf(10) ** 4
    for t in ("0.0123", "0.0995", "0.1037"):       # el último, ya bajo demanda
        tt = mpmath.mpf(t)
        v = mpmath.mpf("0.2") / (1 - w * w / w0 / w0) * (mpmath.sin(w * tt)
                                                         - w / w0 * mpmath.sin(w0 * tt))
        assert abs(mpmath.mpf(str(s.evalua(Decimal(t)))) - v) < mpmath.mpf("1e-25"), t


def test_dos_tanques_sin_perdidas_cruzan_tarde_y_se_sigue_bajo_demanda():
    """C1 ∥ L1 (ω1 = 10⁴) y, encima, C2 ∥ L2 (ω2 = ω1/√2); D1 (Vγ = 0,7) de lo alto a
    masa. Con v1(0) = −v2(0) = A = 0,3502: v_D = A·(cos ω1t − cos ω2t), que llega a 0,7
    solo cuando ω1t ≈ 2πm y ω2t ≈ π(2k + 1) (m = 29: t ≈ 18,2 ms). Dos frecuencias sin
    pérdidas: la cola no se decide; antes se rehusaba, ahora sigue bajo demanda. A mano
    (mpmath, 40 cifras): el primer cruce por muestreo fino y bisección."""
    import mpmath
    mpmath.mp.dps = 40
    A = F(3502, 10000)
    c = Circuit("dos")
    c.add(Component("C1", "C", _q("1 uF"), {"1": "a", "2": "0"}))
    c.add(Component("L1", "L", _q("10 mH"), {"1": "a", "2": "0"}))
    c.add(Component("C2", "C", _q("1 uF"), {"1": "b", "2": "a"}))
    c.add(Component("L2", "L", _q("20 mH"), {"1": "b", "2": "a"}))
    c.add(Component("D1", "D", None, {"A": "b", "K": "0"}))
    tz = Traza()
    s = T.solve_con_diodos([T.Tramo(c, F(0), None)], "C2",
                           {"D1": ModeloDiodo("D1", "VGAMMA", F(7, 10))},
                           T.EstadoInicial("valores", valores={"C1": A, "C2": -A,
                                                               "L1": F(0), "L2": F(0)}), tz)
    assert any("bajo demanda" in p.regla for p in tz.pasos)
    a = mpmath.mpf(A.numerator) / A.denominator
    w1 = mpmath.mpf(10) ** 4
    w2 = w1 / mpmath.sqrt(2)

    def h(t):
        return a * (mpmath.cos(w1 * t) - mpmath.cos(w2 * t)) - mpmath.mpf("0.7")
    paso = mpmath.mpf("1e-6")
    t = mpmath.mpf(0)
    while h(t + paso) < 0:
        t += paso
    tc = mpmath.findroot(h, (t, t + paso), solver="bisect")
    assert mpmath.mpf("0.017") < tc < mpmath.mpf("0.019")
    # antes del cruce, v_C2 = −A·cos ω2t; después, el diodo conduce
    for tt in ("0.0123", "0.017"):
        v = -a * mpmath.cos(w2 * mpmath.mpf(tt))
        assert abs(mpmath.mpf(str(s.evalua(Decimal(tt)))) - v) < mpmath.mpf("1e-25"), tt
    s.evalua(Decimal(str(tc)) + Decimal("0.0001"))
    trozos = s.tramos[-1].terminos[0].trozos
    cambios = [tr for _a, _b, so in trozos for tr in so.tramos if tr.estados.get("D1") == "ON"]
    assert cambios, "no cruzó"
    assert abs(mpmath.mpf(str(cambios[0].t_ini)) - tc) < mpmath.mpf("1e-20")


def test_tres_estados_valen_y_la_solucion_se_declara_no_unica():
    """K = [[1, 2], [2, 1]] (sin matriz P: det = −3): en t* = 0,7 ms valen ON–ON
    (i = K⁻¹·(1, 1) mA = (1/3, 1/3) mA), ON–OFF y OFF–ON (i = 1 mA y la otra C baja a
    −1000 V/s). El motor sigue con ON–ON (el de menos cambios) y lo declara: a mano,
    v1 = v2 = 0,7 V. Antes se seguía con ON–ON sin decir que no era el único."""
    c = Circuit("tres")
    for k in ("1", "2"):
        c.add(Component("I" + k, "I", _q("1 mA"), {"+": "x" + k, "-": "0"}))
        c.add(Component("C" + k, "C", _q("1 uF"), {"1": "x" + k, "2": "0"}))
        c.add(Component("V0" + k, "V", _q("0 V"), {"+": "x" + k, "-": "d" + k}))
        c.add(Component("D" + k, "D", None, {"A": "d" + k, "K": "0"}))
    c.add(Component("F12", "F", _q("-2"), {"+": "x1", "-": "0"}, {"control_ref": "V02"}))
    c.add(Component("F21", "F", _q("-2"), {"+": "x2", "-": "0"}, {"control_ref": "V01"}))
    tz = Traza()
    s = T.solve_con_diodos([T.Tramo(c, F(0), F(2, 1000))], "C2",
                           {d: ModeloDiodo(d, "VGAMMA", F(7, 10)) for d in ("D1", "D2")},
                           T.EstadoInicial("valores", valores={"C1": F(0), "C2": F(0)}), tz)
    assert not s.continuacion_unica
    assert any("3 de 4 estados que valen" in p.regla and "NO ÚNICA" in p.despues
               for p in tz.pasos)
    assert abs(s.evalua(Decimal("0.0015")) - Decimal("0.7")) < Decimal("1e-30")


@pytest.mark.perf
def test_senoide_mas_exponencial_sin_final_sigue_bajo_demanda_contra_rk4():
    """Lenta (~9 min). 10·sen(2π·50·t) más una `exp` (0 → 3 V con τ = 5 ms y vuelta a
    0 desde 30 ms con τ = 4 ms) por D1 (Vγ = 0,7, Rs = 10 Ω) a R1 ∥ C1. La `exp` no se
    repite: antes se pedía t_fin; ahora desde 30 ms va bajo demanda (trozos de 2
    periodos). Contra un RK4 propio (h = 2·10⁻⁷) a 10⁻⁸ V."""
    c = Circuit("se")
    c.add(Component("V1", "V", _q("0 V"), {"+": "s", "-": "m"},
                    {"wave": {"type": "sine", "vo": _q("0 V"), "va": _q("10 V"),
                              "freq": Decimal(50), "td": Decimal(0)}}))
    c.add(Component("V2", "V", _q("0 V"), {"+": "m", "-": "0"},
                    {"wave": {"type": "exp", "v1": _q("0 V"), "v2": _q("3 V"), "td1": Decimal(0),
                              "tau1": Decimal("0.005"), "td2": Decimal("0.03"),
                              "tau2": Decimal("0.004")}}))
    c.add(Component("D1", "D", None, {"A": "s", "K": "o"}))
    c.add(Component("R1", "R", _q("1 kohm"), {"1": "o", "2": "0"}))
    c.add(Component("C1", "C", _q("10 uF"), {"1": "o", "2": "0"}))
    tz = Traza()
    s = T.solve_con_diodos([T.Tramo(c, F(0), None)], "C1",
                           {"D1": ModeloDiodo("D1", "VGAMMA_RS", F(7, 10), F(10))},
                           T.EstadoInicial("valor", F(0)), tz)
    assert any("bajo demanda" in p.regla for p in tz.pasos)

    def f(t, v):
        vs = 10 * math.sin(2 * math.pi * 50 * t) + 3 * (1 - math.exp(-t / 0.005))
        if t >= 0.03:
            vs -= 3 * (1 - math.exp(-(t - 0.03) / 0.004))
        return (max(0.0, (vs - 0.7 - v) / 10) - v / 1000) / 10e-6
    h, v, t, rk = 2e-7, 0.0, 0.0, {}
    for k in range(1, 365501):
        a = f(t, v)
        b = f(t + h / 2, v + h / 2 * a)
        c_ = f(t + h / 2, v + h / 2 * b)
        d = f(t + h, v + h * c_)
        v += h / 6 * (a + 2 * b + 2 * c_ + d)
        t = k * h
        rk[k] = v
    for tt in ("0.013", "0.047", "0.0731"):
        ref = rk[int(round(float(tt) / h))]
        assert abs(float(s.evalua(Decimal(tt))) - ref) < 1e-8, tt
