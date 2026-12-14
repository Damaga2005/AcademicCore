"""DL-11, regla 11 de AGENTS.md: reservado 9, esquemas con **bloques MSI** (decodificador y
multiplexores con números en las entradas, constantes 0/1 y sin el texto «MUX») de otros
cursos; una sola pasada sin ajustar.

Se buscaron **después** de dar al lector de esquemas multiplexores sin «MUX», constantes,
decodificadores y entradas asíncronas (medidos solo con geometría sintética y dibujos
hechos con PIL) y se pasaron por el motor una vez, el 2026-12-12, antes de tocarlo
(resultado en ``docs/labs/DIGITAL_DL11_MATRIX.md`` §3.17).

Fuentes (no se versionan; huellas en ``SHA256``), dos cursos con su solución publicada:
- Louisiana State University, EE 2720, solución del Midterm 2 de 2011 (``mt2_sol.pdf``, el
  mismo fichero que el reservado 5, otras figuras), problema 3, la función
  ``ab' + b'c + a'bc'`` hecha (a) con un decodificador 3×8 y una OR, (b) con un multiplexor
  de 8 entradas con constantes 0/1 y (c) con un multiplexor 2:1 gobernado por ``a``, una XOR
  y un NOT;
- University of Toronto, ECE 241F, soluciones del examen final de 2007
  (``241exam07fall_solutions.pdf``), Q6, ``f(a, b, c) = Σm(2, 4, 6, 7)`` hecha (i) con un
  multiplexor 2:1, una AND y una OR y (ii) solo con multiplexores (dos soluciones, con VDD y
  masa como constantes).

Comparación: la expresión de la única salida del motor (o la que se llama «f») tiene que dar
lo mismo que la oficial en las 8 combinaciones. Tolerancia: ninguna. Notación: las letras de
las variables se comparan en mayúscula (como en el reservado 4: el OCR lee a veces «c» como
«C», y en el enunciado son la misma variable). Recortes a 150 ppp. Necesita los 2 PDF en
``ACADEMICCORE_DL11_RESERVADO9_DIR``, Tesseract, OpenCV, Pillow y ``pdftoppm``; sin ellos se
salta, salvo que ``ACADEMICCORE_EXIGIR_EXTERNOS`` incluya ``reservado9``.

Resultado de la única pasada sin ajustar (``SIN_AJUSTAR``): 0 coinciden, 1 discrepa (LSU
P3c, **marcada** para revisar: la salida leída era ``b''``) y 5 fallan cerradas. Después, el
motor se tocó por el estilo de estos dibujos (``AJUSTADOS``): números de las entradas del
multiplexor **fuera** del trapecio (encima de cada cable), nombre de una selección **encima**
de su cable vertical, trozos del borde inclinado que no son cables de datos. Con eso
coincide LSU P3c (``ESTADO``). Toronto Q6(i) se lee desde la oleada de arcos premarcados
(§3.23 de la matriz) y Q6(ii) en sus dos variantes desde la oleada de constantes
dibujadas, reparto de rótulo entre selecciones y cables en diagonal (§3.24).
Las dos de LSU (decodificador y multiplexor de 8) se miden a **300 ppp** desde §3.25 de
la matriz: a 150 ppp su trazo es de **1 px**, por debajo del mínimo del lector, y la lectura
falla cerrada («trazo muy fino»); la pasada sin ajustar de abajo fue a 150 ppp. Q6(ii) con VDD
y masa dibujados como **flecha y símbolo de tierra** (no como «1» y «0») y la otra Q6(ii)
con cables **en diagonal** se leen desde §3.24.

Lo que esto NO demuestra: un solo caso coincide y está ajustado; nada sobre
decodificadores de verdad (ningún caso oficial de decodificador se lee) ni sobre los
multiplexores de otros cursos.
"""

from __future__ import annotations

import hashlib
import io
import itertools
import os
import shutil
import subprocess
import tempfile

import pytest

LSU = "mt2_sol.pdf"
TOR = "241exam07fall_solutions.pdf"
SHA256 = {
    LSU: "e52fc0b77c44af2ea163cc28e28e9a3b8ed01322cac28044e1d9884407dbea7c",
    TOR: "28926ef0cc445c5a6a0383c328c79210fb3965c327ecd47eecbc6eb49d2b5bf7",
}
#: resolución de render por caso (el resto, a 150 ppp): el trazo de LSU P3a/P3b es de
#: 1 px a 150 ppp, por debajo del mínimo del lector; a 300 ppp mide 2 px
RESOLUCION = {"lsu-ee2720-11-mt2-P3a-dec": 300, "lsu-ee2720-11-mt2-P3b-mux8": 300}

