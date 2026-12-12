"""DL-11, regla 11 de AGENTS.md: reservado 5, casos nuevos; primera pasada sin ajustar y
después **ajustados**.

Se buscaron **después** de ajustar el lector con el reservado 4
(``test_dl11_validacion_oficial_reservado4.py``) y se pasaron por el motor una vez, el
2026-12-12, sin tocarlo después (resultado en ``docs/labs/DIGITAL_DL11_MATRIX.md`` §3.13).
Dos universidades que no estaban en ningún reservado; ninguno se había mirado antes.

Fuentes (no se versionan; huellas en ``SHA256``):
- King Fahd University of Petroleum and Minerals, COE 202, Term 191 (otoño de 2019), Major
  Exam 1, clave (``COE202_Exam1_191_KEY.pdf``: el enunciado va en negro y la solución en
  rojo; los recuadros solo cogen el enunciado): 2a) esquema de puertas → SOP mínima
  ``A' + B' + C``; 2c) tres expresiones → mínima en SOP (``A' + C'``, ``A + B'``, ``B'C'``);
  3c) ``G(x,y,z) = x'y + xz + yz`` → ``Σ(2,3,5,7)``; 4a) ``f = Σm(…) + Σd(…)`` → el mapa
  (la misma función con sus indiferentes); 4b) mapa ``ab``/``cd`` con indiferentes →
  implicantes primos ``ab, ac, ad, bd', cd'``, las 2 SOP mínimas y la POS mínima;
- Louisiana State University, EE 2720, Midterm 2 de 2011 (enunciado ``mt2.pdf``, solución
  ``mt2_sol.pdf``): problema 1, ``(a + bc + b'c')(abc')'`` en forma canónica de minitérminos
  (la solución da el mapa: ``Σm(0,3,4,5,7)``); problema 2, mapa ``xy``/``zw`` **sin** los
  números de filas y columnas (el apartado a pide escribirlos; la solución usa el orden Gray
  habitual): implicantes primos ``yw', x'yz', x'z'w, xy'w, y'z'w`` y SOP mínima
  ``yw' + xy'w + x'z'w``.

Excluido, con motivo: KFUPM 2b (pide el **complemento**: el motor no tiene esa pregunta como
entrada) y 3d (operaciones entre dos funciones); LSU 3–6 (decodificadores, multiplexores:
piden un circuito MSI).

Notación: las respuestas en minúscula se transcriben en mayúscula y lo leído se compara con
sus letras en mayúscula (``R4._mayus``). La lectura, la comparación y el fallo cerrado son
los del reservado 4 (``R4._leer``, ``R4._coincide``). Necesita los 3 PDF en
``ACADEMICCORE_DL11_RESERVADO5_DIR``, Tesseract, OpenCV y ``pdftoppm``; sin ellos se salta,
salvo que ``ACADEMICCORE_EXIGIR_EXTERNOS`` incluya ``reservado5``. Tolerancia: ninguna.

Resultado de la única pasada: 2 coinciden, 3 discrepan (**una sin marcar**: «c» cursiva de
LaTeX leída «E» en LSU P1; es el primer error silencioso medido en un ejercicio oficial) y 7
fallan cerradas (``SIN_AJUSTAR``). Después, a petición del usuario («Siguen»), el motor se
**ajustó con estos casos** (``ESTADO``: 8 coinciden, 2 discrepan marcadas, 2 sin soporte; el
error silencioso de LSU P1 sigue equivocado pero ya sale marcado): desde entonces cuentan como
ajustados (``AJUSTADOS``); la medida sin ajustar siguiente es la del reservado 6.

Lo que esto NO demuestra: 12 casos de dos cursos no son una muestra representativa; miden
solo estos recortes, renderizados a 150 ppp.
"""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import tempfile

import pytest
import test_dl11_validacion_oficial_reservado4 as R4

