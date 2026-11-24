# SPDX-License-Identifier: MIT
"""CI-16 F13: cuánto tarda cada calculadora de Circuitos (§19.3, objetivo < 50 ms).

Las calculadoras no tienen entradas de ejemplo comunes. Esta herramienta mide con las
entradas **reales** de las pruebas: es un complemento de pytest que envuelve cada función
``calc_*`` de ``academic_core.domain.circuits.circuits`` y apunta, por función, cuántas
llamadas hubo y la más lenta (con éxito y rechazadas, por separado). Después compara las
funciones con el registro ``CALC``.

Uso (desde la raíz del repositorio)::

    python tools/ci16_mide_calculadoras.py salida.json tests/test_a.py tests/test_b.py ...

Límites, dichos aquí para no olvidarlos:
* el tiempo de una llamada incluye las llamadas anidadas a otras calculadoras;
* mide en la máquina donde se ejecuta, no en el «equipo de referencia» del spec;
* una calculadora que ninguna prueba llama queda como **sin medir**, no como cumplida;
* la primera llamada paga las importaciones perezosas del módulo: se apunta aparte
  (``primera_s``) y no entra en el máximo «en caliente» (``max_s``).
"""

from __future__ import annotations

import functools
import importlib
import inspect
import json
import pkgutil
import sys
import time

OBJETIVO_S = 0.050
_PAQUETE = "academic_core.domain.circuits.circuits"


class _Mide:
    def __init__(self) -> None:
        self.datos: dict[str, dict] = {}

    def _envuelve(self, nombre: str, fun):
        d = self.datos.setdefault(nombre, {"llamadas": 0, "rechazos": 0, "primera_s": None,
                                           "max_s": 0.0, "max_rechazo_s": 0.0})

        @functools.wraps(fun)
        def envuelta(*a, **k):
            t0 = time.perf_counter()
            try:
                r = fun(*a, **k)
            except Exception:
                dt = time.perf_counter() - t0
                d["rechazos"] += 1
                d["max_rechazo_s"] = max(d["max_rechazo_s"], dt)
                raise
            dt = time.perf_counter() - t0
            if d["primera_s"] is None:
                d["primera_s"] = dt
            else:
                d["max_s"] = max(d["max_s"], dt)
            d["llamadas"] += 1
            return r

        return envuelta

    def pytest_configure(self, config) -> None:  # noqa: ARG002 — gancho de pytest
        paquete = importlib.import_module(_PAQUETE)
        for info in pkgutil.iter_modules(paquete.__path__):
            try:
                mod = importlib.import_module(f"{_PAQUETE}.{info.name}")
            except Exception:  # noqa: BLE001, S112 — los que no importan no tienen calculadoras
                continue
            for n, f in list(vars(mod).items()):
                if n.startswith("calc_") and inspect.isfunction(f) and f.__module__ == mod.__name__:
                    setattr(mod, n, self._envuelve(f"{info.name}.{n}", f))


def main(argv: list[str]) -> int:
    import os

    import pytest

    # como ``python -m pytest``: la raíz del repositorio en la ruta (``from tests.… import``)
    sys.path.insert(0, os.getcwd())
    salida, pruebas = argv[0], argv[1:]
    mide = _Mide()
    codigo = pytest.main(["-q", "-p", "no:cacheprovider", *pruebas], plugins=[mide])
    from academic_core.domain.circuits.circuits.calculadoras import CALC

    medidas = mide.datos
    llamadas = {k: v for k, v in medidas.items() if v["llamadas"] > 1}
    lentas = {k: v for k, v in llamadas.items() if v["max_s"] >= OBJETIVO_S}
    informe = {
        "objetivo_s": OBJETIVO_S,
        "pytest_codigo": int(codigo),
        "registradas_CALC": len(CALC),
        "funciones_calc": len(medidas),
        "medidas_en_caliente": len(llamadas),
        "solo_una_llamada": sorted(k for k, v in medidas.items() if v["llamadas"] == 1),
        "sin_llamadas": sorted(k for k, v in medidas.items() if v["llamadas"] == 0),
        "no_cumplen": {k: round(v["max_s"], 4) for k, v in sorted(lentas.items())},
        "funciones": medidas,
    }
    with open(salida, "w", encoding="utf-8") as f:
        json.dump(informe, f, ensure_ascii=False, indent=1, sort_keys=True)
    print(f"registradas {len(CALC)}, funciones {len(medidas)}, medidas en caliente "
          f"{len(llamadas)}, una sola llamada {len(informe['solo_una_llamada'])}, "
          f"sin llamadas {len(informe['sin_llamadas'])}, no cumplen {len(lentas)}")
    return int(codigo)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
