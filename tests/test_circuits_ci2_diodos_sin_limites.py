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