SHA256 = {
    "COE202_Exam1_191_KEY.pdf": "d2b4cfc0443fd611c9efd6df38254f720e489088936ea994314b4d5020273d22",
    "mt2.pdf": "ea6cfb13caa43ecfa322ba0d393c7a2c825f169502acc6770b5ecac7e1f1b51c",
    "mt2_sol.pdf": "e52fc0b77c44af2ea163cc28e28e9a3b8ed01322cac28044e1d9884407dbea7c",
}
KF = "COE202_Exam1_191_KEY.pdf"
MAPA_G = (410, 675, 770, 935)
MAPA_LSU = (485, 200, 790, 525)

#: (id, pdf, página, recuadro a 150 ppp, tipo, forma, respuestas oficiales)
CASOS = [
    ("kfupm-coe202-191-Q2a", KF, 4, (340, 255, 1005, 485), "s", "sop", ["A' + B' + C"]),
    ("kfupm-coe202-191-Q2c-i", KF, 4, (355, 1222, 720, 1258), "e", "sop", ["A' + C'"]),
    ("kfupm-coe202-191-Q2c-ii", KF, 5, (335, 200, 705, 236), "e", "sop", ["A + B'"]),
    ("kfupm-coe202-191-Q2c-iii", KF, 5, (335, 715, 860, 752), "e", "sop", ["B'*C'"]),
    ("kfupm-coe202-191-Q3c", KF, 6, (365, 774, 608, 810), "e", "eq",
     ["F(X,Y,Z) = Σm(2, 3, 5, 7)"]),
    ("kfupm-coe202-191-Q4a", KF, 8, (455, 163, 1029, 195), "e", "eq",
     ["F(A,B,C,D) = Σm(0, 2, 4, 6, 7, 10, 11, 12) + d(1, 8, 13)"]),
    ("kfupm-coe202-191-Q4b-i", KF, 8, MAPA_G, "k", "primos",
     ["A*B", "A*C", "A*D", "B*D'", "C*D'"]),
    ("kfupm-coe202-191-Q4b-iii", KF, 8, MAPA_G, "k", "sop",
     ["A*D + B*D' + A*C", "A*D + B*D' + C*D'"]),
    ("kfupm-coe202-191-Q4b-iv", KF, 8, MAPA_G, "k", "pos", ["(A + D')*(B + C + D)"]),
    ("lsu-ee2720-11-mt2-P1", "mt2.pdf", 2, (525, 212, 745, 255), "e", "eq",
     ["F(A,B,C) = Σm(0, 3, 4, 5, 7)"]),
    ("lsu-ee2720-11-mt2-P2b", "mt2.pdf", 3, MAPA_LSU, "k", "primos",
     ["Y*W'", "X'*Y*Z'", "X'*Z'*W", "X*Y'*W", "Y'*Z'*W"]),
    ("lsu-ee2720-11-mt2-P2e", "mt2.pdf", 3, MAPA_LSU, "k", "sop", ["Y*W' + X*Y'*W + X'*Z'*W"]),
]

