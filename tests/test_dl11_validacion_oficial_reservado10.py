"""DL-11, regla 11 de AGENTS.md: reservado 10, de dos universidades no usadas en los
reservados 1-9 para estos tipos: ETH Zürich (Design of Digital Circuits, exámenes
2017-2021 con soluciones) y UC Berkeley (CS61C, Summer 2026, midterm/final con
soluciones). Una sola pasada sin ajustar por caso se midió con el motor anterior a
los cambios que este reservado motivó (resultados en ``SIN_AJUSTAR``).

Fuentes (no se versionan; huellas en ``SHA256``):
- ETH Zürich, Safari Research Group, página de exámenes de «Design of Digital
  Circuits» (spring2021): examen y soluciones de 2017 (soluciones en la misma página), 2018, 2019,
  2020 y 2021. Se usan el examen de 2018 (p. 10), 2019 (p. 3), 2020 (p. 3) y
  2021 (p. 3), y la tabla cumplimentada de la solución de 2017 (p. 11).
- UC Berkeley, CS61C Summer 2026: midterm y final (enunciado y soluciones) en
  ``cs61c.org``. Se usan el midterm (p. 6: tabla Q3.2) y el final (p. 3:
  circuito Q1).

Qué transcribe la prueba (y nada más): dónde está cada línea/tabla/esquema (PDF,
página y zona a 200 ppp renderizando la página entera con ``pdftoppm -r 200``) y
lo impreso, leído sobre la página renderizada. Las barras de negación se
transcriben por la geometría de la tinta (una barra continua sobre «A·C» es
«(A·C)'», dos barras separadas son «A'·C'»): verificado componente a componente
en ETH 2019/2020, donde una primera transcripción mía los confundía y el lector
tenía razón. Lo que hace el motor (entradas públicas): ``leer_expresion``,
``leer_tabla`` y ``leer_esquema`` de ``application.digital_lectura_imagen``; la
comparación es por función (equivale en todas las combinaciones; tolerancia:
ninguna), como en el reservado 9. En las listas Σ, la función esperada se
construye desplegando la lista impresa (eso es transcribirla, no resolver el
ejercicio, que pedía simplificar).

Examinados y NO incluidos (con motivo, para no esconderlos): Michigan EECS 270
(EEUU, exámenes S23 con respuestas escaneadas): su Σ con subíndice
«A=Σ(W,X,Y,Z)=(1,...)+d(9,14)» se lee «A=Yw,x,y,2=(...)» a 200-400 ppp (la Z del
subíndice se lee «2» y se pierden los paréntesis) y su expresión entre texto,
«!(A+!C)+(A*C)», funde «!(» en un glifo a 300 ppp; Berkeley midterm Q3.1
(expresión en monoespaciada con «!»: el OCR la parte y la lectura falla cerrada
marcada). Quedan para una oleada posterior con mejor OCR del subíndice y de «!».

Resultado de la única pasada sin ajustar (motor anterior a los cambios de esta
oleada, medido en esta máquina): 2 de 11 coinciden (eth20a y berkmq32) y 9 salen
sin soporte (en eth20b/eth21a por el timeout del deadlock de pipes al leer con
Tesseract en Windows, que esta oleada corrige en `vision._tesseract`).
Después, el motor se tocó por los estilos de estas páginas (punto «·» bajo entre
operandos en ETH, formas Σ sin «m» —decimal y binaria—, cabecera de grupo en
tablas y columnas fantasma de separadores dobles, y el deadlock de pipes de
Tesseract en Windows): ver la matriz, sección 3.18.

Lo que esto NO demuestra: que el lector funcione con otras fuentes, fotos o
escritura a mano; valida solo estas líneas, tablas y este esquema, renderizados
así y medidos en esta máquina (Windows, Tesseract 5.4). En CI (Linux) las
lecturas pueden diferir en casos al límite; si una difiere, la prueba falla y
hay que recontar, no ajustar el motor a ciegas.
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

ETH18 = "eth-dc-s18.pdf"
ETH19 = "eth-dc-s19.pdf"
ETH20 = "eth-dc-s20.pdf"
ETH21 = "eth-dc-s21.pdf"
ETH17S = "eth-dc-s17-sol.pdf"
BMID = "SU26_Midterm_Blank.pdf"
BFIN = "SU26_Final_Blank.pdf"
SHA256 = {
    ETH18: "c007f7cd10799ba2b70679a247339755197328682598516a1392a72183d7885d",
    ETH19: "1327a8f31f73e250a1d37568a678a19695a3aa4a48bf0458c957d328b1821a69",
    ETH20: "78e73622f88a74c53676634da20aeb92f901d2747926bdc48726bfc3816d362c",
    ETH21: "f96d373d10df1edc4dda93cd3697a553096aed16d3351edb94a9eb4e521e94af",
    ETH17S: "d77a4c4ab5a76a241c8af971db64de9097be3a5c050c623578954ed6491adbf4",
    BMID: "32303a095f26be11d2f2257db1a44b06fa10f708a0319ed11dd1f6ee2f62b047",
    BFIN: "88e49c5d8063570b32a0a4beaca2f2514a6971993b9e078e4fb5d1038679ad03",
}

#: (id, fichero, página, zona a 200 ppp, lo impreso, función esperada)
#: En las Σ, la función esperada se da como (variables, unos) y se despliega abajo.
EXPRESIONES = [
    ("eth18a", ETH18, 10, (230, 331, 643, 391),
     "F = B + (A + C')·(A' + B' + C')", "B + (A + C')*(A' + B' + C')"),
    ("eth18b", ETH18, 10, (228, 919, 514, 967),
     "F = (A + B·C)' + C'", "(A + B*C)' + C'"),
    ("eth18c", ETH18, 10, (1078, 1403, 1319, 1472),
     "Σ(3, 5, 7, 11, 13, 15)", (("A", "B", "C", "D"), (3, 5, 7, 11, 13, 15))),
    ("eth19a", ETH19, 3, (230, 347, 727, 413),
     "F = (A' + B + C)·(A + B + C')·C + A", "(A' + B + C)*(A + B + C')*C + A"),
    ("eth19b", ETH19, 3, (230, 1252, 539, 1319),
     "F = A' + (B·C + (A·C)')'", "A' + (B*C + (A*C)')'"),
    ("eth20a", ETH20, 3, (660, 330, 992, 397),
     "F = ((A·B)' + C) + A·C", "((A*B)' + C) + A*C"),
    ("eth20b", ETH20, 3, (606, 1161, 1078, 1231),
     "Σ(0000, 0100, 0101, 1000, 1100, 1101)",
     (("A", "B", "C", "D"), (0, 4, 5, 8, 12, 13))),
    ("eth21a", ETH21, 3, (265, 325, 798, 403),
     "Σ(1111, 1110, 1000, 1001, 1011, 1010, 0000)",
     (("A", "B", "C", "D"), (15, 14, 8, 9, 11, 10, 0))),
]

#: (id, fichero, página, zona, cabecera, filas tal como están impresas: entradas+salida)
TABLAS = [
    ("eth17tabla", ETH17S, 11, (529, 409, 1124, 1918), ("A3", "A2", "A1", "A0", "X", "Y"),
     ("000010", "000110", "001010", "001110", "010010", "010111", "011010", "011100",
      "100010", "100110", "101011", "101110", "110010", "110110", "111000", "111100")),
    ("berkmq32", BMID, 6, (578, 924, 1130, 1390), ("A", "B", "C", "Output"),
     ("0001", "0011", "0100", "0111", "1001", "1011", "1100", "1111")),
]

#: (id, fichero, página, zona) — la función esperada está en _ESQUEMA_ESPERADO
ESQUEMAS = [
    ("berkfinQ1", BFIN, 3, (196, 238, 1258, 660)),
]

#: única pasada sin ajustar (motor anterior a los cambios de este reservado)
SIN_AJUSTAR = {
    "eth18a": "sin_soporte",
    "eth18b": "sin_soporte",
    "eth18c": "sin_soporte",
    "eth19a": "sin_soporte",
    "eth19b": "sin_soporte",
    "eth20a": "coincide",
    "eth20b": "sin_soporte",
    "eth21a": "sin_soporte",
    "eth17tabla": "sin_soporte",
    "berkmq32": "coincide",
    "berkfinQ1": "sin_soporte",
}
PRIMERA_PASADA_COINCIDEN = 2
#: después de ajustar el motor con el estilo de estas páginas
ESTADO = {
    "eth18a": "coincide",
    "eth18b": "coincide",
    "eth18c": "coincide",
    "eth19a": "coincide",
    "eth19b": "coincide",
    "eth20a": "coincide",
    "eth20b": "coincide",
    "eth21a": "coincide",
    "eth17tabla": "coincide",
    "berkmq32": "coincide",
    "berkfinQ1": "coincide",          # terminales túnel pentagonales (oleada reservado 10)
}
AJUSTADOS = frozenset(ESTADO)
DISCREPAN = frozenset(k for k, v in ESTADO.items() if v.startswith("discrepa"))


def _exigido() -> bool:
    return "reservado10" in os.environ.get("ACADEMICCORE_EXIGIR_EXTERNOS", "").split(",")


@pytest.fixture(scope="module")
def imagen():
    raiz = os.environ.get("ACADEMICCORE_DL11_RESERVADO10_DIR")
    falta = []
    if not raiz or not os.path.isdir(raiz):
        falta.append("ACADEMICCORE_DL11_RESERVADO10_DIR (los PDF del reservado 10)")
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
        pytest.skip("reservado 10 NO verificado; faltan: " + "; ".join(falta))
    from PIL import Image
    tmp = tempfile.mkdtemp(prefix="dl11-res10-")
    cache: dict = {}

    def leer(caso) -> bytes:
        _id, fichero, pag, caja = caso[:4]
        ruta = os.path.join(raiz, fichero)
        with open(ruta, "rb") as fh:
            assert hashlib.sha256(fh.read()).hexdigest() == SHA256[fichero], ruta
        clave = (fichero, pag)
        if clave not in cache:
            salida = os.path.join(tmp, f"{fichero}-{pag}")
            if not os.path.exists(salida + ".png"):
                subprocess.run(["pdftoppm", "-r", "200", "-f", str(pag), "-l", str(pag),
                                "-png", "-singlefile", ruta, salida],
                               capture_output=True, check=True)
            cache[clave] = Image.open(salida + ".png")
        im = cache[clave].crop(caja)
        b = io.BytesIO()
        im.convert("L").save(b, "PNG")
        return b.getvalue()
    yield leer
    shutil.rmtree(tmp, ignore_errors=True)


def _sop_desde_lista(variables_, unos):
    """La función de la lista impresa, desplegada (transcripción, no solución)."""
    from academic_core.domain.digital.boolean.expr import Not, Var, and_, or_
    terms = []
    for m in unos:
        bits = [(m >> (len(variables_) - 1 - i)) & 1 for i in range(len(variables_))]
        terms.append(and_(*[Var(v) if b else Not(Var(v)) for v, b in zip(variables_, bits)]))
    return or_(*terms)


def _esperada(caso):
    from academic_core.domain.digital.boolean import parse_expr
    esp = caso[5]
    if isinstance(esp, tuple):
        return _sop_desde_lista(esp[0], esp[1])
    return parse_expr(esp)


def _equivale(e_motor, e_esperada) -> bool:
    from academic_core.domain.digital.boolean.expr import evaluate, variables
    vm = {v: v.upper() for v in variables(e_motor)}
    vs = sorted(set(variables(e_esperada)))
    if len(set(vm.values())) != len(vm) or not set(vm.values()) <= set(vs):
        return False
    for bits in itertools.product((0, 1), repeat=len(vs)):
        a = dict(zip(vs, bits))
        if evaluate(e_esperada, a) != evaluate(e_motor, {v: a[vm[v]] for v in variables(e_motor)}):
            return False
    return True


def _resultado_expr(caso, imagen):
    from academic_core.application import digital_lectura_imagen as LI
    lec = LI.leer_expresion(imagen(caso)).lectura
    if lec.error is not None or lec.expr is None:
        return "sin_soporte"
    if _equivale(lec.expr, _esperada(caso)):
        return "coincide"
    return "discrepa" if lec.revisar else "discrepa_silenciosa"


def _resultado_tabla(caso, imagen):
    from academic_core.application import digital_lectura_imagen as LI
    _id, _f, _p, _z, cab, filas = caso
    lec = LI.leer_tabla(imagen(caso)).lectura
    if lec.error is not None or lec.tabla is None:
        return "sin_soporte"
    k = len(filas).bit_length() - 1
    if lec.entradas != cab[:k] or lec.salidas != cab[k:]:
        return "discrepa" if lec.revisar else "discrepa_silenciosa"
    for j in range(len(cab) - k):
        unos = sum(1 << int(f[:k], 2) for f in filas if f[k + j] == "1")
        if lec.tabla.ones[j] != unos or lec.tabla.dont_care[j] != 0:
            return "discrepa" if lec.revisar else "discrepa_silenciosa"
    return "coincide"


def _esquema_esperado():
    from academic_core.domain.digital.boolean.expr import Not, Var, Xor, Nand, and_, or_
    return Xor(Nand(and_(Var("A"), Var("B")), Not(Var("B"))), or_(Var("B"), Var("C")))


def _resultado_esquema(caso, imagen):
    from academic_core.application import digital_lectura_imagen as LI
    lec = LI.leer_esquema(imagen(caso)).lectura
    if lec.error is not None:
        return "sin_soporte"
    exprs = dict(lec.expresiones)
    cand = exprs.get("X") or (next(iter(exprs.values())) if len(exprs) == 1 else None)
    if cand is None:
        return "discrepa" if lec.revisar else "discrepa_silenciosa"
    if _equivale(cand, _esquema_esperado()):
        return "coincide"
    return "discrepa" if lec.revisar else "discrepa_silenciosa"


def _marcas(c):
    if c[0] in DISCREPAN:
        return [pytest.mark.xfail(strict=True, reason="discrepa")]
    return []


@pytest.mark.parametrize("caso", [pytest.param(c, id=c[0], marks=_marcas(c)) for c in EXPRESIONES])
def test_expresion_reservado10(caso, imagen):
    assert _resultado_expr(caso, imagen) == ESTADO[caso[0]]
    assert ESTADO[caso[0]] in ("coincide", "sin_soporte")


@pytest.mark.parametrize("caso", [pytest.param(c, id=c[0], marks=_marcas(c)) for c in TABLAS])
def test_tabla_reservado10(caso, imagen):
    assert _resultado_tabla(caso, imagen) == ESTADO[caso[0]]
    assert ESTADO[caso[0]] in ("coincide", "sin_soporte")


@pytest.mark.parametrize("caso", [pytest.param(c, id=c[0], marks=_marcas(c)) for c in ESQUEMAS])
def test_esquema_reservado10(caso, imagen):
    assert _resultado_esquema(caso, imagen) == ESTADO[caso[0]]
    assert ESTADO[caso[0]] in ("coincide", "sin_soporte")


def test_respuestas_oficiales_coherentes():
    """Sin imagen: la tabla de Berkeley Q3.2 es ¬B + C (respuesta de la solución), y
    las máscaras de ETH17 son las de su tabla cumplimentada transcrita arriba."""
    from academic_core.domain.digital.boolean import parse_expr
    from academic_core.domain.digital.boolean.expr import evaluate

    def unos_de(texto, variables_):
        e = parse_expr(texto)
        n = len(variables_)
        return {m for m in range(1 << n)
                if evaluate(e, {v: (m >> (n - 1 - i)) & 1 for i, v in enumerate(variables_)})}
    assert unos_de("B' + C", ["A", "B", "C"]) == {0, 1, 3, 4, 5, 7}
    filas = TABLAS[0][5]
    assert {int(f[:4], 2) for f in filas if f[4] == "1"} == set(range(16)) - {7, 14, 15}
    assert {int(f[:4], 2) for f in filas if f[5] == "1"} == {5, 10}


def test_recuento_reservado10():
    estados = list(ESTADO.values())
    en_alcance = len(EXPRESIONES) + len(TABLAS) + len(ESQUEMAS)
    coinciden = estados.count("coincide")
    discrepan = sum(1 for v in estados if v.startswith("discrepa"))
    sin_soporte = estados.count("sin_soporte")
    assert set(ESTADO) == {c[0] for c in EXPRESIONES + TABLAS + ESQUEMAS} == set(SIN_AJUSTAR)
    assert (en_alcance, coinciden, discrepan, sin_soporte, 0) == (11, 11, 0, 0, 0)
    assert list(SIN_AJUSTAR.values()).count("coincide") == PRIMERA_PASADA_COINCIDEN
    assert AJUSTADOS == frozenset(ESTADO)