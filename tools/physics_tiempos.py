"""Tiempo de cada operación de Física sobre su ejemplo: cálculo, y cálculo más paso a paso.

Uso: ``python tools/physics_tiempos.py [salida.md]``. Mediana de varias repeticiones tras una
ejecución previa; depende de la máquina, no es un umbral de ninguna puerta.
"""

from __future__ import annotations

import copy
import platform
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from academic_core.domain.circuits.physics import formulas  # noqa: E402
from academic_core.domain.circuits.physics.calculadoras import OPERACIONES, calcular  # noqa: E402
from academic_core.domain.circuits.physics.muestras import MUESTRAS  # noqa: E402

#: operaciones cuyo cálculo pasa de 1 ms: por qué, y qué haría falta
NOTAS = {
    "navier_stokes_canal_2d": "No. Cientos de pasos de tiempo con FFT; ni compilado es probable sin reducir rejilla o pasos",
    "operadors_diferencials_maxwell": "No calculando. Es álgebra simbólica; solo una caché la bajaría, y solo al repetir",
    "simulacion_calor_2d_explicita": "Dudoso. Miles de subpasos; requeriría código compilado (dependencia nueva)",
    "simulacion_calor_1d_explicita": "Estimo que sí con código compilado (dependencia nueva); no probado",
    "rotacion_libre_euler_general": "Estimo que sí con código compilado; RK4 de miles de pasos en Python puro; no probado",
    "esperanzas_hidrogenoides": "Estimo que sí vectorizando la integral; cambiaría los últimos bits; no probado",
    "periodo_oscilacion_cuadratura": "Estimo que sí vectorizando Simpson; cambiaría los últimos bits; no probado",
}


def _mediana_ms(f, segundos: float = 0.6, repeticiones: int = 15) -> float:
    tiempos, inicio = [], time.perf_counter()
    while len(tiempos) < repeticiones and (len(tiempos) < 3 or time.perf_counter() - inicio < segundos):
        a = time.perf_counter()
        f()
        tiempos.append((time.perf_counter() - a) * 1000)
    return statistics.median(tiempos)


def medir() -> dict[str, tuple[float, float]]:
    salida = {}
    for op in OPERACIONES:
        peticion = {"operacion": op, "entrada": MUESTRAS[op]}
        calcular(copy.deepcopy(peticion)).desarrollo()
        salida[op] = (_mediana_ms(lambda: calcular(copy.deepcopy(peticion))),
                      _mediana_ms(lambda: calcular(copy.deepcopy(peticion)).desarrollo()))
    return salida


def _viabilidad(op: str, calculo: float, paso: float) -> str:
    if calculo >= 1:
        return NOTAS.get(op, "Sin estudiar")
    if paso < 1:
        return "Ya cumple"
    return "Cálculo ya cumple. Paso a paso: habría que instrumentar el código en vez de observarlo; no probado"


def tabla(tiempos: dict[str, tuple[float, float]]) -> str:
    calc = sum(c < 1 for c, _ in tiempos.values())
    paso = sum(p < 1 for _, p in tiempos.values())
    lineas = [
        "# Tiempos del motor de Física",
        "",
        f"Medido con `tools/physics_tiempos.py` en Python {platform.python_version()}, {platform.system()}, sobre el "
        "ejemplo de cada operación. Milisegundos, mediana. Otra máquina u otros datos darán otras cifras.",
        "",
        f"Por debajo de 1 ms: cálculo {calc} de {len(tiempos)}; cálculo más paso a paso {paso} de {len(tiempos)}.",
        "Las fórmulas de una operación no se ejecutan por separado: el tiempo es el de la operación entera.",
        "",
        "| Operación | Fórmulas | Cálculo (ms) | Con paso a paso (ms) | Bajar de 1 ms |",
        "|---|--:|--:|--:|---|",
    ]
    for op, (c, p) in sorted(tiempos.items(), key=lambda x: (-x[1][0], -x[1][1])):
        lineas.append(f"| `{op}` | {len(formulas.FORMULAS.get(op, ()))} | {c:.3f} | {p:.2f} | {_viabilidad(op, c, p)} |")
    return "\n".join(lineas) + "\n"


if __name__ == "__main__":
    texto = tabla(medir())
    if len(sys.argv) > 1:
        Path(sys.argv[1]).write_text(texto, encoding="utf-8")
    else:
        print(texto)
