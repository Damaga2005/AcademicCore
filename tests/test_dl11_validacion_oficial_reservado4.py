"""DL-11, regla 11 de AGENTS.md: reservado 4, casos nuevos; primera pasada sin ajustar y
después **ajustados**.

Se buscaron **después** de ajustar el lector con el reservado 3
(``test_dl11_validacion_oficial_reservado3.py``) y se pasaron por el motor una vez, el
2026-12-12, sin tocarlo (``SIN_AJUSTAR``: 1 de 12). Después, por petición expresa («mejorar
el motor, darle muchas formas distintas»), el motor se **ajustó con estos casos**
(``ESTADO``: 9 de 12): desde entonces cuentan como ajustados (``AJUSTADOS``), no como
evidencia independiente; la medida sin ajustar siguiente es la del reservado 5
(resultado en ``docs/labs/DIGITAL_DL11_MATRIX.md`` §3.12).
Son de tres universidades y cuatro cursos; ninguno se había mirado antes de la primera pasada.

Fuentes (no se versionan; huellas en ``SHA256``):
- Georgia Tech ECE 2020, Fa12, Quiz II (``fa12-ds-e2.pdf``; clave ``fa12-ds-s2.pdf``):
  1a) decodificador 2-4 con su NOR, ``Z = C̄``; 2a) mapa ``WX``/``YZ``, «todos los
  implicantes primos»: ``W̄Ȳ, XȲ, WY, WZ, WX, ȲZ``; 2b) ``F = XȲ + WX + X̄YZ̄ + W̄XY``,
  producto de sumas mínimo ``(X + Y)(X + Z̄)``;
- University of Toronto ECE 241F, examen final de 2004 (``241exam04fall.pdf``; solución
  ``241exam04fall_solutions.pdf``), Q3a: ``f(x3,x2,x1,x0) = Σm(0,4,7,8,9,12,13,15)``, SOP
  mínima ``x̄1x̄0 + x3x̄1 + x2x1x0``; examen final de 2006 (``241exam06fall.pdf``), Q1(ii):
  mapas ``f`` y ``g`` con indiferentes; la solución da ``f = (x1+x̄3+x̄4)(x̄2+x̄3+x̄4)(x̄2+x4)`` y
  ``g = (x1+x̄3+x̄4)(x̄2+x̄3+x̄4)(x̄1+x3+x̄4)`` (coste conjunto mínimo; aquí se exige solo la
  equivalencia en las celdas que no son indiferentes: valida la **lectura** del mapa);
- UC San Diego CSE 140, primavera de 2018, Midterm 1 A y B (``mid1Asol.pdf``,
  ``mid1Bsol.pdf``: el enunciado va impreso en la solución): Q3, ``Σm(…) + Σd(…)`` con
  **todas** las SOP mínimas que da la solución (6 en A, 1 en B); Q4, ``Σm(…) + Σd(…)`` con
  sus 2 POS mínimas; Q5, una expresión con ``⊕`` que la solución reduce a ``y`` (A) y a ``x``
  (B).

Notación (no cambia la función): las respuestas de Toronto y UCSD van en minúscula en la
fuente y se transcriben en mayúscula; lo leído por el motor se compara con las letras de sus
variables pasadas a mayúscula (``_mayus``).

Necesita los cinco PDF en ``ACADEMICCORE_DL11_RESERVADO4_DIR``, Tesseract, OpenCV y
``pdftoppm``; sin ellos se salta, salvo que ``ACADEMICCORE_EXIGIR_EXTERNOS`` incluya
``reservado4``. La prueba transcribe la página (``pdftoppm -r 150``), el recuadro y la
respuesta oficial; el motor lee (``leer_expresion``, ``leer_karnaugh``, ``leer_esquema``) y
``digital_lab`` resuelve (``karnaugh(…).soluciones`` y ``.primos``, ``comprobar``).
``sin_soporte`` exige que el motor falle cerrado; ``discrepa`` es ``xfail`` estricto y además
se exige que salga marcado «revisar». Tolerancia: ninguna (lógica exacta).

Lo que esto NO demuestra: 12 casos de cuatro cursos no son una muestra representativa de
todos los exámenes; miden solo estos recortes, renderizados así.
"""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import subprocess
import tempfile

import pytest
import test_dl11_validacion_oficial as MIT
import test_dl11_validacion_oficial_gt as GT

from academic_core.domain.digital.boolean import parse_expr, to_text

