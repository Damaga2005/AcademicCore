# SPDX-License-Identifier: MIT
"""CI-16 F8: cuánto tarda construir una transformación de modo (§19.3, < 200 ms por paso).

Mide con las entradas **reales** de las pruebas: un complemento de pytest envuelve
``dibujo.pasos`` (la secuencia que dibuja la página «Circuitos», §6.10) y apunta, por modo,
el tiempo de cada llamada con éxito dividido entre el número de pasos que devuelve
(``len(pasos) - 1``: el paso 0 es el circuito original). También el peor tiempo total.

Uso (desde la raíz del repositorio)::

    python tools/ci16_mide_transformaciones.py salida.json tests/test_a.py ...

Límites:
* «por paso» es el **promedio** de una llamada, no el tiempo de cada paso: el motor construye
  la secuencia entera de una vez (la interfaz no pide paso a paso);
* la primera llamada de cada modo paga las importaciones perezosas y se apunta aparte;
* un modo que ninguna prueba llama queda **sin medir**;
* mide en la máquina donde se ejecuta, no en el «equipo de referencia».
"""

from __future__ import annotations

import functools
import json
import os
import sys
import time

OBJETIVO_POR_PASO_S = 0.200


class _Mide:
    def __init__(self) -> None:
        self.datos: dict[str, dict] = {}

    def pytest_configure(self, config) -> None:  # noqa: ARG002 — gancho de pytest
        from academic_core.domain.circuits.circuits import dibujo as D
        original = D.pasos

        @functools.wraps(original)
        def pasos(circuito, modo, **kw):
            t0 = time.perf_counter()
            r = original(circuito, modo, **kw)
            dt = time.perf_counter() - t0
            m = (modo or "").strip().lower()
            d = self.datos.setdefault(m, {"llamadas": 0, "primera_s": None,
                                          "max_total_s": 0.0, "max_por_paso_s": 0.0,
                                          "pasos_en_la_peor": 0})
            n = max(1, len(r) - 1)
            d["llamadas"] += 1
            if d["primera_s"] is None:
                d["primera_s"] = dt
            else:
                if dt / n > d["max_por_paso_s"]:
                    d["max_por_paso_s"], d["pasos_en_la_peor"] = dt / n, len(r) - 1
                d["max_total_s"] = max(d["max_total_s"], dt)
            return r

        D.pasos = pasos


def main(argv: list[str]) -> int:
    import pytest

    sys.path.insert(0, os.getcwd())   # como ``python -m pytest``
    salida, pruebas = argv[0], argv[1:]
    mide = _Mide()
    codigo = pytest.main(["-q", "-p", "no:cacheprovider", *pruebas], plugins=[mide])
    from academic_core.domain.circuits.circuits.dibujo import MODOS
    medidos = {m: d for m, d in mide.datos.items() if d["llamadas"] > 1}
    informe = {
        "objetivo_por_paso_s": OBJETIVO_POR_PASO_S,
        "pytest_codigo": int(codigo),
        "modos": list(MODOS),
        "medidos_en_caliente": sorted(medidos),
        "solo_en_frio": sorted(m for m, d in mide.datos.items() if d["llamadas"] == 1),
        "sin_medir": sorted(set(MODOS) - set(mide.datos)),
        "no_cumplen": sorted(m for m, d in medidos.items()
                             if d["max_por_paso_s"] >= OBJETIVO_POR_PASO_S),
        "por_modo": mide.datos,
    }
    with open(salida, "w", encoding="utf-8") as f:
        json.dump(informe, f, ensure_ascii=False, indent=1, sort_keys=True)
    for m in MODOS:
        d = mide.datos.get(m)
        if d is None:
            print(f"{m:18s} sin medir")
        else:
            print(f"{m:18s} llamadas {d['llamadas']:4d}  peor por paso "
                  f"{d['max_por_paso_s'] * 1000:8.1f} ms  ({d['pasos_en_la_peor']} pasos)  "
                  f"peor total {d['max_total_s'] * 1000:8.1f} ms  primera "
                  f"{(d['primera_s'] or 0) * 1000:8.1f} ms")
    return int(codigo)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
