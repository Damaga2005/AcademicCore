# SPDX-License-Identifier: MIT
"""CI-2: el barrido con rupturas de la caracteristica vo(vi) (§4.6, punto 7).

El spec pide la **caracteristica de transferencia** de un circuito con diodos:
un barrido en ``vi`` con deteccion de los **puntos de ruptura** (donde el estado
del diodo cambia) y la tabla ``intervalo de vi -> estado -> vo(vi)``.

Los oráculos son **a mano** ✓:

* con ``vi = 2 mA``, el diodo (modelo Vγ = 0,7 V) conduce y la tension del
  nodo es **exactamente 0,7 V** ✓; la corriente del diodo es la del generador
  menos la de la resistencia en paralelo ✓;
* el **punto de ruptura** está donde la corriente del diodo cruza cero ✓, es
  decir donde ``vo = Vγ`` ✓ y la resistencia en paralelo se lleva toda la
  corriente: ``vi = Vγ/R = 0,7 mA`` ✓.
"""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.tramos import (
    ModeloDiodo,
    barrido_caracteristica,
)
from academic_core.domain.circuits.units import parse_quantity as q

D = Decimal


def _c(*comps):
    c = Circuit("car")
    for comp in comps:
        c.add(comp)
    return c


def _r(ref, valor, a, b):
    return Component(ref, "R", q(valor), {"1": a, "2": b})


def _i(ref, valor, p, n):
    return Component(ref, "I", q(valor), {"+": p, "-": n})


def _d(ref, a, k):
    return Component(ref, "D", None, {"A": a, "K": k},
                     {"Is": q("1e-14 A"), "n": q("1.0"), "Vt": q("0.025852 V")})


def _circuito():
    # Un generador de corriente, un diodo en paralelo con una resistencia ✓.
    return _c(_i("I1", "1 mA", "a", "0"), _d("D1", "a", "0"),
              _r("R1", "1 kohm", "a", "0"))


def _modelos():
    return {"D1": ModeloDiodo(ref="D1", kind="VGAMMA", vgamma=Fraction(7, 10))}


def _barrido(valores):
    return barrido_caracteristica(_circuito(), _modelos(), "I1", "a",
                                  [D(v) for v in valores], ref_corriente="D1")


def test_el_barrido_da_la_tension_del_nodo():
    # Con 2 mA el diodo conduce: la tension del nodo es exactamente Vγ ✓.
    sol = _barrido(["-0.001", "0", "0.0005", "0.002"])
    assert sol.status == "SOLVED"
    assert len(sol.puntos) == 4
    # Con 2 mA: vo = 0,7 V ✓ (el diodo en ON impone Vγ ✓).
    assert sol.puntos[-1].salida == D("0.7")
    # Y la corriente del diodo: la del generador menos la de R1 ✓
    # (0,7 V por 1 kΩ = 0,7 mA ✓) -> 1,3 mA ✓.
    assert sol.puntos[-1].corriente == D("0.0013")


def test_el_estado_del_diodo_cambia_con_el_signo():
    sol = _barrido(["-0.001", "0", "0.002"])
    assert sol.puntos[0].estados["D1"] == "OFF"
    assert sol.puntos[1].estados["D1"] == "OFF"
    assert sol.puntos[2].estados["D1"] == "ON"


def test_el_punto_de_ruptura_esta_donde_la_corriente_cruza_cero():
    # El diodo conduce a partir de vi = Vγ/R = 0,7 mA ✓.
    sol = _barrido(["-0.001", "0", "0.002"])
    assert len(sol.rupturas) == 1
    ruptura = sol.rupturas[0]
    assert ruptura.antes["D1"] == "OFF"
    assert ruptura.despues["D1"] == "ON"
    assert abs(ruptura.valor - D("0.0007")) < D("1e-9")


def test_la_tabla_de_intervalos_va_con_el_estado():
    sol = _barrido(["-0.001", "0", "0.002"])
    filas = sol.intervalos
    assert len(filas) == 3
    # Los dos primeros puntos estan en el intervalo 0 (antes de la ruptura) ✓
    # y el ultimo en el 1 ✓.
    assert filas[0][1] == 0 and filas[1][1] == 0
    assert filas[2][1] == 1


def test_sin_ruptura_no_hay_rupturas():
    sol = _barrido(["0.002", "0.003"])
    assert sol.rupturas == ()


def test_un_barrido_de_un_solo_valor_se_rechaza():
    from academic_core.domain.circuits.circuits.contrato import (
        EntradaInvalida,
    )
    with pytest.raises(EntradaInvalida):
        _barrido(["0.002"])


def test_una_fuente_que_no_existe_se_rechaza():
    from academic_core.domain.circuits.circuits.contrato import (
        EntradaInvalida,
    )
    with pytest.raises(EntradaInvalida):
        barrido_caracteristica(_circuito(), _modelos(), "V9", "a",
                               [D("0"), D("0.001")])


# --------------------------------------------------------------------------- #
# Séptima ronda: rupturas por tramos afines en todo el intervalo
# --------------------------------------------------------------------------- #