SHA256 = {
    "fa12-ds-e2.pdf": "5e49d3da05165a773be5c736e382d5b8b4f3298fe2c572566e324fd131b0cca1",
    "241exam04fall.pdf": "6f30e92698d921d7154243e2ac11a8e0f5aad90f666f4fb773df5f73e7676565",
    "241exam06fall.pdf": "fe1a0371a4837d8f330f1b498b9b4223f5b6ac4f8784f780b28317525fb04c9b",
    "mid1Asol.pdf": "a8ecc36078ab05a7adcc3b7bb3fb6abc668fc83090cde00ed0b399e6301929a0",
    "mid1Bsol.pdf": "4d41d4d05613b5505ec03c479ba9fda5ff1fdb201f80f2c3cebdec006ae73d8d",
}

# (caso, PDF, página, recuadro a 150 ppp, tipo e/k/s, forma, respuestas oficiales)
# forma: "sop"/"pos" (cada oficial entre las mínimas), "eq" (equivalencia), "primos" (el
# conjunto de implicantes primos es exactamente el oficial)
CASOS = [
    ("gt-fa12-e2-Q1a", "fa12-ds-e2.pdf", 2, (185, 310, 690, 525), "s", "eq", ["C'"]),
    ("gt-fa12-e2-Q2a", "fa12-ds-e2.pdf", 3, (100, 225, 500, 600), "k", "primos",
     ["W'*Y'", "X*Y'", "W*Y", "W*Z", "W*X", "Y'*Z"]),
    ("gt-fa12-e2-Q2b", "fa12-ds-e2.pdf", 3, (180, 928, 478, 972), "e", "pos",
     ["(X + Y)*(X + Z')"]),
    ("tor-ece241-04f-Q3a", "241exam04fall.pdf", 4, (255, 238, 570, 272), "e", "sop",
     ["X1'*X0' + X3*X1' + X2*X1*X0"]),
    ("tor-ece241-06f-Q1ii-f", "241exam06fall.pdf", 3, (285, 262, 615, 575), "k", "eq",
     ["(X1 + X3' + X4')*(X2' + X3' + X4')*(X2' + X4)"]),
    ("tor-ece241-06f-Q1ii-g", "241exam06fall.pdf", 3, (665, 262, 1000, 575), "k", "eq",
     ["(X1 + X3' + X4')*(X2' + X3' + X4')*(X1' + X3 + X4')"]),
    ("ucsd-cse140-18s-A-Q3", "mid1Asol.pdf", 2, (120, 935, 739, 975), "e", "sop",
     ["A'*D + A*D' + A'*B'*C' + C*D", "A'*D + A*D' + B'*C'*D' + C*D",
      "A'*D + A*D' + A'*B'*C' + B*C", "A'*D + A*D' + B'*C'*D' + B*C",
      "A'*D + A*D' + A'*B'*C' + A*C", "A'*D + A*D' + B'*C'*D' + A*C"]),
    ("ucsd-cse140-18s-A-Q4", "mid1Asol.pdf", 4, (120, 260, 497, 298), "e", "pos",
     ["(A' + C)*(A + C')*(B' + C')", "(A' + C)*(A + C')*(A' + B')"]),
    ("ucsd-cse140-18s-A-Q5", "mid1Asol.pdf", 5, (120, 435, 609, 469), "e", "eq", ["Y"]),
    ("ucsd-cse140-18s-B-Q3", "mid1Bsol.pdf", 2, (120, 1143, 691, 1183), "e", "sop",
     ["B*D' + A'*D' + A'*B + B'*C'*D"]),
    ("ucsd-cse140-18s-B-Q4", "mid1Bsol.pdf", 4, (120, 416, 497, 456), "e", "pos",
     ["(A + C)*(B' + C')", "(A + C)*(A' + C')"]),
    ("ucsd-cse140-18s-B-Q5", "mid1Bsol.pdf", 5, (120, 508, 610, 542), "e", "eq", ["X"]),
]

