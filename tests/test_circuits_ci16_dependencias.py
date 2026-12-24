# SPDX-License-Identifier: MIT
"""CI-16 D10 (§19.1): «numpy, scipy, sympy y mpmath solo como oráculos opcionales de pruebas».
Desde el 2026-12-24, por decisión del usuario, numpy sí es dependencia del programa; las otras tres, no.

Método: en un subproceso se **bloquean** esas cuatro (como si no estuvieran instaladas) y se importan
los 900 módulos de `academic_core` (`circuits_sin_cientificas.py`). Hallazgos del 2026-11-23:
* solo dos módulos no se importaban, `ciclo_limite_opamp` y `ciclo_limite_real` (CI-AN-36), que usan
  numpy en todo su cálculo y que **ningún módulo de `src` importaba**: solo las pruebas. Por decisión
  del usuario (2026-11-25) salen del producto a `tests/oraculos/`: ahora **todos** los módulos de
  `src` se importan sin las cuatro, y una prueba impide que vuelvan a `src`. El 2026-12-01, también
  por decisión del usuario, `ciclo_limite_real` se borró (solo lo usaban pruebas del propio oráculo);
  `ciclo_limite_opamp` queda como referencia de las pruebas que miden el error del balance armónico;
* `laplace._parte_en_cuadraticas` importaba mpmath al llamarse: sin él, «Laplace…» habría fallado
  con `ModuleNotFoundError`. Ahora falla cerrado: el factor queda sin separar y se rehúsa con
  `EntradaInvalida`, el mismo camino que cuando las raíces no salen.

* 2026-12-19 (autorizado por el usuario): `physics.simulacion` y `physics.gravitacio_i_fluids`
  importaban numpy al cargarse y rompían la importación de `physics` y `ui.physics_lab`; ahora lo
  cargan al llamar y, sin numpy, esas simulaciones se rehúsan con UNSUPPORTED.

Qué **no** cubre: que cada función de `src` funcione sin ellas (solo la importación y el caso de
Laplace); las importaciones de `signals/` y `physics/` son de otros laboratorios (`signals` ya tiene
su respaldo sin numpy).
"""

from __future__ import annotations

import ast
import json
import subprocess
import sys
import tomllib
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
SRC = RAIZ / "src"
AYUDANTE = Path(__file__).with_name("circuits_sin_cientificas.py")

#: Módulos de `src` que necesitan numpy. Ninguno hasta el 2026-12-24, cuando el usuario decidió declararlo
#: como dependencia para las pantallas nuevas de Señales y audio. La lista es cerrada: ni la ventana antigua ni los
#: motores de Circuitos pueden entrar en ella sin que esta prueba lo diga.
SOLO_CON_NUMPY: set[str] = {f"academic_core.{paquete}.{m}" for paquete, nombres in {
    "application": "analog_modulation_study audio_study dft_study digital_link_study filter_study line_code_study listen noise_cascade_study noise_spectrum_study pulse_detection_study quantization_study rate_change_study window_study",
    "domain.signals": "eye_pattern filter_spec line_codes pcm pulse_compression rate_change sound_map window_measure",
    "ui": "qml_audio qml_comms qml_dft qml_filter_design qml_multiplex qml_nav qml_samples",
}.items() for m in nombres.split()}

#: los que necesitan numpy y se sacaron del producto (no pueden volver a `src`)
FUERA_DEL_PRODUCTO = ("ciclo_limite_opamp", "ciclo_limite_real")

#: de esos, los que además se borraron de `tests/oraculos/` (2026-12-01): solo los validaban pruebas
#: que comprobaban el oráculo contra sí mismo, sin tocar código del producto
BORRADOS = ("ciclo_limite_real",)


def _subproceso(*args, codigo: str | None = None) -> str:
    import os as _os
    _sep = _os.pathsep
    entorno = {"PYTHONPATH": f"{SRC}{_sep}{AYUDANTE.parent}", "QT_QPA_PLATFORM": "offscreen",
               "PYTHONUTF8": "1",
               "PATH": _os.environ.get("PATH", "") if _os.name == "nt" else "/usr/bin:/bin"}
    for _k in ("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA"):
        if _os.environ.get(_k):
            entorno[_k] = _os.environ[_k]
    orden = [sys.executable, "-c", codigo] if codigo else [sys.executable, str(AYUDANTE), *args]
    r = subprocess.run(orden, capture_output=True, text=True, timeout=600, env=entorno,
                       cwd=RAIZ, check=False)
    assert r.returncode == 0, r.stderr[-2000:]
    return r.stdout


