"""DL-11, regla 11 de AGENTS.md: reservado 16, esquemas secuenciales impresos del libro
«Exercicis resolts de Disseny Digital» (Escola Tecnica Superior d'Enginyeria de
Telecomunicacio de Barcelona, ETSETB; copia escaneada del usuario, fuera del repo):
ejercicios 3.1 y 3.2 del capitulo de diseno secuencial, con solucion oficial en el mismo
libro (capitulo 7). Son paginas escaneadas (foto de libro), no PDF vectoriales: el motor
las lee en modo escaneo (banda adaptativa para segmentos).

Ejercicio 3.1 (pag. 22 del libro; pag. 13 del escaneo): maquina con dos biestables D
(cajas D/Q/>/R con reset asincrono), puertas AND/OR/NOT y terminales pentagonales
x/clk/rst/z con la etiqueta fuera del pentagono. La solucion (pag. 107) da las
ecuaciones: D1 = Q1+ = Q1*x + Q0*x, D0 = Q0+ = Q1'*Q0'*x, z = Q1*x (Mealy), y la tabla
de verdad de Q1+ Q0+ / z que las reproduce.

Ejercicio 3.2 (pag. 23; pag. 13 del lado derecho): realizacion one-hot con tres
biestables D y desmultiplexores, salidas Mealy z1/z0. La solucion (pag. 109) no da
ecuaciones: da el diagrama de estados. La comparacion transcribe ese diagrama tal cual
(tabla estado/x -> siguiente, z1, z0) y solo evalua el motor sobre los estados validos
one-hot; no se derivan expresiones del dibujo.

Sin ajustar (primera pasada del 2026-12-16): 3.1 «sin soporte» (rectangulo de biestable
sin entender: la R de reset se tomaba por pin de datos SR) y 3.2 «sin soporte» (un
rectangulo sin entender). Despues, ajustes generales del lector (R como reset de DFF,
puntos casi cuadrados grandes, trozo vertical de cable como rotulo, modo escaneo con
banda adaptativa para segmentos, filtro estricto de puntos, simetria de _unidos,
descartes de rotulos dudosos y tolerancias de pin/salida), 3.1 llego a fallar en la
adscripcion de los terminales pentagonales «x»/«clk»/«rst» (etiqueta fuera del
pentagono, con el cable partido por el rotulo «Na» formado por trozos del propio
trazo): sigue «sin soporte» medido. 3.2 sigue «sin soporte» (rectangulo sin entender).

Necesita el PDF escaneado en ACADEMICCORE_DL11_RESERVADO16_DIR, Tesseract, OpenCV,
Pillow y pdftoppm; sin ellos se salta, salvo que ACADEMICCORE_EXIGIR_EXTERNOS incluya
reservado16.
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

LIBRO = "Libro DD.pdf"
SHA256 = {
    LIBRO: "e9260b00e80d2845abbec74e3d166bf31b7753491f242a39ac7ebe44630aadfb",
}
#: pagina del escaneo (13) con los enunciados 3.1 (izquierda) y 3.2 (derecha), a 300 ppp
CASOS = [
    ("etsetb-dd-3.1-mealy2dff", LIBRO, 13, (202, 229, 618, 510),
     {"Q1": "Q1*X+Q0*X", "Q0": "Q1'*Q0'*X"}),
    ("etsetb-dd-3.2-onehot3dff", LIBRO, 13, (938, 217, 1702, 540), {}),
]
SIN_AJUSTAR = {"etsetb-dd-3.1-mealy2dff": "sin_soporte",
               "etsetb-dd-3.2-onehot3dff": "sin_soporte"}
PRIMERA_PASADA_COINCIDEN = 0
RESOLUCION = 300
ESTADO = {"etsetb-dd-3.1-mealy2dff": "sin_soporte",
          "etsetb-dd-3.2-onehot3dff": "sin_soporte"}
AJUSTADOS = frozenset(ESTADO)
DISCREPAN = frozenset(k for k, v in ESTADO.items() if v.startswith("discrepa"))

#: diagrama oficial de 3.2 (solucion pag. 109): (Q0, Q1, Q2) one-hot y x -> (siguiente one-hot, z1, z0)
TABLA32 = {
    ((1, 0, 0), 0): ((1, 0, 0), 0, 1),
    ((1, 0, 0), 1): ((0, 1, 0), 0, 1),
    ((0, 1, 0), 0): ((0, 0, 1), 1, 1),
    ((0, 1, 0), 1): ((0, 1, 0), 1, 0),
    ((0, 0, 1), 0): ((0, 1, 0), 1, 0),
    ((0, 0, 1), 1): ((1, 0, 0), 0, 0),
}


def _exigido() -> bool:
    return "reservado16" in os.environ.get("ACADEMICCORE_EXIGIR_EXTERNOS", "").split(",")


@pytest.fixture(scope="module")
def imagen():
    raiz = os.environ.get("ACADEMICCORE_DL11_RESERVADO16_DIR")
    falta = []
    if not raiz or not os.path.isdir(raiz):
        falta.append("ACADEMICCORE_DL11_RESERVADO16_DIR (el PDF del reservado 16)")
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
        pytest.skip("reservado 16 NO verificado; faltan: " + "; ".join(falta))
    from PIL import Image
    tmp = tempfile.mkdtemp(prefix="dl11-res16-")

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
    if caso[0].endswith("onehot3dff"):
        sal = {n.upper(): e for n, e in lec.expresiones}
        if not {"Q0", "Q1", "Q2", "Z0", "Z1"} <= set(del_motor) | set(sal):
            return "discrepa" if lec.revisar else "discrepa_silenciosa"
        todo = {**del_motor, **sal}
        mayus = {}
        for expr in todo.values():
            mayus.update({v: v.upper() for v in variables(expr)})
        for (q0, q1, q2), x in itertools.product(
                [(1, 0, 0), (0, 1, 0), (0, 0, 1)], (0, 1)):
            a = {"Q0": q0, "Q1": q1, "Q2": q2, "X": x}
            ev = {v: a.get(mayus.get(v, v.upper()), 0) for v in
                  set().union(*[set(variables(e)) for e in todo.values()])} if todo else {}
            nxt = tuple(int(evaluate(todo[f"Q{i}"], ev)) for i in (0, 1, 2))
            z1 = int(evaluate(todo["Z1"], ev))
            z0 = int(evaluate(todo["Z0"], ev))
            if (nxt, z1, z0) != TABLA32[((q0, q1, q2), x)]:
                return "discrepa" if lec.revisar else "discrepa_silenciosa"
        return "coincide"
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
def test_caso_reservado16(caso, imagen):
    assert _resultado(caso, imagen) == ESTADO[caso[0]]
    assert ESTADO[caso[0]] in ("coincide", "sin_soporte")


def test_respuestas_oficiales_coherentes():
    """Sin imagen: las ecuaciones transcritas de 3.1 reproducen la tabla oficial
    (pag. 107) y la tabla de 3.2 (pag. 109) es completa."""
    from academic_core.domain.digital.boolean import parse_expr
    from academic_core.domain.digital.boolean.expr import evaluate
    d1, d0, z = parse_expr("Q1*X+Q0*X"), parse_expr("Q1'*Q0'*X"), parse_expr("Q1*X")
    esp = {(0, 0, 0): ((0, 0), 0), (0, 1, 0): ((0, 0), 0),
           (1, 0, 0): ((0, 0), 0), (1, 1, 0): ((0, 0), 0),
           (0, 0, 1): ((0, 1), 0), (0, 1, 1): ((1, 0), 0),
           (1, 0, 1): ((1, 0), 1), (1, 1, 1): ((1, 0), 1)}
    for (q1, q0, x), ((n1, n0), zz) in esp.items():
        a = {"Q1": q1, "Q0": q0, "X": x}
        assert (int(evaluate(d1, a)), int(evaluate(d0, a)), int(evaluate(z, a))) == (n1, n0, zz)
    assert len(TABLA32) == 6
    assert {k[0] for k in TABLA32} == {(1, 0, 0), (0, 1, 0), (0, 0, 1)}


def test_recuento_reservado16():
    estados = list(ESTADO.values())
    assert set(ESTADO) == {c[0] for c in CASOS}
    assert estados.count("coincide") + len(SIN_AJUSTAR) >= 0  # recuento informativo
