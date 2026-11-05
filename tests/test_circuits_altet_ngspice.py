# SPDX-License-Identifier: MIT
"""Altet (Treball 1–5): oráculo **ngspice real**, independiente del motor y de las soluciones.

Complementa ``test_circuits_altet.py``. Aquí ngspice simula el circuito *entero* con sus
interruptores (fuente de control PWL + interruptor de tensión) sin usar ni el motor ni la
solución de los estudiantes; las cifras se comparan con las **impresas** por ellos. Coincidir
prueba que la solución impresa es la del circuito transcrito (con las lecturas de ``LECTURAS``
del otro fichero); **no** prueba que la transcripción de la figura sea correcta, porque la
misma lectura alimenta a ngspice y al motor.

Tolerancias: el interruptor tarda 1 ns en conmutar (se mide 1,5 ns después de cada ``nτ``);
el error de ese retardo es < 10⁻⁶ en las magnitudes comparadas.

Treball 5 (Zener) no tiene solución impresa disponible (el enlace de los estudiantes ya no
resuelve): se comprueba contra la función derivada a mano
``Vo = min(max(Vi, V1 − VZ), V1 + Vγ)`` con ngspice (modelo de diodo con ruptura, tolerancia
declarada) y con el motor, componiendo el Zener con dos diodos de tramos.
"""

from __future__ import annotations

import math
import re
import shutil
import subprocess
import tempfile
from fractions import Fraction as F
from pathlib import Path

import pytest

from academic_core.domain.circuits.circuits import solver as S
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida  # noqa: F401
from tests.test_circuits_altet import NET3, NET4, T1_ANTES, T1_DESPUES, red  # noqa: F401

pytestmark = [
    pytest.mark.external,
    pytest.mark.skipif(shutil.which("ngspice") is None, reason="ngspice no está instalado"),
]


def _ngspice(cuerpo: str, control: list[str]) -> str:
    texto = ("* altet\n" + cuerpo.strip() + "\n.options reltol=1e-7 abstol=1e-13 vntol=1e-10\n"
             ".control\nset numdgt=15\n" + "\n".join(control) + "\nquit\n.endc\n.end\n")
    with tempfile.TemporaryDirectory() as d:
        ruta = Path(d) / "c.cir"
        ruta.write_text(texto, encoding="utf-8")
        return subprocess.run([shutil.which("ngspice_con") or "ngspice", "-b", str(ruta)], capture_output=True, text=True,
                              timeout=120, cwd=d, check=False).stdout


def _num(out: str, nombre: str) -> float:
    m = re.search(rf"^{re.escape(nombre)}\s*=\s*([-+0-9.eE]+)", out, re.IGNORECASE | re.MULTILINE)
    assert m, f"ngspice no dio {nombre}:\n{out[-1500:]}"
    return float(m.group(1))


SW = ".model SW SW(Vt=0.5 Vh=0 Ron=1m Roff=1e15)\n"
RETARDO = 1.5e-9      # punto medio de la conmutación de 1 ns que empieza en t = 1 ns


def test_treball_1_con_interruptor():
    cuerpo = ("VA T 0 4\nR1 T m 2k\nL1 m J 3m\nR2 J 0 2k\nR3 T B 2k\nVB B K 8\n"
              "S1 K J ctl 0 SW\nVC ctl 0 PWL(0 0 1n 0 2n 1)\n" + SW)
    ctl = [".tran 0.5n 7u 0 0.5n".lstrip(".")] + \
          [f"meas tran x{n} find i(L1) at={n * 1e-6 + RETARDO}" for n in range(1, 6)] + \
          ["meas tran x0 find i(L1) at=0.5n", "meas tran xf find i(L1) at=7u"]
    out = _ngspice(cuerpo, ctl)
    assert abs(_num(out, "x0") - 1e-3) < 1e-9                        # iL(0) = 1 mA (con el interruptor abierto)
    for n in range(1, 6):
        assert abs(_num(out, f"x{n}") - (2e-3 - 1e-3 * math.exp(-n))) < 5e-7, n
    assert abs(_num(out, "xf") - 2e-3) < 2e-6                        # iL(∞) = 2 mA


