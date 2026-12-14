"""DL-11, regla 11 de AGENTS.md: reservado 7, casos nuevos de **otros cursos y estilos**;
una sola pasada sin ajustar.

Se buscaron **después** del segundo ajuste del reservado 6 (multiplexor 2:1 de Logisim, arco
trasero de la XOR con el fondo casi recto, círculo de salida con su texto mal leído) y se
pasaron por el motor una vez, el 2026-12-12, sin tocarlo después (resultado en
``docs/labs/DIGITAL_DL11_MATRIX.md`` §3.15). Ninguno de estos ejercicios se había mirado antes.

Fuentes (no se versionan; huellas en ``SHA256``), tres cursos con su solución publicada:
- University of Bristol, COMSM1302 *Overview of Computer Architecture*, hoja de laboratorio 1
  con soluciones (``uob-week1-solutions.pdf``): curso que no estaba en ningún reservado, con
  la notación ``∧ ∨ ¬`` (ninguna medida la tenía). Página 1: seis expresiones del enunciado
  (en negro) con su simplificación oficial (la última línea en rojo); página 3: seis
  expresiones con su forma oficial solo con NAND (la última línea en rojo) y el mapa de 5
  variables partido en dos (``A = 0`` y ``A = 1``) con su SOP oficial
  ``(¬A ∧ D) ∨ (C ∧ ¬D ∧ ¬E) ∨ (B ∧ ¬C ∧ D)``; página 4: el mismo mapa de 5 variables en una
  sola rejilla de 4 × 8 (columnas ``ABC`` en orden reflejado), con la misma SOP;
- Louisiana State University, EE 2720 (Koppel), deberes 3 de 2011 con su solución
  (``lsu-2011-hw03_sol.pdf``): el curso del reservado 5, pero **otro documento** (allí solo el
  examen parcial 2): nueve diagramas de la solución, cada uno el de la expresión del enunciado
  (1a, 1b con una entrada constante ``1``, 2a con las puertas sobrantes en rojo dentro de un
  recuadro de puntos, 3a, 3c y 4a-4d: solo AND/OR/NOT, solo NAND, solo NAND de 2 entradas y
  solo NOR, con burbujas en las entradas);
- KTH IE1204 (el curso del reservado 6, **otras convocatorias**: 2021-10-27 y 2022-01-17,
  ``kth-ie1204-2021-10-27.pdf`` y ``kth-ie1204b-2022-01-17.pdf``) con otro estilo de dibujo
  (no Logisim: puertas con nombres ``x1``-``x4`` y sin pines): el esquema de NOR (2021) o NAND
  (2022) del problema 17 con su SOP oficial; el problema 6, un MUX 4:1 con constantes o
  expresiones en las entradas de datos y su respuesta, y el mapa del problema 6 (tabla con
  ``CD 00`` en dos líneas por celda) con su SOP y POS oficiales.

Excluido, con motivo: el MUX de 8 entradas de LSU (deberes 5: pide numerar entradas, no una
función), las «propositional logic» de Bristol (frases, no imágenes de expresiones) y el
problema 7 de KTH (pide dibujar un MUX).

Notación: la lectura, la comparación y el fallo cerrado son los del reservado 4
(``R4._leer``, ``R4._coincide``): la SOP o POS oficial tiene que estar entre las mínimas que
da el motor con lo leído; una expresión o un esquema tiene que dar una expresión equivalente.
Necesita los 4 PDF en ``ACADEMICCORE_DL11_RESERVADO7_DIR``, Tesseract, OpenCV y ``pdftoppm``;
sin ellos se salta, salvo que ``ACADEMICCORE_EXIGIR_EXTERNOS`` incluya ``reservado7``.
Tolerancia: ninguna.

Resultado de la única pasada sin ajustar (``SIN_AJUSTAR``): 5 coinciden, 9 discrepan (3 de
ellas **sin marcar**: la notación ``∧ ∨ ¬`` se leía como letras «A», «V»), 16 fallan cerradas
y 1 **excepción** (``IndexError`` en la visión de esquemas, KTH 2021-10-27 P17). Después, a
petición del usuario, el motor se **ajustó con estos casos** (``ESTADO``: 27 coinciden, 1
discrepa, 3 sin soporte): «∨ ∧ ¬» por su forma (lectura siempre marcada), un hueco redondo
cortado por el borde de la imagen ya no rompe, y la salida sin nombre (la única puerta con un
cable suelto a la derecha; se avisa). Desde entonces cuentan como ajustados (``AJUSTADOS``) y
no hay ninguna medida sin ajustar posterior.

Lo que esto NO demuestra: 31 casos de tres cursos son una muestra pequeña, ya usada para
ajustar; dos de los tres
cursos ya estaban (otros documentos y, en KTH, otro estilo de dibujo); miden solo estos
recortes, renderizados a 150 ppp. Ninguno es una captura de Logisim: los pines de Logisim
siguen vistos solo en el reservado 6.
"""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import tempfile