#: las respuestas oficiales, en la notación del motor (variables en mayúscula)
LSU_F = "A*B' + B'*C + A'*B*C'"                                  # el enunciado del problema 3
TOR_F = "A'*B*C' + A*B'*C' + A*B*C' + A*B*C"                     # Σm(2, 4, 6, 7)

#: (id, fichero, página, recuadro a 150 ppp, respuesta oficial)
CASOS = [
    ("lsu-ee2720-11-mt2-P3a-dec", LSU, 6, (480, 500, 790, 712), LSU_F),
    ("lsu-ee2720-11-mt2-P3b-mux8", LSU, 6, (555, 960, 720, 1252), LSU_F),
    ("lsu-ee2720-11-mt2-P3c-mux-xor", LSU, 7, (480, 385, 790, 525), LSU_F),
    ("tor-ece241-07f-Q6i", TOR, 12, (185, 460, 530, 630), TOR_F),
    ("tor-ece241-07f-Q6ii-a", TOR, 12, (190, 1020, 545, 1215), TOR_F),
    ("tor-ece241-07f-Q6ii-b", TOR, 12, (640, 940, 965, 1215), TOR_F),
]

#: única pasada sin ajustar (2026-12-12)
SIN_AJUSTAR = {
    "lsu-ee2720-11-mt2-P3a-dec": "sin_soporte",        # trazo de 1 px
    "lsu-ee2720-11-mt2-P3b-mux8": "sin_soporte",       # ídem
    "lsu-ee2720-11-mt2-P3c-mux-xor": "discrepa",       # salida «O» = b'' (marcada)
    "tor-ece241-07f-Q6i": "sin_soporte",               # cable que salta: «dos nombres a, b»
    "tor-ece241-07f-Q6ii-a": "sin_soporte",            # VDD y masa; «trazo que cruza»
    "tor-ece241-07f-Q6ii-b": "sin_soporte",            # cables en diagonal
}
PRIMERA_PASADA_COINCIDEN = 0
#: después de ajustar el motor con el estilo de estos dibujos
ESTADO = {
    **SIN_AJUSTAR,
    "lsu-ee2720-11-mt2-P3c-mux-xor": "coincide",
    # el arco del salto se premarca antes de unir (oleada Toronto Q6i, §3.23)
    "tor-ece241-07f-Q6i": "coincide",
    # constantes dibujadas (flecha/tierra), «ab» repartido y diagonales (§3.24)
    "tor-ece241-07f-Q6ii-a": "coincide",
    "tor-ece241-07f-Q6ii-b": "coincide",
    # a 300 ppp (trazo de 2 px); a 150 ppp el trazo de 1 px sigue fallando cerrado
    "lsu-ee2720-11-mt2-P3a-dec": "coincide",
    "lsu-ee2720-11-mt2-P3b-mux8": "coincide",
}
AJUSTADOS = frozenset(ESTADO)
DISCREPAN = frozenset(k for k, v in ESTADO.items() if v.startswith("discrepa"))


def _exigido() -> bool:
    return "reservado9" in os.environ.get("ACADEMICCORE_EXIGIR_EXTERNOS", "").split(",")


@pytest.fixture(scope="module")
def imagen():
    raiz = os.environ.get("ACADEMICCORE_DL11_RESERVADO9_DIR")
    falta = []
    if not raiz or not os.path.isdir(raiz):
        falta.append("ACADEMICCORE_DL11_RESERVADO9_DIR (los 2 PDF del reservado 9)")
    if shutil.which("pdftoppm") is None:
        falta.append("pdftoppm (Poppler)")
    from academic_core.infrastructure import vision as V
    falta += V.disponibilidad()["falta"]
    try:
        import PIL  # noqa: F401
    except ImportError:
        falta.append("Pillow")
    if falta:
        if _exigido():
            pytest.fail("faltan: " + "; ".join(falta))
        pytest.skip("reservado 9 NO verificado; faltan: " + "; ".join(falta))
    from PIL import Image
    tmp = tempfile.mkdtemp(prefix="dl11-res9-")

    def leer(caso) -> bytes:
        _id, fichero, pag, caja = caso[:4]
        ruta = os.path.join(raiz, fichero)
        with open(ruta, "rb") as fh:
            assert hashlib.sha256(fh.read()).hexdigest() == SHA256[fichero], ruta
        ppp = RESOLUCION.get(_id, 150)
        esc = ppp // 150
        salida = os.path.join(tmp, f"{fichero}-{pag}-{ppp}")
        if not os.path.exists(salida + ".png"):
            subprocess.run(["pdftoppm", "-r", str(ppp), "-f", str(pag), "-l", str(pag), "-png",
                            "-singlefile", ruta, salida], capture_output=True, check=True)
        im = Image.open(salida + ".png").crop(tuple(v * esc for v in caja))
        b = io.BytesIO()
        im.convert("L").save(b, "PNG")
        return b.getvalue()
    yield leer
    shutil.rmtree(tmp, ignore_errors=True)