def _t2(k: int):
    t1 = 8e-3 * k
    cuerpo = ("R1 a N 2k\nR3 a X 1k\nR2 N 0 1k\nI1 0 N 8m\nC1 X 0 2u ic=0\n"
              "S0 Ntop N c0 0 SW\nR4 X Y4 4k\nS1 Y4 0 c1 0 SW\n"
              "VC0 c0 0 PWL(0 0 1n 0 2n 1)\n"
              f"VC1 c1 0 PWL(0 0 {t1} 0 {t1 + 1e-9} 1)\n" + SW)
    # el interruptor t = 0 va en serie con R1 (entre R1 y el nudo N): se recablea así
    cuerpo = cuerpo.replace("R1 a N 2k", "R1 a Ntop 2k")
    return t1, cuerpo


@pytest.mark.parametrize("k", [5, 2])
def test_treball_2_con_dos_interruptores(k):
    t1, cuerpo = _t2(k)
    tiempos_ms = [8, 16, 24, 32, 40, 44, 48, 52, 56, 60, 70] if k == 5 else [8, 16, 20, 28, 40, 56, 76, 85]
    ctl = ["tran 0.01m 0.09 0 0.01m uic"] + \
          [f"meas tran v{t} find v(X) at={t * 1e-3 + RETARDO}" for t in tiempos_ms]
    out = _ngspice(cuerpo, ctl)
    assert abs(_num(out, f"v{tiempos_ms[0]}") - 8 * (1 - math.exp(-1))) < 2e-3
    for t in tiempos_ms:
        if t <= 8 * k:
            esp = 8 * (1 - math.exp(-t / 8))
        else:
            v1 = 8 * (1 - math.exp(-k))
            esp = 4 + (v1 - 4) * math.exp(-(t - 8 * k) / 4)
        assert abs(_num(out, f"v{t}") - esp) < 2e-3, (k, t, _num(out, f"v{t}"), esp)


def test_treball_3_y_4_en_continua():
    o3 = _ngspice(NET3, ["op", "print v(P)", "print v(A)", "print v(B)", "print @r2[i]"])
    assert abs((_num(o3, "v(P)") - _num(o3, "v(A)")) - 8) < 1e-6      # vx
    assert abs(_num(o3, "@r2[i]") - 44e-3) < 1e-9                      # ix
    assert abs(_num(o3, "v(B)") - 94) < 1e-6                           # vo
    # potencia entregada por la fuente de 4 mA: V(P)·4 mA = 576 mW
    assert abs(_num(o3, "v(P)") * 4e-3 - 0.576) < 1e-6
    o4 = _ngspice(NET4, ["op", "print v(M)", "print @r2[i]", "print i(v1)"])
    assert abs(_num(o4, "v(M)") + 3) < 1e-9                            # VA − VB
    assert abs(_num(o4, "@r2[i]") + 1e-3) < 1e-12                      # I1
    assert abs(_num(o4, "i(v1)") - 3e-3) < 1e-12                       # SPICE: + = la fuente absorbe; 3 mA·5 V = 15 mW disipada


# ---------------------------------------------------------------------------
# Treball 5: Vo(Vi) del Zener. Lectura de la figura (ampliada a 250 ppp): Vi con el + arriba,
# R en serie, D1 con el ánodo en el nudo Vo y el cátodo hacia V1, V1 con el + arriba (hacia el
# cátodo), Vo = tensión del nudo. Función a mano: Vi < V1−VZ ⇒ ruptura (Vo = 5);
# V1−VZ ≤ Vi ≤ V1+Vγ ⇒ OFF (Vo = Vi); Vi > V1+Vγ ⇒ directo (Vo = 10,7).
# ---------------------------------------------------------------------------

V1, VZ, VG = F(10), F(5), F(7, 10)
PUNTOS = [F(-5), F(0), F(4), F(5), F(6), F(8), F(21, 2), F(107, 10), F(12), F(20)]


def _vo_a_mano(vi: F) -> F:
    return min(max(vi, V1 - VZ), V1 + VG)


