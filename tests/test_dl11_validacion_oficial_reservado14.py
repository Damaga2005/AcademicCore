"""DL-11, regla 11 de AGENTS.md: reservado 14, esquemas **secuenciales** impresos con
cajas de biestable etiquetadas (D/SET/Q/CLR/Q-bar) y salidas con nombre; una sola pasada
sin ajustar y despues el ajuste del motor con estos casos.

Fuente (no se versiona; huellas en SHA256): University of Toronto, ECE241F, examen final
de otono de 2005 (241exam05fall.pdf) y su solucion (241exam05fall_solutions.pdf),
problema 3 (pagina 6 del cuadernillo; pagina 3 del PDF, en dos columnas): un anillo de
cuatro biestables D con salidas a, b, c y d (la d es Q-bar del cuarto). La solucion
oficial es el diagrama de tiempos con los FF inicialmente a cero: a sube en el primer
flanco, b en el segundo, c en el tercero y d baja en el cuarto. Transcripcion del
esperado: los estados son las Q de las cajas (a, b, c y la Q interior del cuarto, cuyo
complemento es la terminal d), asi que a+ = d = Q', b+ = a, c+ = b, Q+ = c. Es la misma
clase de transcripcion que el anillo de UCI 6.9 del reservado 8.

Fuera de este reservado, con motivo (medidos el 2026-12-15, seccion 3.36 de la matriz):
Toronto 2006 Q3 (anillo de 2 FF sin rotulos en las salidas y caja de reloj de 200 MHz;
la solucion da tiempos, no ecuaciones), Toronto 2007 Q4(iii) (diagrama parcial: solo la
logica de y0 y la salida Z estan dibujadas) y Toronto 2007 Q7 / 2004 Q1 (circuitos con
FF cuya respuesta oficial es de temporizacion, no de ecuaciones de estado).

Comparacion: como en el reservado 8, con la busqueda del estado insensible a mayusculas
(las etiquetas del dibujo son a/b/c/d y el OCR lee a veces C en mayuscula).
Tolerancia: ninguna. Necesita los 2 PDF en ACADEMICCORE_DL11_RESERVADO14_DIR,
Tesseract, OpenCV, Pillow y pdftoppm; sin ellos se salta, salvo que
ACADEMICCORE_EXIGIR_EXTERNOS incluya reservado14.

Sin ajustar (primera pasada del 2026-12-15, antes de tocar el motor por este caso):
sin soporte (a 300 ppp un rectangulo no se entendia y a 150/200 ppp no se encontraba
ninguna puerta). Despues, tres ajustes de lectura de cajas (triangulo del reloj por
evidencia OCR, palabra de pin en gris y fila inferior menuda omitida, asincronas
nombradas sin cable) y el de la salida Q-bar unica, el caso coincide (ESTADO).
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

EXAM = "241exam05fall.pdf"
SOL = "241exam05fall_solutions.pdf"
SHA256 = {
    EXAM: "68560a2d1f758061d1da2c014b9d68cb112ae49410646edab5f28590aaf7b0d5",
    SOL: "3570b0c44d09ea3f6268e11b6861b84f159f2770a7162228ef40fc439e7b7928",
}
CASOS = [
    ("toronto-ece241-05-q3-anillo4dff", EXAM, 3, (899, 115, 1518, 344),
     {"A": "Q'", "B": "A", "C": "B", "Q": "C"}),
]
SIN_AJUSTAR = {"toronto-ece241-05-q3-anillo4dff": "sin_soporte"}
PRIMERA_PASADA_COINCIDEN = 0
RESOLUCION = 300
ESTADO = {"toronto-ece241-05-q3-anillo4dff": "coincide"}
AJUSTADOS = frozenset(ESTADO)
DISCREPAN = frozenset(k for k, v in ESTADO.items() if v.startswith("discrepa"))


def _exigido() -> bool:
    return "reservado14" in os.environ.get("ACADEMICCORE_EXIGIR_EXTERNOS", "").split(",")


@pytest.fixture(scope="module")
def imagen():
    raiz = os.environ.get("ACADEMICCORE_DL11_RESERVADO14_DIR")
    falta = []
    if not raiz or not os.path.isdir(raiz):
        falta.append("ACADEMICCORE_DL11_RESERVADO14_DIR (los 2 PDF del reservado 14)")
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
        pytest.skip("reservado 14 NO verificado; faltan: " + "; ".join(falta))
    from PIL import Image
    tmp = tempfile.mkdtemp(prefix="dl11-res14-")

    def leer(caso) -> bytes:
        _id, fichero, pag, caja = caso[:4]
        for nombre, huella in SHA256.items():
            ruta = os.path.join(raiz, nombre)
            with open(ruta, "rb") as fh:
                assert hashlib.sha256(fh.read()).hexdigest() == huella, ruta
        esc = RESOLUCION // 150
        salida = os.path.join(tmp, fichero + "-" + str(pag) + "-" + str(RESOLUCION))
        subprocess.run(["pdftoppm", "-r", str(RESOLUCION), "-png",
                        "-f", str(pag), "-l", str(pag), "-singlefile",
                        os.path.join(raiz, fichero), salida],
                       capture_output=True, check=True)
        im = Image.open(salida + ".png").crop(tuple(v * esc for v in caja))
        b = io.BytesIO()
        im.convert("L").save(b, "PNG")
        return b.getvalue()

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
    del_motor = {e.nombre.upper(): e.siguiente for e in lec.estados}
    for q, texto in caso[4].items():
        oficial = parse_expr(texto)
        if q.upper() not in del_motor:
            return "discrepa" if lec.revisar else "discrepa_silenciosa"
        motor = del_motor[q.upper()]
        mayus = {v: v.upper() for v in variables(motor)}
        if len(set(mayus.values())) != len(mayus):
            return "discrepa" if lec.revisar else "discrepa_silenciosa"
        vs = sorted(set(variables(oficial)) | set(mayus.values()))
        for bits in itertools.product((0, 1), repeat=len(vs)):
            a = dict(zip(vs, bits))
            ev_o = evaluate(oficial, {v: a[v] for v in variables(oficial)})
            ev_m = evaluate(motor, {v: a[mayus[v]] for v in variables(motor)})
            if ev_o != ev_m:
                return "discrepa" if lec.revisar else "discrepa_silenciosa"
    return "coincide"


def _marcas(c):
    if c[0] in DISCREPAN:
        return [pytest.mark.xfail(strict=True, reason="discrepa")]
    return []


@pytest.mark.parametrize("caso", [pytest.param(c, id=c[0], marks=_marcas(c)) for c in CASOS])
def test_caso_reservado14(caso, imagen):
    assert _resultado(caso, imagen) == ESTADO[caso[0]]
    assert ESTADO[caso[0]] in ("coincide", "sin_soporte")


def test_respuestas_oficiales_coherentes():
    estado = {"A": 0, "B": 0, "C": 0, "Q": 0}
    for paso, (ea, eb, ec, ed) in enumerate(
            [(1, 0, 0, 1), (1, 1, 0, 1), (1, 1, 1, 1), (1, 1, 1, 0), (0, 1, 1, 0)], 1):
        estado = {"A": 1 - estado["Q"], "B": estado["A"], "C": estado["B"], "Q": estado["C"]}
        assert (estado["A"], estado["B"], estado["C"], 1 - estado["Q"]) == (ea, eb, ec, ed), paso


def test_recuento_reservado14():
    estados = list(ESTADO.values())
    assert set(ESTADO) == {c[0] for c in CASOS} == set(SIN_AJUSTAR)
    assert (len(CASOS), estados.count("coincide"), estados.count("sin_soporte")) == (1, 1, 0)
    assert list(SIN_AJUSTAR.values()).count("coincide") == PRIMERA_PASADA_COINCIDEN
    assert AJUSTADOS == frozenset(ESTADO)
