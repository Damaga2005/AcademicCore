"""DL-11, regla 11 de AGENTS.md: reservado 15, esquemas **a mano fotografiados**;
una sola pasada sin ajustar y despues el ajuste del motor con estos casos.

Fuente (no se versiona; huella en SHA256): Wellesley College, CS 240 (otono 2021),
Supplemental Practice - Gates con soluciones (supp_practice_gates_soln.pdf): cuatro
fotos de circuitos dibujados a mano (lapiz y boligrafo) con su expresion oficial
(inciso b de cada problema) y su tabla de verdad. Las fotos se extraen del PDF con
pdfimages (las cuatro imagenes grandes, sin la mascara de cada una), como en la medida
original de la seccion 3.5 de la matriz.

Comparacion: la expresion de la unica salida del motor (o la llamada Y) tiene que dar
lo mismo que la expresion oficial en las 8 combinaciones de A, B, C. Tolerancia:
ninguna. Necesita el PDF en ACADEMICCORE_DL11_RESERVADO15_DIR, Tesseract, OpenCV,
Pillow y pdfimages; sin ellos se salta, salvo que ACADEMICCORE_EXIGIR_EXTERNOS
incluya reservado15.

Sin ajustar (primera pasada, seccion 3.5 de la matriz y re-medida el 2026-12-15):
los cuatro fallan cerrados. Despues: (a) las plantillas de forma aislada admiten el
dorso inclinado y el fondo concavo de la puerta dibujada a mano (primera columna de la
AND y columnas 2-5 de la OR/NOR), y (b) la vision trata como foto lo que es foto
(fondo gris: umbral adaptativo y cierre morfologico dentro de dibujo(), con deteccion
por fraccion de grises medios). Con eso coinciden los cuatro casos (el problema 2, desde 3.42); antes, los otros dos casos
siguen sin coincidir por causas distintas (salida de puerta
pequena ambigua y red con dos origenes en el nudo de B), documentadas en la matriz.
"""

from __future__ import annotations

import hashlib
import itertools
import os
import shutil
import subprocess
import tempfile

import pytest

SOL = "supp_practice_gates_soln.pdf"
SHA256_SOL = "466708bf3d0ac983ad09728bb60a18dd2e473bdcf6761b442db7db87c1b1bac4"
#: (id, indice de foto extraida, expresion oficial del inciso b)
CASOS = [
    ("wellesley-cs240-p1", 0, "(A+B)' + A'*B'*C"),
    ("wellesley-cs240-x1", 1, "(A*B)' + B'*C"),
    ("wellesley-cs240-p2", 2, "(A'*A + (B*C')')' + B"),
    ("wellesley-cs240-x2", 3, "(A + A*B*C')*B"),
]
SIN_AJUSTAR = {c[0]: "sin_soporte" for c in CASOS}
PRIMERA_PASADA_COINCIDEN = 0
ESTADO = {
    "wellesley-cs240-p1": "coincide",
    "wellesley-cs240-x1": "coincide",   # burbuja de entrada visible en la banda adaptativa sin cierre (3.41)
    "wellesley-cs240-p2": "coincide",   # tolerancia de superficie con driver de puerta (3.42)
    "wellesley-cs240-x2": "coincide",   # por superficie del fondo concavo: la B de paso no entra en la OR (3.40)
}
AJUSTADOS = frozenset(ESTADO)
DISCREPAN = frozenset(k for k, v in ESTADO.items() if v.startswith("discrepa"))


def _exigido() -> bool:
    return "reservado15" in os.environ.get("ACADEMICCORE_EXIGIR_EXTERNOS", "").split(",")