#: primera (y única) pasada sin ajustar, 2026-12-12; lo que dijo el motor, en el comentario
SIN_AJUSTAR = {
    "kfupm-coe202-191-Q2a": "sin_soporte",        # «el trazo es muy fino (1 px)…»
    "kfupm-coe202-191-Q2c-i": "coincide",         # (A + C)' + (A' + C')·(A + C)
    "kfupm-coe202-191-Q2c-ii": "coincide",        # A'B' + AB'C' + AB + B'C
    "kfupm-coe202-191-Q2c-iii": "discrepa",       # (A' + B + C)·(A + C)·…: primas perdidas; marcado
    "kfupm-coe202-191-Q3c": "discrepa",           # X'XY + XZ + YZ (cursiva); marcado
    "kfupm-coe202-191-Q4a": "sin_soporte",        # ««2» no es válido…» (Σm dentro de una frase)
    "kfupm-coe202-191-Q4b-i": "sin_soporte",      # «no se ve la rejilla del mapa…»
    "kfupm-coe202-191-Q4b-iii": "sin_soporte",    # ídem
    "kfupm-coe202-191-Q4b-iv": "sin_soporte",     # ídem
    "lsu-ee2720-11-mt2-P1": "discrepa_silenciosa",  # (ABC')'·(A + B'C' + BE): «c» → «E», SIN marcar
    "lsu-ee2720-11-mt2-P2b": "sin_soporte",       # «no se ven los rótulos del mapa…» (sin números)
    "lsu-ee2720-11-mt2-P2e": "sin_soporte",       # ídem
}
PRIMERA_PASADA_COINCIDEN = 2
#: estado actual, **después de ajustar el motor con estos casos** (2026-12-12): variable
#: suelta parecida a otra (marca), primas «′» por su forma, letra repetida sobre la misma
#: tinta, emparejamiento por coincidencia, rejilla con rótulos combinados, nombres fuera de
#: la esquina y mapas sin números (orden Gray habitual supuesto, marcado)
ESTADO = {
    "kfupm-coe202-191-Q2a": "sin_soporte",        # cables en rojo y trazo de 1 px
    "kfupm-coe202-191-Q2c-i": "coincide",
    "kfupm-coe202-191-Q2c-ii": "coincide",
    "kfupm-coe202-191-Q2c-iii": "coincide",       # primas por su forma (marcado)
    "kfupm-coe202-191-Q3c": "discrepa",           # «x′y» → «XY»: la prima pegada a la «y»; marcado
    "kfupm-coe202-191-Q4a": "sin_soporte",        # «∑d(1,» leído «Yd,»: el «(1» se pierde
    "kfupm-coe202-191-Q4b-i": "coincide",         # rótulos combinados y nombres fuera (marcado)
    "kfupm-coe202-191-Q4b-iii": "coincide",
    "kfupm-coe202-191-Q4b-iv": "coincide",
    "lsu-ee2720-11-mt2-P1": "discrepa",           # sigue «e» por «c», pero **ahora marcado**
    "lsu-ee2720-11-mt2-P2b": "coincide",          # orden Gray habitual supuesto (marcado)
    "lsu-ee2720-11-mt2-P2e": "coincide",
}
#: casos usados para ajustar: ya no son evidencia independiente
AJUSTADOS = frozenset(ESTADO)
DISCREPAN = frozenset(k for k, v in ESTADO.items() if v.startswith("discrepa"))


def _exigido() -> bool:
    return "reservado5" in os.environ.get("ACADEMICCORE_EXIGIR_EXTERNOS", "").split(",")


@pytest.fixture(scope="module")
def pagina():
    raiz = os.environ.get("ACADEMICCORE_DL11_RESERVADO5_DIR")
    falta = []
    if not raiz or not os.path.isdir(raiz):
        falta.append("ACADEMICCORE_DL11_RESERVADO5_DIR (los 3 PDF del reservado 5)")
    if shutil.which("pdftoppm") is None:
        falta.append("pdftoppm (Poppler)")
    from academic_core.infrastructure import vision as V
    falta += V.disponibilidad()["falta"]
    if falta:
        if _exigido():
            pytest.fail("faltan: " + "; ".join(falta))
        pytest.skip("reservado 5 NO verificado; faltan: " + "; ".join(falta))
    tmp = tempfile.mkdtemp(prefix="dl11-res5-")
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


def _marcas(c):
    if c[0] in DISCREPAN:
        return [pytest.mark.xfail(strict=True, reason="discrepa (después de ajustar)")]
    return []


@pytest.mark.parametrize("caso", [pytest.param(c, id=c[0]) for c in CASOS
                                  if ESTADO.get(c[0]) == "sin_soporte"])
def test_sin_soporte_falla_cerrado(caso, pagina):
    texto, lec = R4._leer(caso, pagina)
    assert texto is None and lec.error is not None


@pytest.mark.parametrize("caso", [pytest.param(c, id=c[0], marks=_marcas(c)) for c in CASOS
                                  if ESTADO.get(c[0]) != "sin_soporte"])
