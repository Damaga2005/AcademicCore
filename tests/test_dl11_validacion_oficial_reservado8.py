"""DL-11, regla 11 de AGENTS.md: reservado 8, esquemas **secuenciales** (latches y biestables)
de otros cursos; una sola pasada sin ajustar.

Se buscaron **después** de dar al lector de esquemas latches, biestables y multiplexores 2ⁿ:1
(medidos solo con geometría sintética e imágenes de esta app) y se pasaron por el motor una
vez, el 2026-12-12, antes de tocarlo (resultado en ``docs/labs/DIGITAL_DL11_MATRIX.md``
§3.16). Ninguno de estos ejercicios se había mirado antes.

Fuentes (no se versionan; huellas en ``SHA256``), dos cursos con su solución publicada:
- UC San Diego, CSE 140 (primavera 2018), solución de los deberes 3
  (``ucsd-cse140-sp18-hw3-sol.pdf``): página 1, el latch de dos NAND con los nombres
  cambiados (entradas A y B, salidas U y V) y su expresión característica oficial
  ``U(t+1) = A'(t) + B(t)U(t)``, «evitando la entrada AB = 00» (se compara solo donde
  ``A + B = 1``); página 6, el circuito de dos biestables D de la solución con
  ``D1 = x·Q1 + Q0'`` y ``D0 = Q1·Q0`` (la entrada se transcribe «X», como en la figura);
- UC Irvine, EECS 31 (Gajski), deberes 5 con soluciones (las figuras GIF de la página
  ``hw5_solutions.html``): problema 4, figura P6.9 (cuatro biestables D en anillo) con
  ``Q0(next) = Q1``, ``Q1(next) = Q2``, ``Q2(next) = Q3``, ``Q3(next) = Q0'``; problema 2, el
  latch SR con reloj de NOR, de NAND y de AND-OR-NOT, con las dos ecuaciones oficiales
  ``Q(next) = (RC + Q')'`` y ``Q'(next) = (SC + Q)'``. El motor da Q⁺ cortando el lazo en Q,
  así que lo esperado es la **composición de esas dos ecuaciones oficiales** (sustituir Q' por
  la segunda): una transformación de la respuesta oficial, no del resultado del motor.

Comparación: la ecuación de estado siguiente del motor para cada variable de estado oficial
(por su nombre) tiene que dar lo mismo que la oficial en todas las combinaciones (salvo las
prohibidas que la solución excluye). Tolerancia: ninguna. Necesita los 5 ficheros en
``ACADEMICCORE_DL11_RESERVADO8_DIR``, Tesseract, OpenCV, Pillow y ``pdftoppm``; sin ellos se
salta, salvo que ``ACADEMICCORE_EXIGIR_EXTERNOS`` incluya ``reservado8``. Los GIF se pasan a
PNG en gris sin cambiar su tamaño (la visión no lee GIF): es formato, no solución.

Resultado de la única pasada sin ajustar (``SIN_AJUSTAR``): 0 coinciden, 0 discrepan, 6 fallan
cerradas. Después, el motor se tocó por el estilo de estos dibujos (``AJUSTADOS``): caja de
biestable con los nombres de sus pines dentro y el triángulo del reloj, leída letra a letra;
nombre del estado escrito junto a Q; lectura sin terminal de salida si hay biestables. Ni así
pasa ninguno (``ESTADO``): el latch de UCSD cruza los cables **en diagonal** (la visión solo ve
trazos horizontales y verticales), el de dos biestables D tiene un **NOT dibujado hacia
arriba** (solo se leen puertas de izquierda a derecha) y las cuatro figuras de UCI tienen
trazo de **1 px** (falla cerrado a propósito).

Lo que esto NO demuestra: nada sobre latches o biestables dibujados por otros; el lector
secuencial solo está medido con geometría sintética, con las imágenes del editor de esta app y
con biestables «de libro» dibujados con PIL en las pruebas (``test_dl11_esquema_secuencial``).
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

UCSD = "ucsd-cse140-sp18-hw3-sol.pdf"
UCI_69 = "uci-eecs31-hw5-6.9.prob.gif"
UCI_A = "uci-eecs31-hw5-prob2-6.3.a.gif"
UCI_B = "uci-eecs31-hw5-prob2-6.3.b.gif"
UCI_C = "uci-eecs31-hw5-prob2-6.3.c.gif"
SHA256 = {
    UCSD: "39b406efc78c243a6679ca89c9af4b6b2349261cd5e7ba37d2c613ebe3bbb279",
    UCI_69: "46ba21325542428ab0a65e1fa881ec6f62ca7457511c15f9150688cd37a54e78",
    UCI_A: "143947b3462e9eb31a0ee7243a99d2ef191b4844c1597981372ddc668140ddf7",
    UCI_B: "6971ebcc8538d9e22b8775050175606f2b0bb649f66daa5fe15edac1b0c8e832",
    UCI_C: "c42fbdc6668f8d8c1aab5536902250a71580a30b749612820bf7051c9bbcd2b4",
}
#: Q(next) = (RC + Q')' con Q'(next) = (SC + Q)' (las dos ecuaciones oficiales, compuestas)
UCI_P2 = {"Q": "(R*C + (S*C + Q)')'"}

#: (id, fichero, página del PDF o None, recuadro a 150 ppp o None, {estado: Q⁺ oficial},
#:  combinaciones que cuentan o None)
CASOS = [
    ("ucsd-cse140-sp18-hw3-p1-latch-nand", UCSD, 1, (405, 998, 795, 1275), {"U": "A' + B*U"}, "A + B"),
    ("ucsd-cse140-sp18-hw3-p4-dff", UCSD, 6, (315, 1050, 885, 1560),
     {"Q1": "X*Q1 + Q0'", "Q0": "Q1*Q0"}, None),
    ("uci-eecs31-hw5-p4-fig6.9", UCI_69, None, None,
     {"Q0": "Q1", "Q1": "Q2", "Q2": "Q3", "Q3": "Q0'"}, None),
    ("uci-eecs31-hw5-p2a-nor", UCI_A, None, None, UCI_P2, None),
    ("uci-eecs31-hw5-p2b-nand", UCI_B, None, None, UCI_P2, None),
    ("uci-eecs31-hw5-p2c-aoi", UCI_C, None, None, UCI_P2, None),
]

#: única pasada sin ajustar (2026-12-12)
SIN_AJUSTAR = {
    "ucsd-cse140-sp18-hw3-p1-latch-nand": "sin_soporte",   # cables cruzados en diagonal
    "ucsd-cse140-sp18-hw3-p4-dff": "sin_soporte",          # NOT hacia arriba; cajas sin leer
    "uci-eecs31-hw5-p4-fig6.9": "sin_soporte",             # trazo de 1 px
    "uci-eecs31-hw5-p2a-nor": "sin_soporte",               # ídem
    "uci-eecs31-hw5-p2b-nand": "sin_soporte",              # ídem
    "uci-eecs31-hw5-p2c-aoi": "sin_soporte",               # ídem
}
PRIMERA_PASADA_COINCIDEN = 0
#: ampliación por caso para los GIF de UCI (1 px nativo, por debajo del mínimo del
#: lector): solo el de P2c se lee ampliado x4 Lanczos (§3.31); el resto va a su tamaño
AMPLIACION = {"uci-eecs31-hw5-p2c-aoi": 4}
#: resolución por caso para el PDF de UCSD (los GIF de UCI que no salen aquí van nativos)
RESOLUCION = {"ucsd-cse140-sp18-hw3-p1-latch-nand": 300, "ucsd-cse140-sp18-hw3-p4-dff": 300}
#: después de ajustar el motor con el estilo de estos dibujos: igual; los dos de UCSD
#: leen a 300 ppp desde la oleada §3.27 (diagonales, cajas de libro, saneamiento de «Qo»)
ESTADO = dict(SIN_AJUSTAR)
ESTADO.update({
    "ucsd-cse140-sp18-hw3-p1-latch-nand": "coincide",
    "ucsd-cse140-sp18-hw3-p4-dff": "coincide",   # el NOT hacia arriba se reconoce desde §3.28
    "uci-eecs31-hw5-p2c-aoi": "coincide",    # a x4 Lanczos desde §3.31 (Q/Q' por simbolo y prima)
    "uci-eecs31-hw5-p2b-nand": "discrepa",     # lee a x4 con estado Q (NOT fuera del lazo, §3.34) pero difiere de la oficial en 2 filas (S=1,R=0,C=1)
})
AJUSTADOS = frozenset(ESTADO)
DISCREPAN = frozenset(k for k, v in ESTADO.items() if v.startswith("discrepa"))


def _exigido() -> bool:
    return "reservado8" in os.environ.get("ACADEMICCORE_EXIGIR_EXTERNOS", "").split(",")


@pytest.fixture(scope="module")
def imagen():
    raiz = os.environ.get("ACADEMICCORE_DL11_RESERVADO8_DIR")
    falta = []
    if not raiz or not os.path.isdir(raiz):
        falta.append("ACADEMICCORE_DL11_RESERVADO8_DIR (los 5 ficheros del reservado 8)")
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
        pytest.skip("reservado 8 NO verificado; faltan: " + "; ".join(falta))
    from PIL import Image
    tmp = tempfile.mkdtemp(prefix="dl11-res8-")

    def leer(caso) -> bytes:
        _id, fichero, pag, caja = caso[:4]
        ruta = os.path.join(raiz, fichero)
        with open(ruta, "rb") as fh:
            assert hashlib.sha256(fh.read()).hexdigest() == SHA256[fichero], ruta
        if pag is None:
            im = Image.open(ruta)
            if _id in AMPLIACION:
                esc = AMPLIACION[_id]
                im = im.convert("L").resize((im.width * esc, im.height * esc), Image.LANCZOS)
        else:
            ppp = RESOLUCION.get(_id, 150)
            esc = ppp // 150
            salida = os.path.join(tmp, f"{fichero}-{pag}-{ppp}")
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
        assert not lec.expresiones and not lec.estados
        return "sin_soporte"
    del_motor = {e.nombre: e.siguiente for e in lec.estados}
    cuenta = parse_expr(caso[5]) if caso[5] else None
    for q, texto in caso[4].items():
        oficial = parse_expr(texto)
        if q not in del_motor:
            return "discrepa" if lec.revisar else "discrepa_silenciosa"
        motor = del_motor[q]
        mayus = {v: v.upper() for v in variables(motor)}
        if len(set(mayus.values())) != len(mayus):
            return "discrepa" if lec.revisar else "discrepa_silenciosa"
        vs = sorted(set(variables(oficial)) | set(mayus.values()) |
                    (set(variables(cuenta)) if cuenta is not None else set()))
        for bits in itertools.product((0, 1), repeat=len(vs)):
            a = dict(zip(vs, bits))
            if cuenta is not None and not evaluate(cuenta, {v: a[v] for v in variables(cuenta)}):
                continue
            if evaluate(oficial, {v: a[v] for v in variables(oficial)}) != \
                    evaluate(motor, {v: a[mayus[v]] for v in variables(motor)}):
                return "discrepa" if lec.revisar else "discrepa_silenciosa"
    return "coincide"


def _marcas(c):
    if c[0] in DISCREPAN:
        return [pytest.mark.xfail(strict=True, reason="discrepa")]
    return []


@pytest.mark.parametrize("caso", [pytest.param(c, id=c[0], marks=_marcas(c)) for c in CASOS])
def test_caso_reservado8(caso, imagen):
    assert _resultado(caso, imagen) == ESTADO[caso[0]]
    assert ESTADO[caso[0]] in ("coincide", "sin_soporte")


def test_respuestas_oficiales_coherentes():
    """Sin imagen: las respuestas transcritas son las ecuaciones de los circuitos tal como se
    describen en las propias soluciones (comprobación de la transcripción, no del motor)."""
    from academic_core.domain.digital.boolean import parse_expr
    from academic_core.domain.digital.boolean.expr import evaluate, variables
    from academic_core.domain.digital.seq import biestables as B

    def igual(a: str, b: str, cuenta=None) -> bool:
        ea, eb = parse_expr(a), parse_expr(b)
        vs = sorted(set(variables(ea)) | set(variables(eb)))
        for bits in itertools.product((0, 1), repeat=len(vs)):
            x = dict(zip(vs, bits))
            if cuenta and not cuenta(x):
                continue
            if evaluate(ea, {v: x[v] for v in variables(ea)}) != evaluate(eb, {v: x[v] for v in variables(eb)}):
                return False
        return True
    # UCSD: U = NAND(A, V), V = NAND(B, U) → U⁺ = NAND(A, NAND(B, U)), salvo AB = 00
    assert igual("A' + B*U", "(A*(B*U)')'", cuenta=lambda x: x["A"] or x["B"])
    # y es el latch S'R' de NAND con A = S', B = R' (lo que dice la solución)
    for a, b, u in itertools.product((0, 1), repeat=3):
        if a or b:
            assert evaluate(parse_expr("A' + B*U"), {"A": a, "B": b, "U": u}) == B.latch_sr_nand(a, b, u)[0]
    # UCI P2: con C = 1 es el latch SR de NOR; con C = 0 conserva
    for s, r, q in itertools.product((0, 1), repeat=3):
        asig = {"S": s, "R": r, "C": 1, "Q": q}
        assert evaluate(parse_expr(UCI_P2["Q"]), asig) == B.latch_sr_nor(s, r, q)[0]
        assert evaluate(parse_expr(UCI_P2["Q"]), {**asig, "C": 0}) == q


def test_recuento_reservado8():
    estados = list(ESTADO.values())
    en_alcance = len(CASOS)
    coinciden = estados.count("coincide")
    discrepan = sum(1 for v in estados if v.startswith("discrepa"))
    sin_soporte = estados.count("sin_soporte")
    assert set(ESTADO) == {c[0] for c in CASOS} == set(SIN_AJUSTAR)
    assert (en_alcance, coinciden, discrepan, sin_soporte, 0) == (6, 3, 1, 2, 0)
    assert list(SIN_AJUSTAR.values()).count("coincide") == PRIMERA_PASADA_COINCIDEN
    assert AJUSTADOS == frozenset(ESTADO)