@pytest.fixture(scope="module")
def imagen():
    raiz = os.environ.get("ACADEMICCORE_DL11_RESERVADO15_DIR")
    falta = []
    if not raiz or not os.path.isdir(raiz):
        falta.append("ACADEMICCORE_DL11_RESERVADO15_DIR (el PDF del reservado 15)")
    if shutil.which("pdfimages") is None:
        falta.append("pdfimages (Poppler)")
    from academic_core.infrastructure import vision as V
    falta += V.disponibilidad()["falta"]
    if falta:
        if _exigido():
            pytest.fail("faltan: " + "; ".join(falta))
        pytest.skip("reservado 15 NO verificado; faltan: " + "; ".join(falta))
    ruta = os.path.join(raiz, SOL)
    with open(ruta, "rb") as fh:
        assert hashlib.sha256(fh.read()).hexdigest() == SHA256_SOL, ruta
    tmp = tempfile.mkdtemp(prefix="dl11-res15-")
    prefijo = os.path.join(tmp, "img")
    subprocess.run(["pdfimages", "-png", ruta, prefijo], capture_output=True, check=True)
    import glob
    pngs = sorted(glob.glob(prefijo + "-*.png"))
    fotos = [p for p in pngs if os.path.getsize(p) > 20000]
    assert len(fotos) == 4, "se esperaban 4 fotos y hay " + str(len(fotos))

    def leer(caso) -> bytes:
        with open(fotos[caso[1]], "rb") as fh:
            return fh.read()

    yield leer
    shutil.rmtree(tmp, ignore_errors=True)


def _resultado(caso, imagen):
    from academic_core.application import digital_lectura_imagen as LI
    from academic_core.domain.digital.boolean import parse_expr
    from academic_core.domain.digital.boolean.expr import evaluate, variables
    lec = LI.leer_imagen(imagen(caso), "esquema").lectura
    if lec.error is not None:
        assert not lec.expresiones and not lec.estados
        return "sin_soporte"
    if not lec.expresiones:
        return "sin_soporte"
    nombre = "Y" if any(t == "Y" for t, _e in lec.expresiones) else lec.expresiones[0][0]
    motor = dict(lec.expresiones)[nombre]
    oficial = parse_expr(caso[2])
    mayus = {v: v.upper() for v in variables(motor)}
    if len(set(mayus.values())) != len(mayus):
        return "discrepa" if lec.revisar else "discrepa_silenciosa"
    vs = sorted(set(variables(oficial)) | set(mayus.values()))
    for bits in itertools.product((0, 1), repeat=len(vs)):
        a = dict(zip(vs, bits))
        if evaluate(oficial, {v: a[v] for v in variables(oficial)}) != \
                evaluate(motor, {v: a[mayus[v]] for v in variables(motor)}):
            return "discrepa" if lec.revisar else "discrepa_silenciosa"
    return "coincide"


def _marcas(c):
    if c[0] in DISCREPAN:
        return [pytest.mark.xfail(strict=True, reason="discrepa")]
    return []


@pytest.mark.parametrize("caso", [pytest.param(c, id=c[0], marks=_marcas(c)) for c in CASOS])
def test_caso_reservado15(caso, imagen):
    assert _resultado(caso, imagen) == ESTADO[caso[0]]
    assert ESTADO[caso[0]] in ("coincide", "sin_soporte")


def test_respuestas_oficiales_coherentes():
    """Las expresiones de los incisos b equivalen a las simplificadas de los incisos d."""
    from academic_core.domain.digital.boolean import parse_expr
    from academic_core.domain.digital.boolean.expr import evaluate, variables

    def igual(a, b):
        ea, eb = parse_expr(a), parse_expr(b)
        vs = sorted(set(variables(ea)) | set(variables(eb)))
        return all(evaluate(ea, dict(zip(vs, bits))) == evaluate(eb, dict(zip(vs, bits)))
                   for bits in itertools.product((0, 1), repeat=len(vs)))

    assert igual("(A+B)' + A'*B'*C", "A'*B'")
    assert igual("(A*B)' + B'*C", "A' + B'")
    assert igual("(A'*A + (B*C')')' + B", "B")
    assert igual("(A + A*B*C')*B", "A*B")


def test_recuento_reservado15():
    estados = list(ESTADO.values())
    assert set(ESTADO) == {c[0] for c in CASOS} == set(SIN_AJUSTAR)
    assert (len(CASOS), estados.count("coincide"), estados.count("sin_soporte"),
            sum(1 for v in estados if v.startswith("discrepa"))) == (4, 4, 0, 0)
    assert list(SIN_AJUSTAR.values()).count("coincide") == PRIMERA_PASADA_COINCIDEN
    assert AJUSTADOS == frozenset(ESTADO)