import pytest
import test_dl11_validacion_oficial_reservado4 as R4

UOB = "uob-week1-solutions.pdf"
LSU = "lsu-2011-hw03_sol.pdf"
K21 = "kth-ie1204-2021-10-27.pdf"
K22 = "kth-ie1204b-2022-01-17.pdf"
SHA256 = {
    UOB: "ddb4c91cd7094f798375894803bcf21661db6c1530c915292996b5653410e65d",
    LSU: "aa5c292527fa2f404160229da1a438cd7dd824468cc0653535e5c8fcf9866bd0",
    K21: "eeda25a8275b084d0c8e5f5747543e03420df6dfb3d6de1569cdd1aa08f211e9",
    K22: "6d94dec185fa6b5b29cf205488195729ee28cee2e07e4e73eda8cc2c719122bd",
}
NAND_XOR4 = "((A*(A*B)')'*(B*(A*B)')')'"
LSU_P4 = "(A*B + A*C)*(A*B*C)'"
UOB_5V = ["A'*D + C*D'*E' + B*C'*D"]

#: (id, pdf, página, recuadro a 150 ppp, tipo, forma, respuestas oficiales)
CASOS = [
    ("uob-comsm1302-l1-c1", UOB, 1, (170, 848, 413, 878), "e", "eq", ["(A + B)*C"]),
    ("uob-comsm1302-l1-c2", UOB, 1, (170, 948, 344, 978), "e", "eq", ["A'*(B*C)"]),
    ("uob-comsm1302-l1-c3", UOB, 1, (170, 1023, 426, 1053), "e", "eq", ["A + C"]),
    ("uob-comsm1302-l1-c4", UOB, 1, (170, 1122, 383, 1152), "e", "eq", ["A*(B + C')"]),
    ("uob-comsm1302-l1-c5", UOB, 1, (170, 1222, 355, 1251), "e", "eq", ["A + B*C"]),
    ("uob-comsm1302-l1-c6", UOB, 1, (170, 1347, 383, 1377), "e", "eq", ["A*B + C'"]),
    ("uob-comsm1302-l1-not", UOB, 3, (170, 366, 220, 391), "e", "eq", ["(A*A)'"]),
    ("uob-comsm1302-l1-and", UOB, 3, (170, 442, 246, 466), "e", "eq", ["((A*B)')'"]),
    ("uob-comsm1302-l1-or", UOB, 3, (170, 517, 246, 541), "e", "eq", ["(A'*B')'"]),
    ("uob-comsm1302-l1-nor", UOB, 3, (170, 615, 275, 645), "e", "eq", ["((A'*B')')'"]),
    ("uob-comsm1302-l1-xor5", UOB, 3, (170, 715, 383, 745), "e", "eq",
     ["((A'*B)'*(A*B')')'"]),
    ("uob-comsm1302-l1-xor4", UOB, 3, (170, 814, 383, 844), "e", "eq", [NAND_XOR4]),
    ("uob-comsm1302-l1-k5-partido", UOB, 3, (210, 1070, 960, 1320), "k", "sop", UOB_5V),
    ("uob-comsm1302-l1-k5-4x8", UOB, 4, (400, 140, 855, 390), "k", "sop", UOB_5V),
    ("lsu-ee2720-11-hw3-1a", LSU, 1, (420, 505, 860, 735), "s", "eq", ["X*Y + X*Y*Z' + Y*W*X"]),
    ("lsu-ee2720-11-hw3-1b", LSU, 1, (430, 955, 860, 1080), "s", "eq", ["X*Y*(1 + Z' + W)"]),
    ("lsu-ee2720-11-hw3-2a", LSU, 2, (320, 345, 935, 650), "s", "eq",
     ["X*(A + B) + (A + B)'*(C + E) + (C + E)*X"]),
    ("lsu-ee2720-11-hw3-3a", LSU, 3, (420, 345, 880, 670), "s", "eq",
     ["(A + B + C)*(A + B + E)*(A + B + F)"]),
    ("lsu-ee2720-11-hw3-3c", LSU, 3, (470, 870, 810, 1035), "s", "eq", ["A + B + C*E*F"]),
    ("lsu-ee2720-11-hw3-4a", LSU, 4, (440, 335, 860, 555), "s", "eq", [LSU_P4]),
    ("lsu-ee2720-11-hw3-4b", LSU, 4, (440, 710, 860, 885), "s", "eq", [LSU_P4]),
    ("lsu-ee2720-11-hw3-4c", LSU, 4, (440, 975, 860, 1160), "s", "eq", [LSU_P4]),
    ("lsu-ee2720-11-hw3-4d", LSU, 4, (440, 1255, 860, 1430), "s", "eq", [LSU_P4]),
    ("kth-ie1204-2021-10-27-P17", K21, 15, (110, 605, 1040, 815), "s", "eq",
     ["X1*X2*X3' + X1*X4 + X2'*X3'*X4"]),
    ("kth-ie1204-2021-10-27-P6-mux", K21, 8, (665, 430, 1130, 770), "s", "eq", ["B'*D' + A*D"]),
    ("kth-ie1204-2021-10-27-P6-sop", K21, 8, (95, 320, 580, 770), "k", "sop", ["B'*D' + A*D"]),
    ("kth-ie1204-2021-10-27-P6-pos", K21, 8, (95, 320, 580, 770), "k", "pos",
     ["(B' + D)*(A + D')"]),
    ("kth-ie1204-2022-01-17-P17", K22, 15, (110, 605, 1040, 850), "s", "eq",
     ["X1*X2' + X1*X3' + X2*X4 + X3'*X4"]),
    ("kth-ie1204-2022-01-17-P6-mux", K22, 8, (620, 430, 1130, 770), "s", "eq", ["B'*C' + C*D"]),
    ("kth-ie1204-2022-01-17-P6-sop", K22, 8, (95, 320, 580, 770), "k", "sop", ["B'*C' + C*D"]),
    ("kth-ie1204-2022-01-17-P6-pos", K22, 8, (95, 320, 580, 770), "k", "pos",
     ["(B' + C)*(C' + D)"]),
]