#: primera (y única) pasada sin ajustar, 2026-12-12; lo que dijo el motor, en el comentario
SIN_AJUSTAR = {
    "gt-fa12-e2-Q1a": "sin_soporte",          # «el terminal «E» tiene cables a los dos lados»
    "gt-fa12-e2-Q2a": "sin_soporte",          # «dos códigos sobre la columna 3»
    "gt-fa12-e2-Q2b": "coincide",             # W'XY + WX + X'YZ' + XY' (sale para revisar)
    "tor-ece241-04f-Q3a": "sin_soporte",      # «carácter no reconocido…: «.»» (Σm, subíndices)
    "tor-ece241-06f-Q1ii-f": "sin_soporte",   # «hay códigos solo en parte de las filas…»
    "tor-ece241-06f-Q1ii-g": "sin_soporte",   # ídem
    "ucsd-cse140-18s-A-Q3": "sin_soporte",    # «carácter no reconocido…: «©»» (Σm(…) + Σd(…))
    "ucsd-cse140-18s-A-Q4": "sin_soporte",    # ídem
    "ucsd-cse140-18s-A-Q5": "discrepa",       # «⊕» mal leído; sale para revisar
    "ucsd-cse140-18s-B-Q3": "sin_soporte",    # ««2» no es válido…» (Σm)
    "ucsd-cse140-18s-B-Q4": "sin_soporte",    # ««4» no es válido…» (Σm)
    "ucsd-cse140-18s-B-Q5": "sin_soporte",    # «carácter no reconocido…: «@»» (⊕)
}
PRIMERA_PASADA_COINCIDEN = 1
#: estado actual, **después de ajustar el motor con estos casos** (2026-12-12): listas de
#: términos Σm/ΠM/d, «⊕» por su forma, rótulos con subíndices «X₁X₂», raya diagonal de la
#: esquina, código Gray deducido, subíndice fuera de serie corregido, celdas en blanco = 0
ESTADO = {
    "gt-fa12-e2-Q1a": "sin_soporte",          # decodificador 2-4 (MSI): no se leen esquemas MSI
    "gt-fa12-e2-Q2a": "coincide",             # celdas en blanco = 0 (marcadas)
    "gt-fa12-e2-Q2b": "coincide",
    "tor-ece241-04f-Q3a": "coincide",         # «x₀» leído «X9», corregido a X0 y marcado
    "tor-ece241-06f-Q1ii-f": "coincide",      # subíndices y diagonal (marcado)
    "tor-ece241-06f-Q1ii-g": "coincide",      # ídem; código «O1» deducido «01» (marcado)
    "ucsd-cse140-18s-A-Q3": "coincide",
    "ucsd-cse140-18s-A-Q4": "coincide",
    "ucsd-cse140-18s-A-Q5": "discrepa",       # «⊕» visto; la «x» cursiva de LaTeX leída a/v/r/e/t
    "ucsd-cse140-18s-B-Q3": "coincide",
    "ucsd-cse140-18s-B-Q4": "coincide",
    "ucsd-cse140-18s-B-Q5": "discrepa",       # ídem
}
#: casos usados para ajustar: ya no son evidencia independiente
AJUSTADOS = frozenset(ESTADO)


def _exigido() -> bool:
    return "reservado4" in os.environ.get("ACADEMICCORE_EXIGIR_EXTERNOS", "").split(",")


@pytest.fixture(scope="module")
def pagina():
    raiz = os.environ.get("ACADEMICCORE_DL11_RESERVADO4_DIR")
    falta = []
    if not raiz or not os.path.isdir(raiz):
        falta.append("ACADEMICCORE_DL11_RESERVADO4_DIR (los 5 PDF del reservado 4)")
    if shutil.which("pdftoppm") is None:
        falta.append("pdftoppm (Poppler)")
    from academic_core.infrastructure import vision as V
    falta += V.disponibilidad()["falta"]
    if falta:
        if _exigido():
            pytest.fail("faltan: " + "; ".join(falta))
        pytest.skip("reservado 4 NO verificado; faltan: " + "; ".join(falta))
    tmp = tempfile.mkdtemp(prefix="dl11-res4-")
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


def _mayus(texto: str) -> str:
    """Las letras de las variables en mayúscula (notación); «Σm» y «d(» no se tocan."""
    return re.sub(r"(?P<deja>Σ\s*m|\bd(?=\s*\())|[a-z]",
                  lambda m: m.group(0) if m.group("deja") else m.group(0).upper(), texto)


def _leer(caso, pagina):
    """``(lo leído como texto o None, lectura)``; en un esquema, la expresión de su salida."""
    from academic_core.application import digital_lectura_imagen as LI
    _id, pdf, pag, zona, tipo, _forma, _ofs = caso
    png = MIT._recorte(pagina(pdf, pag), zona)
    if tipo == "e":
        lec = LI.leer_expresion(png).lectura
        if lec.expr is None:
            return None, lec
        # una lista de términos «Σm(…) + d(…)» va con sus indiferentes (``funcion``)
        return _mayus(lec.funcion if lec.funcion else to_text(lec.expr)), lec
    if tipo == "k":
        lec = LI.leer_karnaugh(png).lectura
        return (None if lec.tabla is None else _mayus(LI.texto_karnaugh(lec.tabla))), lec
    lec = LI.leer_esquema(png).lectura
    if lec.error is not None or len(lec.expresiones) != 1:
        return None, lec
    return _mayus(to_text(dict(lec.expresiones).popitem()[1])), lec


def _coincide(texto: str, forma: str, oficiales) -> bool:
    if forma != "primos":
        return GT._coincide(texto, forma, oficiales)
    from academic_core.application import digital_lab
    primos = {GT._terminos(parse_expr(p.split("=", 1)[1]), "sop")
              for p in digital_lab.karnaugh(texto, "sop").primos}
    return primos == {GT._terminos(parse_expr(o), "sop") for o in oficiales}


