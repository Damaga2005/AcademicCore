# SPDX-License-Identifier: MIT
"""Diodo Zener nativo en el solver a tramos (``ModeloDiodo(kind="ZENER", vgamma, vz)``).

Modelo: tres estados. ``OFF`` si −Vz ≤ V(A)−V(K) ≤ Vγ; ``ON`` (directo, V(A)−V(K) = Vγ, i(A→K) ≥ 0);
``BRK`` (ruptura inversa, V(K)−V(A) = Vz, i(K→A) ≥ 0). Ruptura vertical (sin resistencia dinámica) y
sin tramo de saturación: es un modelo ideal por tramos, no el de SPICE.

Evidencia, y sus límites:

* **Función a mano**: en el regulador serie (Vi — R — [Zener∥carga] — V1) la salida es
  ``Vo = min(max(Vi, V1 − Vz), V1 + Vγ)``; se compara con el motor en una malla de valores,
  en los bordes exactos y con valores aleatorios exactos (``Fraction``).
* **Camino distinto**: el mismo circuito con el Zener *compuesto* (diodo directo + rama de ruptura con
  fuente Vz y diodo ideal) da lo mismo. Las dos rutas comparten el solver DC y la enumeración de estados,
  así que no son independientes de ellos.
* **ngspice real** (marca ``external``): modelo de diodo con ruptura (BV, IBV) con rodilla blanda;
  tolerancia 0,12 V y solo en puntos a más de 0,3 V de las rodillas.
* Sensibilidad: con Vz, Vγ o V1 cambiados el resultado cambia.

No cubre: corriente de fuga inversa ni curvas reales. (El transitorio con Zener va por el camino
general desde el 2026-11-07; la resistencia dinámica ``Rs`` en directo y en ruptura, desde el
2026-11-08, se prueba en ``test_circuits_ci2_diodos_sin_limites.py``.) Que coincida con estos casos no prueba el modelo
para cualquier circuito.
"""

from __future__ import annotations

import random
import re
import shutil
import subprocess
import tempfile
from decimal import Decimal
from fractions import Fraction as F
from pathlib import Path

import pytest

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.tramos import (
    ModeloDiodo, barrido_caracteristica, panel_hipotesis, prueba_estado, solve_piecewise,
)
from academic_core.domain.circuits.circuits.transitorio import EstadoInicial, Tramo, solve_con_diodos
from tests.test_circuits_altet import red


def zener(vz=5, vg=F(7, 10)):
    return ModeloDiodo("D1", "ZENER", F(vg), F(0), F(vz))


def num(x) -> str:
    """Decimal exacto de un racional con denominador 2^a·5^b (los netlist no admiten ``a/b``)."""
    x = F(x)
    return str(Decimal(x.numerator) / Decimal(x.denominator))


def red_zener(vi, r=1000, v1=10, extra=""):
    """V2 (entrada) —R— nudo o —[D1 A=o, K=k]— V1 (+ en k) —0; la salida es V(o)."""
    return red(f"V2 a 0 {num(vi)}\nR1 a o {r}\nD1 o k DZ\nV1 k 0 {v1}\n{extra}.model DZ D\n")


def clamp(vi, v1=10, vz=5, vg=F(7, 10)):
    return min(max(F(vi), F(v1) - F(vz)), F(v1) + F(vg))


def vo(vi, **kw):
    s = solve_piecewise(red_zener(vi, **{k: v for k, v in kw.items() if k in ("r", "v1")}),
                        {"D1": zener(kw.get("vz", 5), kw.get("vg", F(7, 10)))})
    return F(s.solucion.tensiones["o"]), dict(s.estados), s


def test_tres_estados_y_valor_en_la_malla():
    for vi in (-20, -5, 0, 4, 5, 6, 8, 10, F(21, 2), F(107, 10), 11, 15, 20):
        v, est, _ = vo(vi)
        assert v == clamp(vi), (vi, v)
    assert vo(0)[1] == {"D1": "BRK"}
    assert vo(8)[1] == {"D1": "OFF"}
    assert vo(20)[1] == {"D1": "ON"}


def test_la_corriente_del_zener_tiene_signo_y_valor():
    # BRK a Vi = 0: Vo = 5 V, i(K→A) = (5 − 0)/1k = 5 mA, así que i(A→K) = −5 mA
    _, est, s = vo(0)
    assert F(s.solucion.corrientes["D1"]) == F(-5, 1000)
    # ON a Vi = 20: Vo = 10,7 V, i(A→K) = 9,3 mA
    _, est, s = vo(20)
    assert F(s.solucion.corrientes["D1"]) == F(93, 10000)
    # OFF: corriente nula
    _, est, s = vo(8)
    assert F(s.solucion.corrientes["D1"]) == 0