#: resolución de render por caso (el resto, a 150 ppp): las burbujas de entrada de
#: 4b/4c/4d no se distinguen a 150 ppp; a 300 ppp se leen (oleada §3.26)
RESOLUCION = {"lsu-ee2720-11-hw3-4b": 300, "lsu-ee2720-11-hw3-4c": 300, "lsu-ee2720-11-hw3-4d": 300}

#: única pasada sin ajustar (2026-12-12): lo que dio cada caso y, si falló, por qué
SIN_AJUSTAR = {
    "uob-comsm1302-l1-c1": "discrepa",             # «AAAABCCCV»: ∧ y ∨ leídos como letras
    "uob-comsm1302-l1-c2": "discrepa",             # «AV → ABC»
    "uob-comsm1302-l1-c3": "discrepa",
    "uob-comsm1302-l1-c4": "sin_soporte",          # carácter no reconocido «>»
    "uob-comsm1302-l1-c5": "discrepa_silenciosa",  # «AAABCVV», sin marcar
    "uob-comsm1302-l1-c6": "discrepa",
    "uob-comsm1302-l1-not": "discrepa_silenciosa",  # «AA», sin marcar
    "uob-comsm1302-l1-and": "coincide",            # «AAB» (= AB por casualidad)
    "uob-comsm1302-l1-or": "discrepa_silenciosa",  # «ABV», sin marcar
    "uob-comsm1302-l1-nor": "discrepa",
    "uob-comsm1302-l1-xor5": "discrepa",
    "uob-comsm1302-l1-xor4": "sin_soporte",        # carácter no reconocido «-»
    "uob-comsm1302-l1-k5-partido": "sin_soporte",  # «hay códigos solo en parte de las filas…»
    "uob-comsm1302-l1-k5-4x8": "sin_soporte",      # ídem
    "lsu-ee2720-11-hw3-1a": "sin_soporte",         # «no hay ningún terminal de salida…»
    "lsu-ee2720-11-hw3-1b": "sin_soporte",         # «la entrada 1 de G3 no está conectada…»
    "lsu-ee2720-11-hw3-2a": "sin_soporte",         # sin terminal de salida
    "lsu-ee2720-11-hw3-3a": "sin_soporte",         # «una red tiene 3 salidas…»
    "lsu-ee2720-11-hw3-3c": "sin_soporte",         # sin terminal de salida
    "lsu-ee2720-11-hw3-4a": "sin_soporte",         # sin terminal de salida
    "lsu-ee2720-11-hw3-4b": "sin_soporte",         # «G6 (NAND) tiene 1 entradas conectadas»
    "lsu-ee2720-11-hw3-4c": "sin_soporte",         # «G4 (NAND) tiene 1 entradas conectadas»
    "lsu-ee2720-11-hw3-4d": "sin_soporte",         # trazo de 1 px
    "kth-ie1204-2021-10-27-P17": "excepcion",      # IndexError en ``_redondos``
    "kth-ie1204-2021-10-27-P6-mux": "sin_soporte",  # «no se ha encontrado ninguna puerta…»
    "kth-ie1204-2021-10-27-P6-sop": "coincide",
    "kth-ie1204-2021-10-27-P6-pos": "coincide",
    "kth-ie1204-2022-01-17-P17": "sin_soporte",    # sin terminal de salida
    "kth-ie1204-2022-01-17-P6-mux": "sin_soporte",  # ídem P6 de 2021
    "kth-ie1204-2022-01-17-P6-sop": "coincide",
    "kth-ie1204-2022-01-17-P6-pos": "coincide",
}
PRIMERA_PASADA_COINCIDEN = 5
#: después de ajustar con estos casos
ESTADO = {k: "coincide" for k in SIN_AJUSTAR}
ESTADO.update({
    "uob-comsm1302-l1-k5-partido": "sin_soporte",  # 5 variables en dos mapas (A = 0 y A = 1)
    "uob-comsm1302-l1-k5-4x8": "sin_soporte",      # rejilla de 4 × 8 con códigos de 3 bits
    # 1b, 3a, 4b, 4c y el mux KTH21 leen desde la oleada §3.26 (constantes, zona de 3a
    # ampliada para que entre la AND del borde, entradas empatadas, mux sin «MUX»)
    "lsu-ee2720-11-hw3-4d": "discrepa",            # lee, pero el dibujo no equivale a la oficial: una burbuja de entrada de la AND final da el factor ABC en vez de (ABC)'
    "kth-ie1204-2022-01-17-P6-mux": "sin_soporte",  # MUX 4:1 con expresiones en las entradas
})
#: casos usados para ajustar: ya no son evidencia independiente
AJUSTADOS = frozenset(ESTADO)
DISCREPAN = frozenset(k for k, v in ESTADO.items() if v.startswith("discrepa"))


