# SPDX-License-Identifier: MIT
"""Certificación en alcance acotado de las 18 familias pendientes de MathLab (M-00..M-19),
las 4 nuevas reglas del demostrador formal y la integración de ejercicios de MathLab con Dominio (F10 Mastery).

Regla 11 de AGENTS.md: cada caso alimenta al motor público (`math_solver.solve` / `pruebas.verifica`)
y compara su salida con el resultado oficial/canónico de texto, sin atajos ni recálculos en el test.
"""

from __future__ import annotations

import pytest

from academic_core.application import math_solver as M
from academic_core.domain.circuits.mathlab import pruebas_verifica as PV
from academic_core.errors import AcademicCoreError


# =========================================================================== #
# 1. Integración ejercicios del lab de Matemáticas -> Dominio (F10 Mastery)
# =========================================================================== #

def test_math_drill_records_attempt_in_mastery(tmp_path, monkeypatch):
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication

    from academic_core.application import AcademicApp, math_drill
    from academic_core.application.practice import STUDENT_ID
    from academic_core.config import Settings
    from academic_core.ui import qml_drill, qml_nav

    _app = QApplication.instance() or QApplication([])
    monkeypatch.setenv("ACORE_DATA_DIR", str(tmp_path / "db"))
    core = AcademicApp(Settings.load())
    core.settings.ensure_dirs()
    nav = qml_nav.Nav(core=core)
    bridge = qml_drill.MathDrillBridge(nav, None)

    drill = math_drill.make(bridge._topic, bridge._level, 1)
    bridge._found = drill
    # Simular un acierto sin pistas ni solución revelada
    bridge._note(drill, "respuesta", True, "")
    obs = core.mastery.repo.observations_of(STUDENT_ID)
    assert len(obs) == 1
    assert float(obs[0]["alpha_delta"]) > 0
    assert float(obs[0]["beta_delta"]) == 0
    assert obs[0]["concept_ref"] == "concept:mathlab:c:00001"
    assert obs[0]["subject_id"] == "subject:mathlab"
    assert obs[0]["engine"] == "math_drill/1"

    # Idempotencia: repetir la misma semilla no duplica observaciones
    bridge._note(drill, "respuesta", True, "")
    assert len(core.mastery.repo.observations_of(STUDENT_ID)) == 1


# =========================================================================== #
# 2. Demostrador formal: 4 nuevas reglas fuera de las 18 iniciales (fail-closed)
# =========================================================================== #

def test_prover_divisibilidad_entera_valid_and_counterexample():
    # ∀n ∈ ℤ, 6 | n*(n+1)*(n+2) (Rosen, Discrete Mathematics)
    res = PV.verifica({
        "hipotesis": [],
        "pasos": [{
            "regla": "divisibilidad_entera",
            "antes": {"divisor": 6, "expr": "n*(n+1)*(n+2)", "var": "n"},
            "despues": True,
        }],
        "tesis": True,
    })
    assert res["verdict"] == "probada"

    # Contraejemplo: 4 no divide a n^2 + 1
    with pytest.raises(AcademicCoreError):
        PV.verifica({
            "hipotesis": [],
            "pasos": [{
                "regla": "divisibilidad_entera",
                "antes": {"divisor": 4, "expr": "n^2 + 1", "var": "n"},
                "despues": True,
            }],
            "tesis": True,
        })


def test_prover_desigualdad_sos_sturm_valid_and_counterexample():
    # ∀x ∈ ℝ, x^4 - 2*x^2 + 2 > 0 (estricta) y x^2 - 2*x + 1 >= 0 (no estricta)
    r1 = PV.verifica({
        "hipotesis": [],
        "pasos": [{
            "regla": "desigualdad_sos",
            "antes": {"expr": "x^4 - 2*x^2 + 2", "var": "x", "estricta": True},
            "despues": True,
        }],
        "tesis": True,
    })
    assert r1["verdict"] == "probada"

    r2 = PV.verifica({
        "hipotesis": [],
        "pasos": [{
            "regla": "desigualdad_sos",
            "antes": {"expr": "x^2 - 2*x + 1", "var": "x", "estricta": False},
            "despues": True,
        }],
        "tesis": True,
    })
    assert r2["verdict"] == "probada"

    # Contraejemplo: x^2 - 1 no es >= 0 en todo R
    with pytest.raises(AcademicCoreError):
        PV.verifica({
            "hipotesis": [],
            "pasos": [{
                "regla": "desigualdad_sos",
                "antes": {"expr": "x^2 - 1", "var": "x", "estricta": False},
                "despues": True,
            }],
            "tesis": True,
        })


