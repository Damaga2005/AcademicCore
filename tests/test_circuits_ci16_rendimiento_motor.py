# SPDX-License-Identifier: MIT
"""CI-16 F1–F5 (§19.3): los cinco objetivos de motor, medidos por `corre` (la operación de la
simulación: elección de motor, segundo camino y medidas), con los tamaños de §19.3.

`perf`: los umbrales son los del spec y no se relajan. Lo que hoy **no cumple** va marcado
``xfail(strict=True)`` con la cifra medida: cuenta aparte y, si un día cumple, la prueba falla
para que se actualice la matriz. Se mide esta máquina, no el equipo de referencia del spec.

Los circuitos son los de ``tools/ci16_mide_motor.py`` (mismo código, cargado desde ahí).
El gate CI-6-3, que la matriz citaba como evidencia previa, medía los objetivos de §8.15
(100 nodos, 200 puntos, 10 000 pasos), no estos.
"""

from __future__ import annotations

import importlib.util
import time
from pathlib import Path

import pytest

pytestmark = pytest.mark.perf

_ruta = Path(__file__).resolve().parents[1] / "tools" / "ci16_mide_motor.py"
_spec = importlib.util.spec_from_file_location("ci16_mide_motor", _ruta)
M = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(M)


def _tiempo(fun) -> tuple[float, object]:
    t0 = time.perf_counter()
    r = fun()
    return time.perf_counter() - t0, r


def test_f1_escalera_de_200_nodos():
    c = M.escalera_r(200)
    assert M.nodos(c) >= 200
    t, _r = M.mejor(lambda: M._corre(c, "OP"))
    print(f"\nF1 escalera 200: {t * 1000:.0f} ms (< 100 ms)")
    assert t < 0.100


@pytest.mark.xfail(strict=True, reason="excepción documentada (decisión del usuario 2026-11-26); medido 2026-11-25: ~530 ms por corre (sellado exacto "
                   "de CI-1 en fracciones; ~210 ms solve_linear_dc): el relleno de la rejilla")
def test_f1_rejilla_de_200_nodos():
    c = M.rejilla_r(10, 20)
    assert M.nodos(c) == 200
    t, _r = M.mejor(lambda: M._corre(c, "OP"))
    print(f"\nF1 rejilla 10×20: {t * 1000:.0f} ms (< 100 ms)")
    assert t < 0.100


@pytest.mark.xfail(strict=True, reason="excepción documentada (decisión del usuario 2026-11-26); medido 2026-11-25: ~9,3 s (Newton exacto en Decimal; el "
                   "motor rápido no admite dispositivos no lineales)")
def test_f2_cincuenta_transistores():
    c = M.etapas_bjt(50)
    assert sum(1 for x in c.components if x.type == "Q") == 50
    t, r = _tiempo(lambda: M._corre(c, "OP"))
    print(f"\nF2 50 BJT: {t:.2f} s (< 1 s)")
    assert r is not None
    assert t < 1.0


def test_f3_barrido_ac_de_1000_puntos_100_nodos():
    c = M.escalera_rc(100)
    a = {"f1": "10", "f2": "1e7", "n": 1000, "fuente": "V1", "entrada": "n0", "salida": "n100"}
    t, r = M.mejor(lambda: M._corre(c, "AC", a))
    assert len(r.puntos) == 1000 and r.medidas["motor"] == "rapido"
    print(f"\nF3 AC 1000 puntos, 100 nodos: {t * 1000:.0f} ms (< 1 s)")
    assert t < 1.0


@pytest.mark.xfail(strict=True, reason="excepción documentada (decisión del usuario 2026-11-26); medido 2026-11-25: ~8,9 s con el motor rápido pedido "
                   "(dos tercios en el segundo camino con h/2); con «auto» a 30 nodos elige el "
                   "exacto: 1 000 pasos en ~55 s y el plazo de 60 s corta")
def test_f4_transitorio_de_100000_pasos_30_nodos():
    c = M.escalera_rc(30, escalon=True)
    a = {"mira": "n30", "tstop": "1e-3", "h": "1e-8", "motor": "rapido"}
    t, r = _tiempo(lambda: M._corre(c, "TRAN", a))
    assert len(r.puntos) - 1 == 100_000
    print(f"\nF4 transitorio 100 000 pasos, 30 nodos: {t:.2f} s (< 3 s)")
    assert t < 3.0


def test_f5_monte_carlo_de_1000_muestras_con_progreso():
    from academic_core.domain.circuits.circuits import sim_control as SC
    from academic_core.domain.circuits.circuits.simulacion import Analisis, corre
    c = M.escalera_r(50)
    vars_ = {f"R{i + 1}": {"tipo": "uniforme", "min": 990, "max": 1010} for i in range(5)}
    avisos: list = []
    control = SC.Control(progreso=lambda etiqueta, hecho, total: avisos.append((hecho, total)))
    t, r = _tiempo(lambda: corre(c, Analisis("MC", {"vars": vars_, "n": 1000, "semilla": 1,
                                                    "mira": ["n50"]}), control=control))
    assert r.medidas["n"] == 1000
    print(f"\nF5 MC 1000 muestras: {t:.2f} s (< 5 s), {len(avisos)} avisos de progreso")
    assert t < 5.0
    con_total = [(h, n) for h, n in avisos if h is not None and n is not None]
    assert len(con_total) >= 10, avisos[:5]                 # progreso durante, no solo al final
    hechos = [h for h, _n in con_total]
    # se avisa antes de cada muestra: 0 … n−1 de n
    assert hechos == list(range(1000)) and {n for _h, n in con_total} == {1000}