def _exigido() -> bool:
    return "reservado7" in os.environ.get("ACADEMICCORE_EXIGIR_EXTERNOS", "").split(",")


@pytest.fixture(scope="module")
def pagina():
    raiz = os.environ.get("ACADEMICCORE_DL11_RESERVADO7_DIR")
    falta = []
    if not raiz or not os.path.isdir(raiz):
        falta.append("ACADEMICCORE_DL11_RESERVADO7_DIR (los 4 PDF del reservado 7)")
    if shutil.which("pdftoppm") is None:
        falta.append("pdftoppm (Poppler)")
    from academic_core.infrastructure import vision as V
    falta += V.disponibilidad()["falta"]
    if falta:
        if _exigido():
            pytest.fail("faltan: " + "; ".join(falta))
        pytest.skip("reservado 7 NO verificado; faltan: " + "; ".join(falta))
    tmp = tempfile.mkdtemp(prefix="dl11-res7-")
    cache: dict = {}

    def leer(pdf: str, pag: int, ppp: int = 150) -> bytes:
        if (pdf, pag, ppp) not in cache:
            ruta = os.path.join(raiz, pdf)
            with open(ruta, "rb") as fh:
                assert hashlib.sha256(fh.read()).hexdigest() == SHA256[pdf], ruta
            salida = os.path.join(tmp, f"{pdf}-{pag}-{ppp}")
            subprocess.run(["pdftoppm", "-r", str(ppp), "-f", str(pag), "-l", str(pag), "-png",
                            "-singlefile", ruta, salida], capture_output=True, check=True)
            with open(salida + ".png", "rb") as fh:
                cache[(pdf, pag, ppp)] = fh.read()
        return cache[(pdf, pag, ppp)]
    yield leer
    shutil.rmtree(tmp, ignore_errors=True)