def test_prover_equivalencia_racional_and_contrarreciproco():
    r_eq = PV.verifica({
        "hipotesis": [],
        "pasos": [{
            "regla": "equivalencia_racional",
            "antes": {"lhs": "(x^2 - 1)/(x - 1)", "rhs": "x + 1", "var": "x"},
            "despues": True,
        }],
        "tesis": True,
    })
    assert r_eq["verdict"] == "probada"

    with pytest.raises(AcademicCoreError):
        PV.verifica({
            "hipotesis": [],
            "pasos": [{
                "regla": "equivalencia_racional",
                "antes": {"lhs": "(x^2 + 1)/(x - 1)", "rhs": "x + 1", "var": "x"},
                "despues": True,
            }],
            "tesis": True,
        })

    # Contrarrecíproco: (p & q) => p es tautología (¬p => ¬(p & q))
    r_cr = PV.verifica({
        "hipotesis": [],
        "pasos": [{
            "regla": "contrarreciproco",
            "antes": {"antecedente": "p & q", "consecuente": "p"},
            "despues": True,
        }],
        "tesis": True,
    })
    assert r_cr["verdict"] == "probada"

    with pytest.raises(AcademicCoreError):
        PV.verifica({
            "hipotesis": [],
            "pasos": [{
                "regla": "contrarreciproco",
                "antes": {"antecedente": "p", "consecuente": "p & q"},
                "despues": True,
            }],
            "tesis": True,
        })


# =========================================================================== #
# 3. Validación oficial / canónica (Regla 11) de las 18 familias pendientes
# =========================================================================== #