@pytest.mark.parametrize("vi,frontera", [(5, "ruptura"), (F(107, 10), "directo")])
def test_bordes_exactos_no_fallan_y_dan_el_valor_continuo(vi, frontera):
    v, est, s = vo(vi)
    assert v == clamp(vi)
    assert s.solucion is not None                      # no ModeloInconsistente en la frontera exacta


def test_aleatorio_exacto_frente_a_funcion_a_mano_y_a_la_composicion():
    rnd = random.Random(7)
    for _ in range(25):
        vz = rnd.randint(1, 12)
        v1 = rnd.randint(-5, 15)
        vg = F(rnd.randint(0, 9), 10)
        r = rnd.randint(1, 5000)
        vi = F(rnd.randint(-240, 240), 4)
        s = solve_piecewise(red_zener(vi, r=r, v1=v1), {"D1": zener(vz, vg)})
        esperado = clamp(vi, v1, vz, vg)
        assert F(s.solucion.tensiones["o"]) == esperado, (vi, vz, v1, vg)
        # composición: diodo directo (Vγ) + rama de ruptura (diodo ideal en serie con Vz)
        comp = red(f"V2 a 0 {num(vi)}\nR1 a o {r}\nD1 o k DZ\nV1 k 0 {v1}\nD2 k m DZ\nV3 m o {vz}\n.model DZ D\n")
        sc = solve_piecewise(comp, {"D1": ModeloDiodo("D1", "VGAMMA", vg, F(0)),
                                    "D2": ModeloDiodo("D2", "IDEAL", F(0), F(0))})
        assert F(sc.solucion.tensiones["o"]) == esperado


def test_discrimina_si_se_cambian_los_datos():
    assert vo(0)[0] == 5 and vo(0, v1=9)[0] == 4                      # V1 − Vz
    assert vo(20)[0] == F(107, 10)
    v, _, _ = vo(20, vz=5, vg=F(5, 10))
    assert v == F(105, 10)                                           # otro Vγ
    v, _, _ = vo(0, vz=6)
    assert v == 4


def test_con_carga_el_regulador_mantiene_vz():
    # Vi = 15 V, R = 100 Ω, Zener de 5,1 V (V1 = 0) con carga de 1 kΩ: Vo = 5,1 V, i_z = (15 − 5,1)/100 − 5,1/1000
    net = red("V2 a 0 15\nR1 a o 100\nD1 0 o DZ\nR2 o 0 1000\n.model DZ D\n")
    s = solve_piecewise(net, {"D1": ModeloDiodo("D1", "ZENER", F(7, 10), F(0), F(51, 10))})
    assert dict(s.estados) == {"D1": "BRK"}
    assert F(s.solucion.tensiones["o"]) == F(51, 10)
    i_total = (F(15) - F(51, 10)) / 100
    i_carga = F(51, 10) / 1000
    assert F(s.solucion.corrientes["R1"]) == i_total
    assert -F(s.solucion.corrientes["D1"]) == i_total - i_carga       # el Zener lleva lo que no va a la carga
    # con Vi = 4 V el Zener no llega a romper: OFF y Vo = divisor
    s2 = solve_piecewise(red("V2 a 0 4\nR1 a o 100\nD1 0 o DZ\nR2 o 0 1000\n.model DZ D\n"),
                         {"D1": ModeloDiodo("D1", "ZENER", F(7, 10), F(0), F(51, 10))})
    assert dict(s2.estados) == {"D1": "OFF"}
    assert F(s2.solucion.tensiones["o"]) == F(4000, 1100)


def test_validacion_del_modelo():
    with pytest.raises(EntradaInvalida, match="Vz"):
        ModeloDiodo("D1", "ZENER", F(7, 10), F(0), F(0))
    ModeloDiodo("D1", "ZENER", F(7, 10), F(1), F(5))       # con Rs desde el 2026-11-08
    with pytest.raises(EntradaInvalida, match="Rs"):
        ModeloDiodo("D1", "ZENER", F(7, 10), F(-1), F(5))
    with pytest.raises(EntradaInvalida, match="Vz"):
        ModeloDiodo("D1", "VGAMMA", F(7, 10), F(0), F(5))
    with pytest.raises(EntradaInvalida, match="ZENER"):
        ModeloDiodo("D1", "SCHOTTKY")
    ModeloDiodo("D1", "VGAMMA_RS", F(7, 10), F(10))                    # lo existente sigue válido