def _leer7(caso, pagina):
    if caso[0] not in RESOLUCION:
        return R4._leer(caso, pagina)
    import test_dl11_validacion_oficial as MIT
    from academic_core.application import digital_lectura_imagen as LI
    from academic_core.domain.digital.boolean import to_text
    _id, pdf, pag, zona, _tipo, _forma, _ofs = caso
    esc = RESOLUCION[caso[0]] // 150
    png = MIT._recorte(pagina(pdf, pag, RESOLUCION[caso[0]]), tuple(v * esc for v in zona))
    lec = LI.leer_esquema(png).lectura
    if lec.error is not None or len(lec.expresiones) != 1:
        return None, lec
    return R4._mayus(to_text(dict(lec.expresiones).popitem()[1])), lec


def _marcas(c):
    if c[0] in DISCREPAN:
        return [pytest.mark.xfail(strict=True, reason="discrepa (única pasada, sin ajustar)")]
    return []


@pytest.mark.parametrize("caso", [pytest.param(c, id=c[0]) for c in CASOS
                                  if ESTADO.get(c[0]) == "sin_soporte"])
def test_sin_soporte_falla_cerrado(caso, pagina):
    texto, lec = _leer7(caso, pagina)
    assert texto is None and lec.error is not None


@pytest.mark.parametrize("caso", [pytest.param(c, id=c[0], marks=_marcas(c)) for c in CASOS
                                  if ESTADO.get(c[0]) != "sin_soporte"])
def test_caso_reservado7(caso, pagina):
    texto, lec = _leer7(caso, pagina)
    assert texto is not None, lec.error
    assert R4._coincide(texto, caso[5], caso[6]), (texto, caso[6])


def _silenciosa(c):
    if ESTADO[c[0]] == "discrepa_silenciosa":
        # defecto medido: una lectura equivocada que sale **sin marcar**; queda a la vista
        return [pytest.mark.xfail(strict=True, reason="error silencioso medido (única pasada)")]
    return []


@pytest.mark.parametrize("caso", [pytest.param(c, id=c[0], marks=_silenciosa(c)) for c in CASOS
                                  if c[0] in DISCREPAN])
def test_las_discrepancias_no_son_silenciosas(caso, pagina):
    texto, lec = _leer7(caso, pagina)
    assert texto is not None and lec.revisar, (texto, lec.revisar)


def _mapa_5_partido() -> str:
    """Las celdas transcritas de los dos mapas de la página 3 (filas BC y columnas DE en orden
    Gray; el de la izquierda, ``A = 0``)."""
    gray = ("00", "01", "11", "10")
    celdas = {0: ("0011", "1011", "1011", "0011"), 1: ("0000", "1000", "1000", "0011")}
    unos = [int(f"{a}{bc}{de}", 2) for a, filas in celdas.items()
            for bc, fila in zip(gray, filas) for de, v in zip(gray, fila) if v == "1"]
    return f"F(A,B,C,D,E) = Σm({', '.join(map(str, sorted(unos)))})"


def _mapa_5_4x8() -> str:
    """Las celdas transcritas del mapa de la página 4 (filas DE en Gray, columnas ABC en el
    orden de la figura)."""
    columnas = ("000", "001", "011", "010", "110", "111", "101", "100")
    filas = {"00": "01100110", "01": "00000000", "11": "11111000", "10": "11111000"}
    unos = [int(f"{abc}{de}", 2) for de, fila in filas.items()
            for abc, v in zip(columnas, fila) if v == "1"]
    return f"F(A,B,C,D,E) = Σm({', '.join(map(str, sorted(unos)))})"


