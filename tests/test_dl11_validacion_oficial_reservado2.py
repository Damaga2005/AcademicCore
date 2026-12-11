"""DL-11, regla 11 de AGENTS.md: reservado 2, esquemas de puertas de fuentes nuevas.

Estos casos se buscaron **después** de ajustar el lector con UW CSE 369 y se ejecutaron una
sola vez, sin ajustar nada, antes de escribir esta prueba (resultado de esa primera pasada en
``docs/labs/DIGITAL_DL11_MATRIX.md`` §3.6). Son de autores y estilos distintos de UW.

Fuentes (no se versionan; huellas en ``SHA256``):
- Victoria University of Wellington, ENGR101, *Sample test questions – answers* (2007),
  pregunta 3, página 1 del PDF;
- UC Berkeley, CS61C primavera 2016, *Midterm 2 solutions*, Q1 a, página 3 del PDF
  (archivo de exámenes de HKN).

La prueba necesita los dos PDF en ``ACADEMICCORE_DL11_RESERVADO2_DIR``, Tesseract, OpenCV y
``pdftoppm``; sin ellos se salta, salvo que ``ACADEMICCORE_EXIGIR_EXTERNOS`` incluya
``reservado2``. Transcribe solo la página (``pdftoppm -r 200``) y la respuesta oficial;
el motor (``leer_esquema_en_pagina``) busca el esquema y lo lee.

Estado de cada caso (``ESTADO``): ``coincide`` exige que la función de la salida sea la
oficial en todas las combinaciones; ``sin_soporte`` exige que el motor falle cerrado (error y
ninguna expresión): un resultado leído distinto del oficial sería un error silencioso y la
prueba falla igual. Si un caso sin soporte empezara a leerse, la prueba falla para que se
compare con la respuesta oficial y se cambie su estado a mano.

Lo que esto NO demuestra: 2 casos no son una muestra; no dice nada de otros estilos.
"""

from __future__ import annotations

import hashlib
import itertools
import os
import shutil
import subprocess
import tempfile

import pytest

from academic_core.domain.digital.boolean import parse_expr
from academic_core.domain.digital.boolean.expr import evaluate

#: caso → (PDF, página, SHA-256, salida, entradas, minitérminos oficiales, de dónde sale)
CASOS = {
    "wgtn-engr101-2007-q3": (
        "2007-sample-terms-test-answers.pdf", 1,
        "91bd9edb6e711445d1f5d668226f0dc118beba45e56c4d23ab257d2cab1ac81b",
        "Q", ("A", "B", "C"), (0, 2, 4),
        "opción (a) rodeada: (A.B)+C con raya entera encima"),
    "berkeley-cs61c-sp16-mt2-q1a": (
        "cs61c_sp16_mt2_sol.pdf", 3,
        "fc21979f5008378b624022a62fd60f286b5b3514ef4aae2fa2d6c394057047d2",
        "Out", ("A", "B", "C"), (0, 1, 4),
        "tabla de verdad de la solución: Out = 1 en ABC = 000, 001, 100"),
}

#: estado medido; la primera pasada (sin ajustar) dio sin_soporte en los dos
ESTADO = {
    "wgtn-engr101-2007-q3": "sin_soporte",
    "berkeley-cs61c-sp16-mt2-q1a": "sin_soporte",
}


def _exigido() -> bool:
    return "reservado2" in os.environ.get("ACADEMICCORE_EXIGIR_EXTERNOS", "").split(",")


@pytest.fixture(scope="module")
def pagina():
    raiz = os.environ.get("ACADEMICCORE_DL11_RESERVADO2_DIR")
    falta = []
    if not raiz or not os.path.isdir(raiz):
        falta.append("ACADEMICCORE_DL11_RESERVADO2_DIR (los 2 PDF del reservado 2)")
    if shutil.which("pdftoppm") is None:
        falta.append("pdftoppm (Poppler)")
    from academic_core.infrastructure import vision as V
    falta += V.disponibilidad()["falta"]
    if falta:
        if _exigido():
            pytest.fail("faltan: " + "; ".join(falta))
        pytest.skip("reservado 2 NO verificado; faltan: " + "; ".join(falta))
    tmp = tempfile.mkdtemp(prefix="dl11-res2-")

    def leer(caso: str) -> bytes:
        pdf, pag, sha = CASOS[caso][:3]
        ruta = os.path.join(raiz, pdf)
        with open(ruta, "rb") as fh:
            assert hashlib.sha256(fh.read()).hexdigest() == sha, ruta
        salida = os.path.join(tmp, caso)
        subprocess.run(["pdftoppm", "-r", "200", "-f", str(pag), "-l", str(pag), "-png",
                        "-singlefile", ruta, salida], capture_output=True, check=True)
        with open(salida + ".png", "rb") as fh:
            return fh.read()
    yield leer
    shutil.rmtree(tmp, ignore_errors=True)


def test_estados_cubren_los_casos():
    assert set(ESTADO) == set(CASOS)
    assert set(ESTADO.values()) <= {"coincide", "sin_soporte"}


def test_minterminos_oficiales_bien_transcritos():
    # comprobación de la transcripción, no del motor: la opción (a) de Wellington
    f = parse_expr("((A*B)+C)'")
    vals = [i for i, b in enumerate(itertools.product((0, 1), repeat=3))
            if evaluate(f, dict(zip("ABC", b)))]
    assert tuple(vals) == CASOS["wgtn-engr101-2007-q3"][5]


@pytest.mark.parametrize("caso", sorted(CASOS))
def test_reservado2(caso, pagina):
    from academic_core.application.digital_lectura_imagen import leer_esquema_en_pagina
    _pdf, _pag, _sha, salida, entradas, minis, _fuente = CASOS[caso]
    lec = leer_esquema_en_pagina(pagina(caso))[0].lectura
    if ESTADO[caso] == "sin_soporte":
        assert lec.error is not None and not lec.expresiones, (
            "ya no falla cerrado: compárese con la respuesta oficial y cámbiese ESTADO",
            lec.texto())
        return
    assert lec.error is None, lec.error
    f = dict(lec.expresiones)[salida]
    leidos = [i for i, b in enumerate(itertools.product((0, 1), repeat=len(entradas)))
              if evaluate(f, dict(zip(entradas, b)))]
    assert tuple(leidos) == minis


def test_recuento_reservado2():
    """El catálogo (``DIGITAL_DL11_MATRIX.md`` §3.6) dice lo mismo que esta prueba."""
    import pathlib
    import re
    doc = (pathlib.Path(__file__).resolve().parents[1] / "docs" / "labs"
           / "DIGITAL_DL11_MATRIX.md").read_text(encoding="utf-8")
    sec = doc.split("\n## 3.6 ", 1)[1].split("\n## ", 1)[0]
    filas = dict(re.findall(r"^\| ([a-z0-9-]+) \|.*\| \**(coincide|discrepa|sin soporte)"
                            r"\**[^|]*\|$", sec, re.MULTILINE))
    assert filas == {k: v.replace("_", " ") for k, v in ESTADO.items()}
    bien = sum(v == "coincide" for v in ESTADO.values())
    assert (f"reservado 2: en el alcance {len(CASOS)}; coinciden {bien}; discrepan 0; "
            f"sin soporte {len(CASOS) - bien}") in sec