def _ventana():
    """vi → R1 → a, D2 (Vγ = 1) de a a masa: v_a = vi hasta 1 y luego 1.
    b = 2·v_a − vi (E1 + E2): sube hasta vi = 1 y luego baja (2 − vi). D1 (Vγ = 0,7)
    tras R3 conduce solo con b > 0,7: vi ∈ (0,7; 1,3). A mano: rupturas en 0,7 (D1 ON),
    1 (D2 ON) y 1,3 (D1 OFF); en vi = 0 y vi = 2, D1 está apagado en los dos."""
    from fractions import Fraction as Fr
    from academic_core.domain.circuits.circuit import Circuit as Ci, Component as Co
    from academic_core.domain.circuits.circuits.tramos import ModeloDiodo as MD
    from academic_core.domain.circuits.units import parse_quantity as qq
    c = Ci("ventana")
    c.add(Co("V1", "V", qq("0 V"), {"+": "s", "-": "0"}))
    c.add(Co("R1", "R", qq("1 kohm"), {"1": "s", "2": "a"}))
    c.add(Co("D2", "D", None, {"A": "a", "K": "0"}))
    c.add(Co("E1", "E", qq("2"), {"+": "b", "-": "t"}, {"cp": "a", "cn": "0"}))
    c.add(Co("E2", "E", qq("-1"), {"+": "t", "-": "0"}, {"cp": "s", "cn": "0"}))
    c.add(Co("R3", "R", qq("1 kohm"), {"1": "b", "2": "c"}))
    c.add(Co("D1", "D", None, {"A": "c", "K": "0"}))
    return c, {"D1": MD("D1", "VGAMMA", Fr(7, 10)), "D2": MD("D2", "VGAMMA", Fr(1))}


def test_un_diodo_que_entra_y_sale_entre_dos_puntos_del_barrido():
    """Antes: una sola ruptura, por bisección entre 0 y 2, en ≈ 0,7 y con el cambio
    equivocado (D2). Ahora las tres, exactas (−α/β sobre DC a 28 cifras)."""
    from decimal import Decimal as De
    from academic_core.domain.circuits.circuits.tramos import barrido_caracteristica
    c, m = _ventana()
    s = barrido_caracteristica(c, m, "V1", "c", [0, 2])
    assert [(r.antes, r.despues) for r in s.rupturas] == [
        ({"D1": "OFF", "D2": "OFF"}, {"D1": "ON", "D2": "OFF"}),
        ({"D1": "ON", "D2": "OFF"}, {"D1": "ON", "D2": "ON"}),
        ({"D1": "ON", "D2": "ON"}, {"D1": "OFF", "D2": "ON"})]
    for r, v in zip(s.rupturas, ("0.7", "1", "1.3")):
        assert abs(r.valor - De(v)) < De("1e-25"), (r.valor, v)
    assert "tramos afines" in s.detalle


def test_rupturas_contra_el_estado_punto_a_punto_en_una_rejilla_fina():
    """Diferencial: entre rupturas, el estado del recorrido es el que da
    `solve_piecewise` en cada punto de una rejilla de 401 puntos (sin tocar las
    rupturas). Circuito ventana y un recortador de dos Zener con fuentes."""
    from decimal import Decimal as De
    from fractions import Fraction as Fr
    from academic_core.domain.circuits.circuit import Circuit as Ci, Component as Co
    from academic_core.domain.circuits.circuits.tramos import (
        ModeloDiodo as MD, _con_entrada, barrido_caracteristica, solve_piecewise,
    )
    from academic_core.domain.circuits.circuits.pasos import Traza as Tz
    from academic_core.domain.circuits.units import parse_quantity as qq
    z = Ci("recorta")
    z.add(Co("V1", "V", qq("0 V"), {"+": "s", "-": "0"}))
    z.add(Co("R1", "R", qq("1 kohm"), {"1": "s", "2": "o"}))
    z.add(Co("D1", "D", None, {"A": "o", "K": "p"}))
    z.add(Co("D2", "D", None, {"A": "0", "K": "p"}))
    z.add(Co("R2", "R", qq("2 kohm"), {"1": "o", "2": "0"}))
    z.add(Co("D3", "D", None, {"A": "o", "K": "0"}))
    mz = {"D1": MD("D1", "VGAMMA_RS", Fr(7, 10), Fr(10)),
          "D2": MD("D2", "ZENER", Fr(7, 10), vz=Fr(3)),
          "D3": MD("D3", "ZENER", Fr(6, 10), vz=Fr(5))}
    for (c, m), (a, b) in ((_ventana(), (-1, 3)), ((z, mz), (-12, 12))):
        s = barrido_caracteristica(c, m, "V1", "o" if c is z else "c", [a, b])
        cortes = [r.valor for r in s.rupturas]
        assert cortes == sorted(cortes)
        if c is z:
            # a mano: v_o = 2·vi/3 hasta que D3 rompe (v_o = −5: vi = −7,5) o
            # conduce (v_o = 0,6: vi = 0,9); D1 + D2 pedirían v_o > 3,7: nunca
            assert [str(x)[:4] for x in cortes] == ["-7.5", "0.9"], cortes
        est = dict(s.puntos[0].estados)
        k = 0
        for j in range(401):
            vi = De(a) + (De(b) - De(a)) * j / 400
            while k < len(cortes) and cortes[k] < vi:
                est = s.rupturas[k].despues
                k += 1
            if any(abs(vi - x) < De("1e-9") for x in cortes):
                continue
            real = solve_piecewise(_con_entrada(c, "V1", vi), m, Tz()).estados
            assert real == est, (c.name, vi, real, est)