def test_respuestas_oficiales_coherentes():
    """Sin imagen: cada respuesta transcrita es la función del enunciado (comprobación de la
    transcripción, no del motor). Expresiones: la línea en negro del enunciado; esquemas: la
    expresión del enunciado (LSU) o la que deduce la propia solución (KTH); mapas: las celdas."""
    from academic_core.application import digital_lab
    enunciado = {
        "uob-comsm1302-l1-c1": "((A*C) + (B*C))*C",
        "uob-comsm1302-l1-c2": "(A + (B*C)')'",
        "uob-comsm1302-l1-c3": "((A + B)*(A + B')) + C",
        "uob-comsm1302-l1-c4": "(A*B) + (C + A')'",
        "uob-comsm1302-l1-c5": "A + (B*(C + A))",
        "uob-comsm1302-l1-c6": "((A*B*C)'*C)'",
        "uob-comsm1302-l1-not": "A'",
        "uob-comsm1302-l1-and": "A*B",
        "uob-comsm1302-l1-or": "A + B",
        "uob-comsm1302-l1-nor": "(A + B)'",
        "uob-comsm1302-l1-xor5": "(A'*B) + (A*B')",
        "uob-comsm1302-l1-xor4": "(A + B)*(A' + B')",
        "uob-comsm1302-l1-k5-partido": _mapa_5_partido(),
        "uob-comsm1302-l1-k5-4x8": _mapa_5_4x8(),
        "lsu-ee2720-11-hw3-1a": "X*Y + X*Y*Z' + Y*W*X",
        "lsu-ee2720-11-hw3-1b": "X*Y",
        "lsu-ee2720-11-hw3-2a": "X*(A + B) + (C + E)*(A + B)'",
        "lsu-ee2720-11-hw3-3a": "A + B + C*E*F",
        "lsu-ee2720-11-hw3-3c": "(A + B + C)*(A + B + E)*(A + B + F)",
        "lsu-ee2720-11-hw3-4a": "A*(B + C)*(B' + C')",
        "lsu-ee2720-11-hw3-4b": "A*(B + C)*(B' + C')",
        "lsu-ee2720-11-hw3-4c": "A*(B + C)*(B' + C')",
        "lsu-ee2720-11-hw3-4d": "A*(B + C)*(B' + C')",
        # NOR (2021) y NAND (2022): G1 = (x2 x3), G2 = (x1 G1), G3 = (G1 x3), G4 = (G3 x4),
        # y = (G2 G4), leídos de la figura
        "kth-ie1204-2021-10-27-P17": "((X1 + (X2 + X3)')' + (((X2 + X3)' + X3)' + X4)')'",
        "kth-ie1204-2022-01-17-P17": "((X1*(X2*X3)')'*((((X2*X3)'*X3)')*X4)')'",
        # MUX 4:1, entrada 00 arriba y selección A B: D', 0, 1, D (2021); C' + D, C·D,
        # (C·D')', (C' + D')' (2022)
        "kth-ie1204-2021-10-27-P6-mux": "A'*B'*D' + A*B' + A*B*D",
        "kth-ie1204-2022-01-17-P6-mux":
            "A'*B'*(C' + D) + A'*B*C*D + A*B'*(C*D')' + A*B*(C' + D')'",
        "kth-ie1204-2021-10-27-P6-sop": "F(A,B,C,D) = Σm(0, 2, 13, 15, 8, 9, 11, 10)",
        "kth-ie1204-2021-10-27-P6-pos": "F(A,B,C,D) = Σm(0, 2, 13, 15, 8, 9, 11, 10)",
        "kth-ie1204-2022-01-17-P6-sop": "F(A,B,C,D) = Σm(0, 1, 3, 7, 15, 8, 9, 11)",
        "kth-ie1204-2022-01-17-P6-pos": "F(A,B,C,D) = Σm(0, 1, 3, 7, 15, 8, 9, 11)",
    }
    assert set(enunciado) == {c[0] for c in CASOS}
    for c in CASOS:
        for o in c[6]:
            assert digital_lab.comprobar(enunciado[c[0]], o).equivalentes, (c[0], o)
    assert {c[1] for c in CASOS} <= set(SHA256)


def test_recuento_reservado7():
    n = len(CASOS)
    assert set(ESTADO) == set(SIN_AJUSTAR) == {c[0] for c in CASOS} == AJUSTADOS
    bien = sum(v == "coincide" for v in ESTADO.values())
    mal = sum(v.startswith("discrepa") for v in ESTADO.values())
    callada = sum(v == "discrepa_silenciosa" for v in ESTADO.values())
    sin = sum(v == "sin_soporte" for v in ESTADO.values())
    print(f"reservado 7: en el alcance {n}; coinciden {bien}; discrepan {mal} ({callada} sin "
          f"marcar); sin soporte {sin}")
    assert (n, bien, mal, callada, sin) == (31, 27, 1, 0, 3)
    primera = list(SIN_AJUSTAR.values())
    assert (primera.count("coincide"), sum(v.startswith("discrepa") for v in primera),
            primera.count("discrepa_silenciosa"), primera.count("sin_soporte"),
            primera.count("excepcion")) == (5, 9, 3, 16, 1)
    assert PRIMERA_PASADA_COINCIDEN == primera.count("coincide")
