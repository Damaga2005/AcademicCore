"""DL-11, regla 11 de AGENTS.md: reservado 11, UPC ETSETB (Europa): el logigrama del
bloque M del examen final DD_ExF_23ps (QP23, junio 2023), problema 3, Figura 1,
con la solución oficial en el mismo PDF (p. 8: expresiones y tabla de verdad).
Una sola pasada sin ajustar se midió con el motor anterior a los cambios que
este reservado motivó (resultados en ``SIN_AJUSTAR``).

Fuente (no se versiona; huella en ``SHA256``): la carpeta local de exámenes de
Disseny Digital del autor (``DD_ExF_23ps.pdf``), aportada en esta sesión junto
a otros 19 PDF de DD/DGD (2022-2026). Al no ser descargable, esta prueba no va
en CI: se verifica en local con ``ACADEMICCORE_DL11_RESERVADO11_DIR`` apuntando
a la carpeta que contiene el PDF, y sin esa variable se salta entera.

Qué transcribe la prueba (y nada más): dónde está el esquema (PDF, página 3 y
zona a 200 ppp renderizando la página entera con ``pdftoppm -r 200``). La zona
llega hasta x=792 px: el pie «Figura 1» comparte la franja inferior derecha con
las etiquetas y0/x0, y no cabe un rectángulo que las incluya a ellas sin el pie;
el fragmento de pie («Fi») queda como rótulo sin cable y el lector lo ignora
con aviso (``dd.esquema.rotulo_suelto``). Lo que hace el motor (entrada
pública): ``leer_esquema`` de ``application.digital_lectura_imagen``; la
comparación es por función (equivale en las 16 combinaciones de c,x2,x1,x0;
tolerancia: ninguna). La función esperada se transcribe de la solución oficial
(«Solució P3», apartado a): y2 = (x1·x0·c)·x2' + (x1·x0·c)'·x2,
y1 = (x0·c)·x1' + (x0·c)'·x1, y0 = c·x0' + c'·x0 — y la tabla impresa en la
misma solución («Y = (X+c) mod 8») cuadra con esas expresiones.

Examinados y NO incluidos (con motivo, para no esconderlos): de los 20 PDF
aportados y de la carpeta canónica, solo este trae a la vez un artefacto impreso
para leer (esquema de puertas) y su solución oficial. El logigrama del control
tard2022 P1 y el circuito del tard2023 P3 no traen solución en el PDF (sin
respuesta oficial no hay caso de la regla 11); el tard2024, el 24ts P3 y el
prim2025 P3 son sistemas secuenciales; el 26ps P2 y el prim2024 P1 son bloques
modulares opacos (sumadores) de diseño, no lectura; las páginas de figuras de
QT25/23ts/24ps/25ps son hojas de cronogramas en blanco; los CtrlP son de VHDL.

Resultado de la única pasada sin ajustar (motor anterior a los cambios de esta
oleada, medido en esta máquina): 0 de 1 coincide (sin soporte: «no se entiende
el nombre 0» de un mux trapecio). Después, el motor se tocó por el estilo de
esta página: burbujas grandes en `_anillos_`, cables con burbuja en los pines de
datos de un mux (y su negación al expandir), códigos de mux vacíos al leerlos,
subíndices x1/x0/y1 en el OCR de rótulos y rótulos sueltos sin cable: ver la
matriz, sección 3.19.

Lo que esto NO demuestra: que el lector funcione con otros dibujantes o
estilos UPC; valida solo este esquema, renderizado así y medido en esta
máquina (Windows, Tesseract 5.4). En CI (Linux) las lecturas pueden diferir en
casos al límite; si una difiere, la prueba falla y hay que recontar.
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

UPC23 = "DD_ExF_23ps.pdf"
SHA256 = {
    UPC23: "adb1dce1f7e8dfe30848cfbac790ce9a646b09ccd66118a3b4ea6753367d3ebc",
}

#: (id, fichero, página, zona a 200 ppp) — la función esperada está en _ESQUEMA_ESPERADO
ESQUEMAS = [
    ("upc23psM", UPC23, 3, (333, 264, 792, 728)),
]

#: única pasada sin ajustar (motor anterior a los cambios de este reservado)
SIN_AJUSTAR = {
    "upc23psM": "sin_soporte",
}
PRIMERA_PASADA_COINCIDEN = 0
#: después de ajustar el motor con el estilo de esta página
ESTADO = {
    "upc23psM": "coincide",
}
AJUSTADOS = frozenset(ESTADO)
DISCREPAN = frozenset(k for k, v in ESTADO.items() if v.startswith("discrepa"))


def _exigido() -> bool:
    return "reservado11" in os.environ.get("ACADEMICCORE_EXIGIR_EXTERNOS", "").split(",")


@pytest.fixture(scope="module")
def imagen():
    raiz = os.environ.get("ACADEMICCORE_DL11_RESERVADO11_DIR")
    falta = []
    if not raiz or not os.path.isdir(raiz):
        falta.append("ACADEMICCORE_DL11_RESERVADO11_DIR (los PDF del reservado 11)")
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
        pytest.skip("reservado 11 NO verificado; faltan: " + "; ".join(falta))
    from PIL import Image
    tmp = tempfile.mkdtemp(prefix="dl11-res11-")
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


def _esquema_esperado():
    from academic_core.domain.digital.boolean import parse_expr
    return {
        "Y2": parse_expr("(X1*X0*C)*X2' + (X1*X0*C)'*X2"),
        "Y1": parse_expr("(X0*C)*X1' + (X0*C)'*X1"),
        "Y0": parse_expr("C*X0' + C'*X0"),
    }


def _resultado_esquema(caso, imagen):
    from academic_core.application import digital_lectura_imagen as LI
    lec = LI.leer_esquema(imagen(caso)).lectura
    if lec.error is not None:
        return "sin_soporte"
    if {e.upper() for e in lec.entradas} != {"C", "X0", "X1", "X2"}:
        return "discrepa" if lec.revisar else "discrepa_silenciosa"
    exprs = {k.upper(): v for k, v in dict(lec.expresiones).items()}
    esp = _esquema_esperado()
    if set(exprs) != set(esp):
        return "discrepa" if lec.revisar else "discrepa_silenciosa"
    if all(_equivale(exprs[k], esp[k]) for k in esp):
        return "coincide"
    return "discrepa" if lec.revisar else "discrepa_silenciosa"


def _marcas(c):
    if c[0] in DISCREPAN:
        return [pytest.mark.xfail(strict=True, reason="discrepa")]
    return []


@pytest.mark.parametrize("caso", ESQUEMAS, ids=[c[0] for c in ESQUEMAS])
def test_esquema_reservado11(caso, imagen):
    assert _resultado_esquema(caso, imagen) == ESTADO[caso[0]]


def test_conteo_reservado11():
    en_alcance = len(ESQUEMAS)
    coinciden = sum(1 for c in ESQUEMAS if ESTADO[c[0]] == "coincide")
    discrepan = sum(1 for c in ESQUEMAS if ESTADO[c[0]].startswith("discrepa"))
    sin_soporte = sum(1 for c in ESQUEMAS if ESTADO[c[0]] == "sin_soporte")
    errores = sum(1 for c in ESQUEMAS if ESTADO[c[0]] == "error")
    assert (en_alcance, coinciden, discrepan, sin_soporte, errores) == (1, 1, 0, 0, 0)
    assert all(c[0] in AJUSTADOS for c in ESQUEMAS)