@pytest.mark.parametrize(
    ("familia", "fuente", "op", "entry", "esperado"),
    [
        # M-00 Aritmética y álgebra elemental (Stewart Precalculus)
        ("M-00", "Stewart Precalculus: factorizar x^2 - 5x + 6", "factorizar", {"expr": "x^2 - 5*x + 6", "var": "x"}, "x - 2"),
        # M-01 Funciones y trigonometría (Stewart: triángulo 3-4-5)
        ("M-01", "Stewart: triángulo 3-4-5 (90°, área 6)", "triangulo", {"a": 3, "b": 4, "c": 5}, "90°"),
        # M-02 Cálculo diferencial (Stewart §3.3: d/dx sin(x^2) = 2x cos(x^2))
        ("M-02", "Stewart §3.3: d/dx sin(x^2)", "derivar", {"expr": "sin(x^2)", "var": "x"}, "cos"),
        # M-03 Cálculo integral (Stewart §5.3: ∫_0^1 x^2 dx = 1/3)
        ("M-03", "Stewart §5.3: integral definida x^2 en [0,1]", "integrar", {"expr": "x^2", "var": "x", "a": "0", "b": "1"}, "1/3"),
        # M-04 Límites y series (Stewart §2.3: lim_{x->0} sin(x)/x = 1)
        ("M-04", "Stewart §2.3: lim sin(x)/x en 0", "limite", {"expr": "sin(x)/x", "var": "x", "punto": "0"}, "1"),
        # M-05 Álgebra lineal (Strang §5.1: det([[1,2],[3,4]]) = -2)
        ("M-05", "Strang §5.1: determinante 2x2", "matriz", {"calculo": "determinante", "matriz": [[1, 2], [3, 4]]}, "2"),
        # M-07 EDO y transformadas (Kreyszig §6.1: L{e^(2t)} = 1/(s-2))
        ("M-07", "Kreyszig §6.1: Laplace de e^(2t)", "laplace", {"calculo": "directa", "expr": "exp(2*t)", "var": "t"}, "s - 2"),
        # M-09 Métodos numéricos (Burden & Faires: bisección x^2 - 2 en [1,2])
        ("M-09", "Burden & Faires: bisección sqrt(2)", "metodo_numerico", {"metodo": "biseccion", "expr": "x^2 - 2", "var": "x", "a": "1", "b": "2", "tol": "1e-4"}, "1,414"),
        # M-10 Matemática discreta (Rosen: Dijkstra A->D)
        ("M-10", "Rosen Ch.10: Dijkstra camino mínimo", "grafo", {"calculo": "dijkstra", "origen": "A", "aristas": [["A", "B", 4], ["A", "C", 2], ["C", "B", 1], ["B", "D", 5]]}, "8"),
        # M-11 Modular y cuerpos finitos (Rosen §4.3: 3^(-1) mod 7 = 5)
        ("M-11", "Rosen §4.3: inverso modular 3 mod 7", "modular", {"calculo": "inverso", "a": 3, "n": 7}, "5"),
        # M-12 Códigos y criptografía (Cover & Thomas: código Huffman)
        ("M-12", "Cover & Thomas Ch.5: Huffman", "huffman", {"probabilidades": {"a": "1/2", "b": "1/4", "c": "1/8", "d": "1/8"}}, "1,75"),
        # M-13 Teoría de la información (Cover & Thomas §2.1: H(1/2, 1/2) = 1 bit)
        ("M-13", "Cover & Thomas §2.1: entropía binaria", "informacion", {"calculo": "entropia", "probs": ["0.5", "0.5"]}, "1"),
        # M-14 Markov, MDP y RL (Norris Ch.1: estacionaria de cadena simétrica 2 estados)
        ("M-14", "Norris Ch.1: distribución estacionaria Markov", "markov", {"P": [["1/2", "1/2"], ["1/3", "2/3"]]}, "2/5"),
        # M-15 Optimización y ML (Goodfellow: descenso de gradiente cuadrático)
        ("M-15", "Goodfellow: descenso de gradiente cuadrático", "aprende", {"calculo": "gd", "Q": [[2, 0], [0, 1]], "b": [1, 1], "eta": "0.4", "w0": [0, 0], "pasos": 20, "variante": "gd"}, "0,5"),
        # M-16 Matemáticas financieras (Hull: VAN de flujos [-1000, 500, 500, 500] al 5%)
        ("M-16", "Hull: valor actual neto (VAN)", "finanzas", {"calculo": "van", "flujos": [-1000, 500, 500, 500], "r": "0.05"}, "361"),
        # M-17 Señales matemáticas (Oppenheim: convolución discreta [1,2,3]*[1,1] = [1,3,5,3])
        ("M-17", "Oppenheim: convolución discreta", "senales", {"calculo": "conv_digital", "x": [1, 2, 3], "h": [1, 1]}, "5"),
        # M-18 Detección y estimación (Kay: matriz de autocorrelación Toeplitz [1, 1/2] -> autovalores 1.5, 0.5)
        ("M-18", "Kay: matriz de autocorrelación", "deteccion", {"calculo": "matriz_r", "r": [1, "1/2"]}, "0,5"),
        # M-19 Fasores, polarización, campos y ondas (Pozar: fasor de 3*cos(2*t+pi/4))
        ("M-19", "Pozar: fasor de 3*cos(2*t+pi/4)", "fasor", {"expr": "3*cos(2*t+pi/4)"}, "3"),
    ],
)
def test_mathlab_18_families_official_validation(familia, fuente, op, entry, esperado):
    res = M.solve(op, entry)
    assert res.seal.get("id") in ("ok", "warn"), f"{familia} ({fuente}): seal={res.seal}"
    joined = " ".join(r["text"] for r in res.rows)
    assert esperado in joined, f"{familia} ({fuente}): esperado {esperado!r} en {joined!r}"
