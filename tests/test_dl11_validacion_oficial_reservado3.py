"""DL-11, regla 11 de AGENTS.md: reservado 3, casos nuevos ejecutados una sola vez sin ajustar.

Se buscaron **después** de ajustar el lector con los 42 casos de Georgia Tech ECE 2020
(``test_dl11_validacion_oficial_gt.py``) y se pasaron por el motor una vez, el 2026-12-12,
sin tocarlo (resultado en ``docs/labs/DIGITAL_DL11_MATRIX.md`` §3.11): 0 de 4 coincidieron.
Después **se ajustó el motor con ellos** (cabeceras de producto en los mapas, nombres en
minúscula espaciados, comas del nombre, la «D» con forma de AND, letras de 22 px), así que
ahora cuentan como ajustados (``AJUSTADOS``), no como evidencia independiente.

Correcciones de transcripción (no del motor): tres recuadros míos estaban mal (incluían el
punto final de la frase, cortaban la última raya del mapa de Toronto o dejaban fuera la «F»
del esquema de Fa18) y se corrigieron. La respuesta de Toronto se transcribe en mayúscula
(``W X Y Z``): el motor da los nombres en mayúscula y la notación no cambia la función.

Fuentes (no se versionan; huellas en ``SHA256``):
- Georgia Tech ECE 2020, Fa12, Quiz I (``fa12-ds-e1.pdf``), pregunta 3: ``F(A,B,C) = AB̄ +
  ĀC + ABC̄``; la clave (``fa12-ds-s1.pdf``) da la tabla y ``F = m1 + m3 + m4 + m5 + m6``;
- Georgia Tech ECE 2020, Fa18, Final (``fa18-kj-ef.pdf``): problema 4, mapa con cabeceras
  de producto (``C̄D̄ C̄D CD CD̄``, ``ĀB̄ ĀB AB AB̄``); clave (``fa18-kj-sf.pdf``):
  ``ĀB̄D + BD̄ + AD̄ + AB + AC``; problema 1, esquema de puertas ANSI; clave:
  ``F = ¬(¬(A·B̄) · ¬(B̄+C) · D)``;
- University of Toronto, ECE 241F, examen final de 2007 (``241exam07fall.pdf``), Q2: mapa
  ``wx``/``yz`` con códigos Gray; la solución (``241exam07fall_solutions.pdf``) da recubrimientos
  de coste 25, como ``f = w̄x̄ȳ + wxȳ + yz̄ + w̄xz + wx̄z`` (se exige la equivalencia: la pregunta
  no pide el mínimo).

Necesita los tres PDF en ``ACADEMICCORE_DL11_RESERVADO3_DIR``, Tesseract, OpenCV y
``pdftoppm``; sin ellos se salta, salvo que ``ACADEMICCORE_EXIGIR_EXTERNOS`` incluya
``reservado3``. La prueba transcribe la página (``pdftoppm -r 150``), el recuadro y la
respuesta oficial; el motor lee (``leer_expresion``, ``leer_karnaugh``, ``leer_esquema``) y
``digital_lab`` resuelve. Hoy los 4 coinciden (ajustados); si uno dejara de coincidir, su
estado tendría que cambiarse a mano (``discrepa`` es ``xfail`` estricto).

Lo que esto NO demuestra: 4 casos no son una muestra; la primera pasada (0 de 4, ninguno
mal en silencio) es la única medida sin ajustar; lo que coincide ahora coincide porque el
motor se ajustó con estos mismos casos.
"""

from __future__ import annotations

import hashlib
import itertools
import os
import shutil
import subprocess
import tempfile

import pytest
import test_dl11_validacion_oficial as MIT
import test_dl11_validacion_oficial_gt as GT

from academic_core.domain.digital.boolean import parse_expr, to_text
from academic_core.domain.digital.boolean.expr import evaluate

SHA256 = {
    "fa12-ds-e1.pdf": "f225f0deb836d49eb3ee43eb6c81f949c985744bc1133a71e30489504f4bb7e4",
    "fa18-kj-ef.pdf": "a35b84550902889e0df6686bee0e10682504b0005b03223ccde03a2ba148bea0",
    "241exam07fall.pdf": "2418063e9336c55bf8d5c716d10b59a8e24e72c956458653fe005d07dab4995a",
}

# (caso, PDF, página, recuadro a 150 ppp, tipo e/k/s, forma, respuestas oficiales)
CASOS = [
    ("gt-fa12-e1-Q3", "fa12-ds-e1.pdf", 4, (288, 150, 554, 198), "e", "eq",
     ["F(A,B,C) = Σm(1,3,4,5,6)"]),
    ("gt-fa18-ef-P4", "fa18-kj-ef.pdf", 6, (80, 190, 510, 580), "k", "sop",
     ["A'*B'*D + B*D' + A*D' + A*B + A*C"]),
    ("gt-fa18-ef-P1", "fa18-kj-ef.pdf", 3, (340, 90, 1000, 380), "s", "eq",
     ["((A*B')'*(B'+C)'*D)'"]),
    ("tor-ece241-07f-Q2", "241exam07fall.pdf", 4, (285, 255, 720, 575), "k", "eq",
     ["W'*X'*Y' + W*X*Y' + Y*Z' + W'*X*Z + W*X'*Z"]),
]