def test_sin_dependencias_cientificas_se_importa_todo_src():
    salida = json.loads(_subproceso())
    assert len(salida) > 800                      # recorrió el paquete, no un trozo
    fallan = {m for m, e in salida.items() if e}
    assert fallan == SOLO_CON_NUMPY, {m: salida[m] for m in fallan ^ SOLO_CON_NUMPY}
    assert all("numpy" in salida[m] for m in fallan)      # y ninguno por scipy, sympy o mpmath


def test_los_motores_con_numpy_estan_fuera_del_producto():
    for nombre in FUERA_DEL_PRODUCTO:
        assert not list(SRC.rglob(f"{nombre}.py")), f"{nombre} ha vuelto a src"
        assert (RAIZ / "tests" / "oraculos" / f"{nombre}.py").exists() is (nombre not in BORRADOS)


def test_ningun_modulo_de_src_importa_los_que_necesitan_numpy():
    cortos = set(FUERA_DEL_PRODUCTO)
    usos = []
    for f in SRC.rglob("*.py"):
        mod = ".".join(f.relative_to(SRC).with_suffix("").parts)
        if mod in SOLO_CON_NUMPY:
            continue
        for nodo in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
            nombres = []
            if isinstance(nodo, ast.ImportFrom):
                nombres = [nodo.module or ""] + [a.name for a in nodo.names]
            elif isinstance(nodo, ast.Import):
                nombres = [a.name for a in nodo.names]
            if any(n.rsplit(".", 1)[-1] in cortos for n in nombres):
                usos.append((mod, nombres))
    assert usos == []


def test_de_las_cientificas_la_aplicacion_solo_declara_numpy():
    proyecto = tomllib.loads((RAIZ / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    todas = proyecto["dependencies"] + [d for g in proyecto.get("optional-dependencies", {}).values()
                                        for d in g]
    nombres = {d.split(">")[0].split("=")[0].split("<")[0].strip().lower() for d in todas}
    assert nombres & {"numpy", "scipy", "sympy", "mpmath"} == {"numpy"}


def test_laplace_sin_mpmath_rehusa_en_vez_de_romper():
    codigo = """
import circuits_sin_cientificas as B
B.instala()
from fractions import Fraction as F
from academic_core.domain.circuits.circuits import laplace as L
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
P = lambda *c: tuple(F(x) for x in c)
# (s+2)(s^2+1): racional + cuadrática sola, sin mpmath
lin, cuads = L.factoriza_completa(P(1, 2, 1, 2))
assert lin == [(F(-2), 1)] and len(cuads) == 1, (lin, cuads)
# (s^2+1)(2s^2+s+5): cuártico con dos cuadráticas escondidas; separarlas pide mpmath
try:
    L.factoriza_completa(P(2, 1, 7, 1, 5))
except EntradaInvalida as e:
    print("rehusa:", e)
else:
    raise SystemExit("sin mpmath debía rehusar")
"""
    salida = _subproceso(codigo=codigo)
    assert "rehusa: factor de grado 4" in salida, salida


def test_con_mpmath_el_mismo_cuartico_se_separa():
    """El contraste: el rechazo de arriba es por faltar mpmath, no por el polinomio."""
    import pytest
    pytest.importorskip("mpmath")
    from fractions import Fraction as F

    from academic_core.domain.circuits.circuits import laplace as L
    lin, cuads = L.factoriza_completa(tuple(F(x) for x in (2, 1, 7, 1, 5)))
    assert lin == [] and len(cuads) == 2


def test_simulaciones_de_fisica_sin_numpy_rehusan_en_vez_de_romper():
    """2026-12-19: `physics.simulacion` y `physics.gravitacio_i_fluids` importaban numpy al cargarse
    (rompían la importación de `physics` y `ui.physics_lab` sin numpy). Ahora lo cargan al llamar:
    sin numpy, las tres simulaciones que lo usan se rehúsan con UNSUPPORTED."""
    codigo = """
import circuits_sin_cientificas as B
B.instala()
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.domain.circuits.physics import simulacion as S, gravitacio_i_fluids as G
from academic_core.domain.circuits.physics.contrato import UnsupportedError
for f in (S.simulacion_calor_1d_explicita, S.simulacion_calor_2d_explicita, G.navier_stokes_canal_2d):
    try:
        f({}, Trace())
    except UnsupportedError as e:
        print("rehusa:", f.__name__, e)
    else:
        raise SystemExit(f.__name__ + " sin numpy debia rehusar")
"""
    salida = _subproceso(codigo=codigo)
    assert salida.count("rehusa:") == 3 and "numpy" in salida, salida