def test_treball_5_ngspice_con_ruptura_calibrada():
    # diodo con ruptura en 5 V y directo ≈ 0,7 V a unos mA; la rodilla es blanda: tolerancia 0,1 V
    # (por eso solo se comparan puntos a más de 0,3 V de las rodillas)
    for vi in (F(-5), F(0), F(8), F(15), F(20)):
        cuerpo = (f"Vi a 0 {float(vi)}\nR1 a o 1k\nD1 o k DZ\nV1 k 0 10\n"
                  ".model DZ D(Is=7e-15 N=1 Rs=0 BV=5 IBV=1m)\n")
        out = _ngspice(cuerpo, ["op", "print v(o)"])
        esp = float(_vo_a_mano(vi))
        assert abs(_num(out, "v(o)") - esp) < 0.12, (vi, _num(out, "v(o)"), esp)
    # un modelo sin ruptura da otro resultado: la comprobación discrimina
    cuerpo = "Vi a 0 -5\nR1 a o 1k\nD1 o k DZ\nV1 k 0 10\n.model DZ D(Is=7e-15 N=1)\n"
    assert abs(_num(_ngspice(cuerpo, ["op", "print v(o)"]), "v(o)") - 5) > 1


def _zener_con_dos_diodos(vi: F):
    """Zener = diodo directo (Vγ = 0,7) ∥ rama de ruptura (diodo ideal en serie con VZ = 5 V)."""
    from academic_core.domain.circuits.circuits.tramos import ModeloDiodo, solve_piecewise
    net = (f"Vi a 0 {float(vi)}\nR1 a o 1k\nD1 o k DZF\nV1 k 0 10\n"
           "D2 k m DZR\nVZ m o 5\n.model DZF D\n.model DZR D\n")
    c = red(net)
    sol = solve_piecewise(c, {"D1": ModeloDiodo("D1", "VGAMMA", F(7, 10)),
                              "D2": ModeloDiodo("D2", "IDEAL", F(0))})
    return F(sol.solucion.tensiones["o"]), sol.estados


def test_treball_5_motor_con_zener_compuesto():
    for vi in PUNTOS:
        vo, estados = _zener_con_dos_diodos(vi)
        assert vo == _vo_a_mano(vi), (vi, vo, estados)
    # estados en cada tramo (a mano): ruptura / OFF / directo
    assert _zener_con_dos_diodos(F(0))[1] == {"D1": "OFF", "D2": "ON"}
    assert _zener_con_dos_diodos(F(8))[1] == {"D1": "OFF", "D2": "OFF"}
    assert _zener_con_dos_diodos(F(20))[1] == {"D1": "ON", "D2": "OFF"}


def test_treball_5_discrimina():
    """Si V1 fuese 9 V (en vez de 10 V) el motor daría otra función: la prueba no aprueba cualquiera."""
    from academic_core.domain.circuits.circuits.tramos import ModeloDiodo, solve_piecewise
    net = ("Vi a 0 8\nR1 a o 1k\nD1 o k DZF\nV1 k 0 9\nD2 k m DZR\nVZ m o 5\n.model DZF D\n.model DZR D\n")
    sol = solve_piecewise(red(net), {"D1": ModeloDiodo("D1", "VGAMMA", F(7, 10)),
                                     "D2": ModeloDiodo("D2", "IDEAL", F(0))})
    assert F(sol.solucion.tensiones["o"]) == 8                      # mismo valor aquí: V1−VZ=4 < 8 < 9,7
    sol2 = solve_piecewise(red(net.replace("Vi a 0 8", "Vi a 0 3")),
                           {"D1": ModeloDiodo("D1", "VGAMMA", F(7, 10)), "D2": ModeloDiodo("D2", "IDEAL", F(0))})
    assert F(sol2.solucion.tensiones["o"]) == 4 and _vo_a_mano(F(3)) == 5


def test_treball_5_motor_con_zener_nativo():
    """Mismo Treball 5 con ``ModeloDiodo(kind="ZENER")``: coincide con la función a mano y con la composición."""
    from academic_core.domain.circuits.circuits.tramos import ModeloDiodo, solve_piecewise
    for vi in PUNTOS:
        net = f"V2 a 0 {float(vi)}\nR1 a o 1k\nD1 o k DZ\nV1 k 0 10\n.model DZ D\n"
        sol = solve_piecewise(red(net), {"D1": ModeloDiodo("D1", "ZENER", VG, F(0), VZ)})
        assert F(sol.solucion.tensiones["o"]) == _vo_a_mano(vi) == _zener_con_dos_diodos(vi)[0], vi
    assert solve_piecewise(red("V2 a 0 0\nR1 a o 1k\nD1 o k DZ\nV1 k 0 10\n.model DZ D\n"),
                           {"D1": ModeloDiodo("D1", "ZENER", VG, F(0), VZ)}).estados == {"D1": "BRK"}