#: primera pasada, 2026-12-12, sin ajustar: discrepa (nombre y una letra mal leídos, salió
#: para revisar), y tres sin soporte (cabeceras de producto «hacen falta 2 letras»; «G1
#: (AND) tiene 0 entradas conectadas»; nombres «w x»/«y z» espaciados en minúscula)
SIN_AJUSTAR = {
    "gt-fa12-e1-Q3": "discrepa",
    "gt-fa18-ef-P4": "sin_soporte",
    "gt-fa18-ef-P1": "sin_soporte",
    "tor-ece241-07f-Q2": "sin_soporte",
}
PRIMERA_PASADA_COINCIDEN = 0
#: estado actual, después de ajustar el motor con estos casos
ESTADO = {
    "gt-fa12-e1-Q3": "coincide",
    "gt-fa18-ef-P4": "coincide",
    "gt-fa18-ef-P1": "coincide",
    "tor-ece241-07f-Q2": "coincide",
}
AJUSTADOS = frozenset(ESTADO)


def _exigido() -> bool:
    return "reservado3" in os.environ.get("ACADEMICCORE_EXIGIR_EXTERNOS", "").split(",")


@pytest.fixture(scope="module")
def pagina():
    raiz = os.environ.get("ACADEMICCORE_DL11_RESERVADO3_DIR")
    falta = []
    if not raiz or not os.path.isdir(raiz):
        falta.append("ACADEMICCORE_DL11_RESERVADO3_DIR (los 3 PDF del reservado 3)")
    if shutil.which("pdftoppm") is None:
        falta.append("pdftoppm (Poppler)")
    from academic_core.infrastructure import vision as V
    falta += V.disponibilidad()["falta"]
    if falta:
        if _exigido():
            pytest.fail("faltan: " + "; ".join(falta))
        pytest.skip("reservado 3 NO verificado; faltan: " + "; ".join(falta))
    tmp = tempfile.mkdtemp(prefix="dl11-res3-")
    cache: dict = {}

    def leer(pdf: str, pag: int) -> bytes:
        if (pdf, pag) not in cache:
            ruta = os.path.join(raiz, pdf)
            with open(ruta, "rb") as fh:
                assert hashlib.sha256(fh.read()).hexdigest() == SHA256[pdf], ruta
            salida = os.path.join(tmp, f"{pdf}-{pag}")
            subprocess.run(["pdftoppm", "-r", "150", "-f", str(pag), "-l", str(pag), "-png",
                            "-singlefile", ruta, salida], capture_output=True, check=True)
            with open(salida + ".png", "rb") as fh:
                cache[(pdf, pag)] = fh.read()
        return cache[(pdf, pag)]
    yield leer
    shutil.rmtree(tmp, ignore_errors=True)


def _leer(caso, pagina):
    """``(lo leído como texto o None, lectura)``; en un esquema, la expresión de su salida."""
    from academic_core.application import digital_lectura_imagen as LI
    _id, pdf, pag, zona, tipo, _forma, _ofs = caso
    png = MIT._recorte(pagina(pdf, pag), zona)
    if tipo == "e":
        lec = LI.leer_expresion(png).lectura
        return (None if lec.expr is None else to_text(lec.expr)), lec
    if tipo == "k":
        lec = LI.leer_karnaugh(png).lectura
        return (None if lec.tabla is None else LI.texto_karnaugh(lec.tabla)), lec
    lec = LI.leer_esquema(png).lectura
    if lec.error is not None or len(lec.expresiones) != 1:
        return None, lec
    return to_text(dict(lec.expresiones).popitem()[1]), lec


def _marcas(c):
    if ESTADO[c[0]] == "discrepa":
        return [pytest.mark.xfail(strict=True, reason="discrepa (primera pasada)")]
    return []


@pytest.mark.parametrize("caso", [pytest.param(c, id=c[0], marks=_marcas(c)) for c in CASOS
                                  if ESTADO[c[0]] != "sin_soporte"])
def test_caso_reservado3(caso, pagina):
    texto, lec = _leer(caso, pagina)
    assert texto is not None, lec.error
    assert GT._coincide(texto, caso[5], caso[6]), (texto, caso[6])


def test_respuestas_oficiales_coherentes():
    """Sin imagen: las respuestas transcritas son la función del enunciado (comprobación de
    la transcripción, no del motor): Fa12 frente a la expresión impresa, Toronto frente a los
    minitérminos impresos, Fa18 P1 frente a la tabla de la clave (F = 0 solo en 0101 y
    1101)."""
    from academic_core.application import digital_lab
    assert digital_lab.comprobar("A*B' + A'*C + A*B*C'", CASOS[0][6][0]).equivalentes
    assert digital_lab.comprobar(
        "F(W,X,Y,Z) = Σm(0,1,2,5,6,7,9,10,11,12,13,14)", CASOS[3][6][0]).equivalentes
    e = parse_expr(CASOS[2][6][0])
    for bits in itertools.product((0, 1), repeat=4):
        v = dict(zip("ABCD", bits))
        assert int(evaluate(e, v)) == (0 if bits in ((0, 1, 0, 1), (1, 1, 0, 1)) else 1), bits
    assert {c[0] for c in CASOS} == set(ESTADO) and {c[1] for c in CASOS} == set(SHA256)


def test_recuento_reservado3():
    n = len(CASOS)
    bien = sum(v == "coincide" for v in ESTADO.values())
    mal = sum(v == "discrepa" for v in ESTADO.values())
    sin = sum(v == "sin_soporte" for v in ESTADO.values())
    print(f"reservado 3: en el alcance {n}; coinciden {bien}; discrepan {mal}; sin soporte {sin}")
    assert (n, bien, mal, sin) == (4, 4, 0, 0)
    assert PRIMERA_PASADA_COINCIDEN == sum(v == "coincide" for v in SIN_AJUSTAR.values()) == 0
    assert set(SIN_AJUSTAR) == set(ESTADO) == AJUSTADOS