def _marcas(c):
    if ESTADO[c[0]] == "discrepa":
        return [pytest.mark.xfail(strict=True, reason="discrepa (después de ajustar)")]
    return []


@pytest.mark.parametrize("caso", [pytest.param(c, id=c[0]) for c in CASOS
                                  if ESTADO[c[0]] == "sin_soporte"])
def test_sin_soporte_falla_cerrado(caso, pagina):
    texto, lec = _leer(caso, pagina)
    assert texto is None and lec.error is not None


@pytest.mark.parametrize("caso", [pytest.param(c, id=c[0], marks=_marcas(c)) for c in CASOS
                                  if ESTADO[c[0]] != "sin_soporte"])
def test_caso_reservado4(caso, pagina):
    texto, lec = _leer(caso, pagina)
    assert texto is not None, lec.error
    assert _coincide(texto, caso[5], caso[6]), (texto, caso[6])


@pytest.mark.parametrize("caso", [pytest.param(c, id=c[0]) for c in CASOS
                                  if ESTADO[c[0]] == "discrepa"])
def test_las_discrepancias_no_son_silenciosas(caso, pagina):
    texto, lec = _leer(caso, pagina)
    assert texto is not None and lec.revisar, (texto, lec.revisar)


def test_respuestas_oficiales_coherentes():
    """Sin imagen: cada respuesta transcrita es la función del enunciado o de la clave
    (comprobación de la transcripción, no del motor)."""
    from academic_core.application import digital_lab
    enunciado = {
        # mapa resuelto de la clave de Fa12 (filas WX, columnas YZ)
        "gt-fa12-e2-Q2b": "F(W,X,Y,Z) = Σm(2,4,5,6,7,10,12,13,14,15)",
        "tor-ece241-04f-Q3a": "F(X3,X2,X1,X0) = Σm(0,4,7,8,9,12,13,15)",
        # minitérminos con X1 X2 X3 X4 de más a menos peso, leídos del mapa impreso
        "tor-ece241-06f-Q1ii-f": "F(X1,X2,X3,X4) = Σm(0,1,2,5,8,9,10,11,13) + d(6,14)",
        "tor-ece241-06f-Q1ii-g": "F(X1,X2,X3,X4) = Σm(0,4,5,6,8,10,11,12,14) + d(1,2)",
        "ucsd-cse140-18s-A-Q3": "F(A,B,C,D) = Σm(0,1,3,5,7,8,12,14,15) + d(6,10,11)",
        "ucsd-cse140-18s-A-Q4": "F(A,B,C) = Σm(0,2,5) + d(3,6)",
        "ucsd-cse140-18s-A-Q5": "X'*Y ^ X*Y' ^ (X + Y) ^ (X' + Y') ^ Y'",
        "ucsd-cse140-18s-B-Q3": "F(A,B,C,D) = Σm(0,1,2,5,7,9,12,14) + d(4,6,11)",
        "ucsd-cse140-18s-B-Q4": "F(A,B,C) = Σm(1,4,6) + d(3,5)",
        "ucsd-cse140-18s-B-Q5": "(X' + Y) ^ (X + Y') ^ X*Y ^ X'*Y' ^ X'",
    }
    por_id = {c[0]: c for c in CASOS}
    for k, e in enunciado.items():
        for o in por_id[k][6]:
            assert digital_lab.comprobar(e, o).equivalentes, (k, o)
    # los implicantes primos del mapa de Fa12 2a cubren exactamente sus unos
    assert digital_lab.comprobar("F(W,X,Y,Z) = Σm(0,1,4,5,9,10,11,12,13,14,15)",
                                 " + ".join(por_id["gt-fa12-e2-Q2a"][6])).equivalentes
    assert {c[1] for c in CASOS} == set(SHA256)


def test_recuento_reservado4():
    n = len(CASOS)
    assert set(ESTADO) == {c[0] for c in CASOS}
    bien = sum(v == "coincide" for v in ESTADO.values())
    mal = sum(v == "discrepa" for v in ESTADO.values())
    sin = sum(v == "sin_soporte" for v in ESTADO.values())
    print(f"reservado 4: en el alcance {n}; coinciden {bien}; discrepan {mal}; sin soporte {sin}")
    assert (n, bien, mal, sin) == (12, 9, 2, 1)
    assert set(SIN_AJUSTAR) == set(ESTADO) == AJUSTADOS
    assert PRIMERA_PASADA_COINCIDEN == sum(v == "coincide" for v in SIN_AJUSTAR.values()) == 1
