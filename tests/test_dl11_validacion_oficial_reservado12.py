"""DL-11, regla 11 de AGENTS.md: reservado 12, University of Toronto (Canadá): ECE241F
Digital Systems, exámenes finales de 2004 y 2006 con soluciones oficiales en la
misma página del curso (``eecg.utoronto.ca/~jayar``). Una sola pasada sin ajustar
por caso se midió con el motor anterior a los cambios que este reservado motivó
(resultados en ``SIN_AJUSTAR``).

Fuentes (no se versionan; huellas en ``SHA256``): los PDF del curso ECE241 en
``www.eecg.utoronto.ca`` (2004: enunciado y soluciones; 2006: id.). Desde esta
red el servidor solo responde a ``curl`` (el TLS de urllib agota el handshake);
los PDF se guardaron en local al auditarlos. Al no ser descargables de forma
fiable, esta prueba no va en CI: se verifica en local con
``ACADEMICCORE_DL11_RESERVADO12_DIR`` y sin esa variable se salta entera.

Qué transcribe la prueba (y nada más): dónde está cada línea o mapa (PDF,
página y zona a 200 ppp renderizando la página entera con ``pdftoppm -r 200``)
y lo impreso, leído sobre la página renderizada. La función esperada de la Σ y
de las dos expresiones es la impresa (transcripción); la de los mapas, las
posiciones de los unos y las indiferentes tal como están impresas en el mapa
del enunciado, contrastadas con la solución oficial del mismo PDF. Lo que hace
el motor (entradas públicas): ``leer_expresion`` y ``leer_karnaugh`` de
``application.digital_lectura_imagen``; la comparación es por función (equivale
en todas las combinaciones; tolerancia: ninguna), como en el reservado 9.

Casos: la Σ de Q3/2004 («f(x3,x2,x1,x0) = Σ m (0, 4, 7, 8, 9, 12, 13, 15)»); las
dos expresiones de Q6/2004 (productos de seis variables con subíndice, la
segunda con barras de negación sobre cada variable); y tres mapas de Q1/2006:
el de cinco variables de Q1(i) (dos planos 4×4 según X5) y los dos de Q1(ii)
(con «d» de don't-care), con la esquina partida en diagonal «X1X2 / X3X4» y los
códigos 00/01/11/10 fuera de la rejilla.

Resultado de la única pasada sin ajustar (motor anterior a esta oleada, zonas
finales, medido en esta máquina): 0 de 6 coinciden; los 6 salen sin soporte
(la Σ ni se reconocía; las expresiones en itálica tampoco; los mapas, sin
reconocer la esquina diagonal). Después, el motor se tocó por el estilo de
estas páginas: un tercer modo de OCR (psm 6) en ``leer_expresion`` y un intento
de lista de términos sin escalar cuando ningún modo escalado parsea la lista
(el «8» se partía en dos glifos al ampliar): ver la matriz, sección 3.20.
Con eso la Σ lee; quedan sin soporte las dos expresiones en itálica (los
productos con puntos y subíndices no se reconocen en ningún modo), el mapa de
cinco variables y el mapa f de Q1(ii) (los subíndices de «X1X2» quedan pegados
a la diagonal y se leen «XX»). El mapa g de Q1(ii) lee desde que su zona incluye
enteras la diagonal y el código 10 de la última columna.

Lo que esto NO demuestra: que el lector funcione con otras fuentes, fotos o
escritura a mano; valida solo estas líneas y mapas, renderizados así y medidos
en esta máquina (Windows, Tesseract 5.4). En CI (Linux) las lecturas pueden
diferir en casos al límite; si una difiere, la prueba falla y hay que recontar.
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

TOR04 = "241exam04fall.pdf"
TOR04S = "241exam04fall_solutions.pdf"
TOR06 = "241exam06fall.pdf"
TOR06S = "241exam06fall_solutions.pdf"
SHA256 = {
    TOR04: "6f30e92698d921d7154243e2ac11a8e0f5aad90f666f4fb773df5f73e7676565",
    TOR04S: "8171d8e47e1c4346354d774818bf7aa1bef931e7c2fadda0fb94d6fe810ccac8",
    TOR06: "fe1a0371a4837d8f330f1b498b9b4223f5b6ac4f8784f780b28317525fb04c9b",
    TOR06S: "e4515404ef861703894644efc7efa7df9917b3c1208ae9a447c824a6841a90ca",
}

#: (id, fichero, página, zona a 200 ppp, lo impreso, función esperada)
#: En la Σ, (variables, unos) en el orden impreso f(x3,x2,x1,x0).
EXPRESIONES = [
    ("tor04Q3sigma", TOR04, 4, (330, 300, 780, 380),
     "f (x3,x2,x1,x0) = Σ m (0, 4, 7, 8, 9, 12, 13, 15)",
     (("X3", "X2", "X1", "X0"), (0, 4, 7, 8, 9, 12, 13, 15))),
    ("tor04Q6f", TOR04, 7, (180, 275, 480, 340),
     "f = x1·x2·x3·x4·x5·x6", "X1*X2*X3*X4*X5*X6"),
    ("tor04Q6g", TOR04, 7, (180, 325, 480, 395),
     "g = x1'·x2'·x3'·x4'·x5'·x6'", "X1'*X2'*X3'*X4'*X5'*X6'"),
]

#: (id, fichero, página, zona, variables, unos, indiferentes)
#: Mapas: columnas X1X2 (00,01,11,10), filas X3X4 (00,01,11,10); el de Q1(i)
#: lleva además X5 como plano (0 a la izquierda, 1 a la derecha).
MAPAS = [
    ("tor06Q1i", TOR06, 2, (300, 240, 1380, 840), ("X1", "X2", "X3", "X4", "X5"),
     (0, 1, 2, 7, 12, 13, 14, 15, 16, 17, 18, 23, 28, 29, 30), ()),
    ("tor06Q1ii_f", TOR06, 3, (400, 380, 830, 790), ("X1", "X2", "X3", "X4"),
     (0, 1, 2, 5, 8, 9, 10, 11, 13), (6, 14)),
    ("tor06Q1ii_g", TOR06, 3, (850, 300, 1360, 790), ("X1", "X2", "X3", "X4"),
     (0, 4, 5, 6, 8, 10, 11, 12, 14), (1, 2)),
]

#: única pasada sin ajustar (motor anterior a los cambios de este reservado)
SIN_AJUSTAR = {
    "tor04Q3sigma": "sin_soporte",
    "tor04Q6f": "sin_soporte",
    "tor04Q6g": "sin_soporte",
    "tor06Q1i": "sin_soporte",
    "tor06Q1ii_f": "sin_soporte",
    "tor06Q1ii_g": "sin_soporte",
}
PRIMERA_PASADA_COINCIDEN = 0
#: después de ajustar el motor con el estilo de estas páginas
ESTADO = {
    "tor04Q3sigma": "coincide",
    "tor04Q6f": "sin_soporte",      # itálica con subíndices y puntos: ningún modo la lee
    "tor04Q6g": "sin_soporte",      # id., con barras sobre cada variable
    "tor06Q1i": "sin_soporte",      # esquina diagonal «X1X2/X3X4»: no se lee
    "tor06Q1ii_f": "sin_soporte",   # id.
    "tor06Q1ii_g": "coincide",      # con la zona ampliada (la diagonal y el codigo 10 salian cortados)
}
AJUSTADOS = frozenset(ESTADO)
DISCREPAN = frozenset(k for k, v in ESTADO.items() if v.startswith("discrepa"))


def _exigido() -> bool:
    return "reservado12" in os.environ.get("ACADEMICCORE_EXIGIR_EXTERNOS", "").split(",")


@pytest.fixture(scope="module")
def imagen():
    raiz = os.environ.get("ACADEMICCORE_DL11_RESERVADO12_DIR")
    falta = []
    if not raiz or not os.path.isdir(raiz):
        falta.append("ACADEMICCORE_DL11_RESERVADO12_DIR (los PDF del reservado 12)")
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
        pytest.skip("reservado 12 NO verificado; faltan: " + "; ".join(falta))
    from PIL import Image
    tmp = tempfile.mkdtemp(prefix="dl11-res12-")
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


def _equivale(e_motor, e_esperada, indiferentes=()) -> bool:
    from academic_core.domain.digital.boolean.expr import evaluate, variables
    vm = {v: v.upper() for v in variables(e_motor)}
    vs = sorted(set(variables(e_esperada)))
    if len(set(vm.values())) != len(vm) or not set(vm.values()) <= set(vs):
        return False
    for bits in itertools.product((0, 1), repeat=len(vs)):
        a = dict(zip(vs, bits))
        if evaluate(e_esperada, a) != evaluate(e_motor, {v: a[vm[v]] for v in variables(e_motor)}):
            if sum(b << (len(vs) - 1 - i) for i, b in enumerate(bits)) in indiferentes:
                continue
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


def _resultado_mapa(caso, imagen):
    from academic_core.application import digital_lectura_imagen as LI
    _id, _f, _p, _z, variables_, unos, indiferentes = caso
    lec = LI.leer_karnaugh(imagen(caso)).lectura
    if lec.error is not None or lec.tabla is None:
        return "sin_soporte"
    from academic_core.application.digital_lectura_imagen import sop_canonica
    esp = _sop_desde_lista(variables_, unos)
    motor = sop_canonica(lec.tabla, lec.tabla.outputs[0])
    if _equivale(motor, esp, indiferentes):
        return "coincide"
    return "discrepa" if lec.revisar else "discrepa_silenciosa"


def _marcas(c):
    if c[0] in DISCREPAN:
        return [pytest.mark.xfail(strict=True, reason="discrepa")]
    return []


@pytest.mark.parametrize("caso", EXPRESIONES, ids=[c[0] for c in EXPRESIONES])
def test_expresion_reservado12(caso, imagen):
    assert _resultado_expr(caso, imagen) == ESTADO[caso[0]]


@pytest.mark.parametrize("caso", MAPAS, ids=[c[0] for c in MAPAS])
def test_mapa_reservado12(caso, imagen):
    assert _resultado_mapa(caso, imagen) == ESTADO[caso[0]]


def test_conteo_reservado12():
    casos = EXPRESIONES + MAPAS
    en_alcance = len(casos)
    coinciden = sum(1 for c in casos if ESTADO[c[0]] == "coincide")
    discrepan = sum(1 for c in casos if ESTADO[c[0]].startswith("discrepa"))
    sin_soporte = sum(1 for c in casos if ESTADO[c[0]] == "sin_soporte")
    errores = sum(1 for c in casos if ESTADO[c[0]] == "error")
    assert (en_alcance, coinciden, discrepan, sin_soporte, errores) == (6, 2, 0, 4, 0)
    assert all(c[0] in AJUSTADOS for c in casos)