def test_caso_reservado5(caso, pagina):
    texto, lec = R4._leer(caso, pagina)
    assert texto is not None, lec.error
    assert R4._coincide(texto, caso[5], caso[6]), (texto, caso[6])


def _silenciosa(c):
    if ESTADO[c[0]] == "discrepa_silenciosa":
        # defecto medido: una lectura equivocada que sale **sin marcar**; queda a la vista
        # como xfail estricto (si un día sale marcada, la prueba falla y se cambia a mano)
        return [pytest.mark.xfail(strict=True, reason="error silencioso medido (primera pasada)")]
    return []


@pytest.mark.parametrize("caso", [pytest.param(c, id=c[0], marks=_silenciosa(c)) for c in CASOS
                                  if c[0] in DISCREPAN])
def test_las_discrepancias_no_son_silenciosas(caso, pagina):
    texto, lec = R4._leer(caso, pagina)
    assert texto is not None and lec.revisar, (texto, lec.revisar)


def test_respuestas_oficiales_coherentes():
    """Sin imagen: cada respuesta transcrita es la función del enunciado (comprobación de la
    transcripción, no del motor)."""
    from academic_core.application import digital_lab
    enunciado = {
        # 2a: el esquema como está dibujado (NAND como AND + NOT): [(AB)' + AC']' + (AB)'
        "kfupm-coe202-191-Q2a": "((A*B)' + A*C')' + (A*B)'",
        "kfupm-coe202-191-Q2c-i": "(A + C)' + (A + C)*(A' + C')",
        "kfupm-coe202-191-Q2c-ii": "A'*B' + B'*C + A*B'*C' + A*B",
        "kfupm-coe202-191-Q2c-iii": "(A' + B' + C')*(A + C')*(B + C')*(B' + C)",
        "kfupm-coe202-191-Q3c": "X'*Y + X*Z + Y*Z",
        "kfupm-coe202-191-Q4a": "F(A,B,C,D) = Σm(0,2,4,6,7,10,11,12) + d(1,8,13)",
        # mapa g impreso: filas ab, columnas cd, en orden Gray
        "kfupm-coe202-191-Q4b-iii": "F(A,B,C,D) = Σm(4,6,13,14,9,11,10) + d(2,12,15)",
        "lsu-ee2720-11-mt2-P1": "(A + B*C + B'*C')*(A*B*C')'",
        # mapa sin números, con el orden Gray de la solución (filas xy, columnas zw)
        "lsu-ee2720-11-mt2-P2e": "F(X,Y,Z,W) = Σm(1,4,5,6,12,14,9,11)",
    }
    por_id = {c[0]: c for c in CASOS}
    for k, e in enunciado.items():
        for o in por_id[k][6]:
            assert digital_lab.comprobar(e, o).equivalentes, (k, o)
    assert {c[1] for c in CASOS} <= set(SHA256)


def test_recuento_reservado5():
    n = len(CASOS)
    assert set(ESTADO) == {c[0] for c in CASOS}
    bien = sum(v == "coincide" for v in ESTADO.values())
    mal = sum(v.startswith("discrepa") for v in ESTADO.values())
    callada = sum(v == "discrepa_silenciosa" for v in ESTADO.values())
    sin = sum(v == "sin_soporte" for v in ESTADO.values())
    print(f"reservado 5: en el alcance {n}; coinciden {bien}; discrepan {mal} ({callada} sin "
          f"marcar); sin soporte {sin}")
    assert (n, bien, mal, callada, sin) == (12, 8, 2, 0, 2)
    assert set(SIN_AJUSTAR) == set(ESTADO) == AJUSTADOS
    primera = list(SIN_AJUSTAR.values())
    assert (primera.count("coincide"), sum(v.startswith("discrepa") for v in primera),
            primera.count("discrepa_silenciosa"), primera.count("sin_soporte")) == (2, 3, 1, 7)
    assert PRIMERA_PASADA_COINCIDEN == primera.count("coincide")