def test_prueba_de_hipotesis_y_panel_con_tres_estados():
    c = red_zener(0)
    m = {"D1": zener()}
    ok, _, _, _ = prueba_estado(c, m, {"D1": "BRK"})
    assert ok
    ok, motivo, _, _ = prueba_estado(c, m, {"D1": "ON"})
    assert not ok and "ON" in motivo
    ok, motivo, _, _ = prueba_estado(c, m, {"D1": "OFF"})
    assert not ok and "OFF" in motivo
    lineas, cons = panel_hipotesis(c, m)
    assert cons == {"D1": "BRK"} and lineas[0].estado == "BRK"
    # el refutado de OFF dice que debería romper (no «conducir»)
    sol = solve_piecewise(c, m)
    motivos = " ".join(mot for _, mot in sol.refutados)
    assert "romper" in motivos


def test_el_barrido_tiene_las_dos_rupturas_donde_deben():
    c = red_zener(0)
    valores = [Decimal(x) for x in range(-10, 21)]
    sol = barrido_caracteristica(c, {"D1": zener()}, "V2", "o", valores)
    assert sol.status == "SOLVED"
    est = [p.estados["D1"] for p in sol.puntos]
    assert est[0] == "BRK" and est[-1] == "ON" and "OFF" in est
    assert [r.valor for r in sol.rupturas] and len(sol.rupturas) == 2
    # las salidas siguen la función a mano en toda la malla
    for p in sol.puntos:
        assert F(p.salida) == clamp(F(p.entrada))
    # y las rupturas caen en los intervalos que contienen 5 V y 10,7 V
    assert any(Decimal(4) <= r.valor <= Decimal(5) for r in sol.rupturas)
    assert any(Decimal(10) <= r.valor <= Decimal(11) for r in sol.rupturas)


def test_el_transitorio_con_zener_carga_y_se_clava_en_vz():
    # 2026-11-07: antes se rechazaba; ahora el Zener tiene su estado de ruptura en
    # el transitorio. Carga con τ = 100 µs hacia 15 V hasta 5 V (t* = τ·ln 1,5) y
    # se queda en 5 V
    import math
    c = red("V2 a 0 15\nR1 a o 100\nD1 0 o DZ\nC1 o 0 1u\n.model DZ D\n")
    sol = solve_con_diodos([Tramo(c, F(0), None)], "C1",
                           {"D1": ModeloDiodo("D1", "ZENER", F(7, 10), F(0), F(5))},
                           EstadoInicial("valor", F(0)))
    assert [tr.estados["D1"] for tr in sol.tramos] == ["OFF", "BRK"]
    assert abs(float(sol.tramos[0].t_fin) - 1e-4 * math.log(1.5)) < 1e-15
    assert abs(sol.evalua(Decimal("0.01")) - 5) < Decimal("1e-30")


@pytest.mark.external
@pytest.mark.skipif(shutil.which("ngspice") is None, reason="ngspice no está instalado")
def test_contra_ngspice_con_modelo_de_ruptura():
    """Rodilla blanda: tolerancia 0,12 V, solo a más de 0,3 V de las rodillas (5 V y 10,7 V)."""
    for vi in (-5, 0, 8, 15, 20):
        net = (f"* z\nVi a 0 {vi}\nR1 a o 1k\nD1 o k DZ\nV1 k 0 10\n.model DZ D(Is=7e-15 N=1 Rs=0 BV=5 IBV=1m)\n"
               ".control\nset numdgt=15\nop\nprint v(o)\nquit\n.endc\n.end\n")
        with tempfile.TemporaryDirectory() as d:
            ruta = Path(d) / "c.cir"
            ruta.write_text(net)
            out = subprocess.run([shutil.which("ngspice_con") or "ngspice", "-b", str(ruta)], capture_output=True, text=True,
                                 timeout=60, cwd=d, check=False).stdout
        m = re.search(r"^v\(o\)\s*=\s*([-+0-9.eE]+)", out, re.MULTILINE | re.IGNORECASE)
        assert m, out[-800:]
        assert abs(float(m.group(1)) - float(vo(vi)[0])) < 0.12, (vi, m.group(1), vo(vi)[0])


def test_la_heuristica_de_orden_propone_ruptura_y_la_traza_lo_dice():
    """La heurística solo ordena (la comprobación decide), pero la traza debe reflejar el estado propuesto."""
    from academic_core.domain.circuits.circuits.pasos import Traza
    for vi, esperado in ((0, "D1=BRK"), (8, "D1=OFF"), (20, "D1=ON")):
        tr = Traza()
        solve_piecewise(red_zener(vi), {"D1": zener()}, tr)
        assert any(esperado in str(getattr(p, "despues", "")) for p in tr.pasos), (vi, esperado)