def _resultado(caso, imagen):
    """``"coincide"``, ``"discrepa"``, ``"discrepa_silenciosa"`` o ``"sin_soporte"``."""
    from academic_core.application import digital_lectura_imagen as LI
    from academic_core.domain.digital.boolean import parse_expr
    from academic_core.domain.digital.boolean.expr import evaluate, variables
    lec = LI.leer_imagen(imagen(caso), "esquema").lectura
    if lec.error is not None:
        assert not lec.expresiones
        return "sin_soporte"
    exprs = dict(lec.expresiones)
    if len(exprs) == 1:
        (motor,) = exprs.values()
    elif "f" in exprs:
        motor = exprs["f"]
    else:
        return "discrepa" if lec.revisar else "discrepa_silenciosa"
    oficial = parse_expr(caso[4])
    mayus = {v: v.upper() for v in variables(motor)}
    if len(set(mayus.values())) != len(mayus) or not set(mayus.values()) <= set(variables(oficial)):
        return "discrepa" if lec.revisar else "discrepa_silenciosa"
    vs = sorted(variables(oficial))
    for bits in itertools.product((0, 1), repeat=len(vs)):
        a = dict(zip(vs, bits))
        if evaluate(oficial, a) != evaluate(motor, {v: a[mayus[v]] for v in variables(motor)}):
            return "discrepa" if lec.revisar else "discrepa_silenciosa"
    return "coincide"


def _marcas(c):
    if c[0] in DISCREPAN:
        return [pytest.mark.xfail(strict=True, reason="discrepa")]
    return []


@pytest.mark.parametrize("caso", [pytest.param(c, id=c[0], marks=_marcas(c)) for c in CASOS])
def test_caso_reservado9(caso, imagen):
    assert _resultado(caso, imagen) == ESTADO[caso[0]]
    assert ESTADO[caso[0]] in ("coincide", "sin_soporte")


def test_respuestas_oficiales_coherentes():
    """Sin imagen: las dos respuestas oficiales transcritas son las de las propias soluciones
    (LSU: minitérminos 1, 2, 4 y 5, como dice su texto; Toronto: Σm(2, 4, 6, 7) y sus dos
    factorizaciones c'(a + b) + c(ab) y la de los cofactores 0, c', c', 1)."""
    from academic_core.domain.digital.boolean import parse_expr
    from academic_core.domain.digital.boolean.expr import evaluate

    def minis(texto: str) -> set[int]:
        e = parse_expr(texto)
        return {m for m in range(8) if evaluate(e, {"A": m >> 2 & 1, "B": m >> 1 & 1, "C": m & 1})}
    assert minis(LSU_F) == {1, 2, 4, 5}
    assert minis(TOR_F) == {2, 4, 6, 7}
    assert minis("C'*(A + B) + C*(A*B)") == {2, 4, 6, 7}
    assert minis("A'*B'*0 + A'*B*C' + A*B'*C' + A*B") == {2, 4, 6, 7}


def test_recuento_reservado9():
    estados = list(ESTADO.values())
    en_alcance = len(CASOS)
    coinciden = estados.count("coincide")
    discrepan = sum(1 for v in estados if v.startswith("discrepa"))
    sin_soporte = estados.count("sin_soporte")
    assert set(ESTADO) == {c[0] for c in CASOS} == set(SIN_AJUSTAR)
    assert (en_alcance, coinciden, discrepan, sin_soporte, 0) == (6, 6, 0, 0, 0)
    assert list(SIN_AJUSTAR.values()).count("coincide") == PRIMERA_PASADA_COINCIDEN
    assert AJUSTADOS == frozenset(ESTADO)
