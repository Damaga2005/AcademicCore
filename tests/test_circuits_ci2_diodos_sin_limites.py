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
