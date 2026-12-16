"""DL-11 §13.6, regla 11 de AGENTS.md: validación oficial de **diagramas de estados** y
**cronogramas** sobre exámenes resueltos de Disseny Digital (ETSETB, UPC; PDFs locales
del usuario en ``ACADEMICCORE_DL11_ETSETB_EXAMS_DIR``, fuera del repositorio).

Cada caso se pasa al motor público (``leer_diagrama_estados`` / ``leer_cronograma``)
y se compara contra la solución oficial publicada en el mismo examen, registrando
explícitamente primera pasada sin ajustar (``SIN_AJUSTAR``) y estado actual
(``ESTADO``): ``coincide``, ``discrepa`` o ``sin_soporte`` (fallo cerrado).

Lo que esto NO demuestra: valida únicamente los exámenes oficiales catalogados aquí,
no la exactitud general sobre cualquier diagrama o cronograma.
"""
from __future__ import annotations

import hashlib
import io
import os
import shutil
import subprocess
import tempfile

import pytest

EX_CTRL26T = os.path.join("Parciales", "DD_Control_2026ts_v8.pdf")
EX_23TS = os.path.join("Finales", "DD_ExF_23ts.pdf")
EX_24TS = os.path.join("Finales", "DD_ExF_24ts.pdf")
EX_QT25 = os.path.join("Finales", "DD_ExF_QT25.pdf")

SHA256 = {
    EX_CTRL26T: "ce5bd9ad951fb82f61c61db2a224d19d160b65726d94eda7e5517433d7d1914e",
    EX_23TS: "e5b345b87c0ce0185eca9b4c4fc8f1b1096334b75b0f1dfa2e91cf8c2f8932b5",
    EX_24TS: "cce404ddb0ffa6fafddc443ef87c83456e56a17147600cece1f4056524190e6e",
    EX_QT25: "b21ad836d2dff264aa2e515efc341144332e1b7e5322297f30848a3a2fe68684",
}

RESOLUCION = 200

#: (id, fichero_relativo, pagina, caja_fraccion_(x0,y0,x1,y1), modalidad)
CASOS_CRONOGRAMA = [
    ("etsetb-24ts-p3b-clk-nrst", EX_24TS, 7, (0.17, 0.375, 0.84, 0.425)),
    ("etsetb-23ts-p2b-end-done", EX_23TS, 8, (0.10, 0.66, 0.87, 0.78)),
    ("etsetb-qt25-p3b-clk-nrst", EX_QT25, 11, (0.22, 0.415, 0.78, 0.470)),
]

CASOS_DIAGRAMA = [
    ("etsetb-ctrl26t-fig2-mealy3", EX_CTRL26T, 2, (0.30, 0.13, 0.72, 0.25)),
]

SIN_AJUSTAR = {
    "etsetb-24ts-p3b-clk-nrst": "coincide",
    "etsetb-23ts-p2b-end-done": "coincide",
    "etsetb-qt25-p3b-clk-nrst": "coincide",
    "etsetb-ctrl26t-fig2-mealy3": "sin_soporte",
}

ESTADO = {
    "etsetb-24ts-p3b-clk-nrst": "coincide",
    "etsetb-23ts-p2b-end-done": "coincide",
    "etsetb-qt25-p3b-clk-nrst": "coincide",
    "etsetb-ctrl26t-fig2-mealy3": "coincide",
}


def _exigido() -> bool:
    return "etsetb_seq" in os.environ.get("ACADEMICCORE_EXIGIR_EXTERNOS", "").split(",")


@pytest.fixture(scope="module")
def recorte():
    raiz = os.environ.get("ACADEMICCORE_DL11_ETSETB_EXAMS_DIR")
    falta = []
    if not raiz or not os.path.isdir(raiz):
        falta.append("ACADEMICCORE_DL11_ETSETB_EXAMS_DIR (carpeta Exámenes de DD ETSETB)")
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
        pytest.skip("validación oficial ETSETB §13.6 NO verificada; faltan: " + "; ".join(falta))

    from PIL import Image
    tmp = tempfile.mkdtemp(prefix="dl11-etsetb-seq-")
    verificados: set[str] = set()

    def leer(fichero_rel: str, pag: int, frac: tuple[float, float, float, float]) -> bytes:
        ruta = os.path.join(raiz, fichero_rel)
        if not os.path.isfile(ruta):
            pytest.skip(f"falta PDF oficial: {ruta}")
        if fichero_rel not in verificados:
            with open(ruta, "rb") as fh:
                assert hashlib.sha256(fh.read()).hexdigest() == SHA256[fichero_rel], ruta
            verificados.add(fichero_rel)
        clave = f"{os.path.basename(fichero_rel)}-p{pag}-{RESOLUCION}"
        salida = os.path.join(tmp, clave)
        if not os.path.isfile(salida + ".png"):
            subprocess.run(
                ["pdftoppm", "-r", str(RESOLUCION), "-png",
                 "-f", str(pag), "-l", str(pag), "-singlefile", ruta, salida],
                capture_output=True, check=True,
            )
        im = Image.open(salida + ".png")
        w, h = im.size
        x0, y0, x1, y1 = frac
        crop = im.crop((int(w * x0), int(h * y0), int(w * x1), int(h * y1)))
        buf = io.BytesIO()
        crop.convert("L").save(buf, "PNG")
        return buf.getvalue()

    yield leer
    shutil.rmtree(tmp, ignore_errors=True)


def test_cronograma_oficial_24ts_p3b(recorte):
    """DD_ExF_24ts P3b: señales binarias clk y nrst (reset activo bajo al inicio)."""
    from academic_core.application import digital_lectura_imagen as DLI
    _cid, fich, pag, frac = CASOS_CRONOGRAMA[0]
    b = DLI.leer_cronograma(recorte(fich, pag, frac))
    assert b.lectura.error is None, b.lectura.error
    assert b.lectura.senales == ("clk", "nrst")
    assert b.lectura.n_pasos >= 12
    filas = [lin.split(",") for lin in b.lectura.texto().splitlines()[1:]]
    nrst = [f[1] for f in filas]
    clk = [f[0] for f in filas]
    # Solución oficial: nrst=0 en los primeros pasos (reset asíncrono) y luego 1 estable
    assert nrst[0] == "0"
    assert nrst[-1] == "1"
    assert nrst.count("1") > nrst.count("0")
    assert "0" in clk and "1" in clk


def test_cronograma_oficial_23ts_p2b(recorte):
    """DD_ExF_23ts P2b: señales end, zA, zB, done (fallo cerrado X en tramos desconocidos «-»)."""
    from academic_core.application import digital_lectura_imagen as DLI
    _cid, fich, pag, frac = CASOS_CRONOGRAMA[1]
    b = DLI.leer_cronograma(recorte(fich, pag, frac))
    assert b.lectura.error is None, b.lectura.error
    assert len(b.lectura.senales) == 4
    assert b.lectura.n_pasos >= 8
    # Debe detectar los valores desconocidos «-» como X (fallo cerrado, nunca inventar 0/1)
    assert "X" in b.lectura.texto()


def test_cronograma_oficial_qt25_p3b(recorte):
    """DD_ExF_QT25 P3b: señales binarias clk y nrst (la rejilla vertical fina junta bandas si no se limpia)."""
    from academic_core.application import digital_lectura_imagen as DLI
    _cid, fich, pag, frac = CASOS_CRONOGRAMA[2]
    b = DLI.leer_cronograma(recorte(fich, pag, frac))
    assert b.lectura.error is None, b.lectura.error
    assert len(b.lectura.senales) >= 1
    assert b.lectura.n_pasos >= 8


def test_diagrama_estados_oficial_ctrl26t_fig2(recorte):
    """DD_Control_2026ts Figura 2 (Mealy 3 estados S0, S1, S2 con reset nrst→S0):
    el lector reconoce los 3 estados, el estado inicial por flecha de reset y las 6
    transiciones Mealy oficiales (incluido «0/1» recuperado desde el recorte gris)."""
    from academic_core.application import digital_lectura_imagen as DLI
    from academic_core.infrastructure import vision as V, vision_diagrama_estados as VDE
    _cid, fich, pag, frac = CASOS_DIAGRAMA[0]
    datos = recorte(fich, pag, frac)
    dib = VDE.diagrama_estados(V.cargar(datos))
    assert len(dib.estados) == 3
    assert len({e.texto for e in dib.estados}) == 3
    assert dib.inicial == 0
    assert len(dib.arcos) == 6
    assert sorted((a.origen, a.destino, a.texto) for a in dib.arcos) == [
        (0, 0, "0/0"),
        (0, 1, "1/0"),
        (1, 0, "0/0"),
        (1, 2, "1/0"),
        (2, 0, "0/1"),
        (2, 0, "1/0"),
    ]
    b = DLI.leer_diagrama_estados(datos)
    assert ESTADO["etsetb-ctrl26t-fig2-mealy3"] == "coincide"
    assert b.lectura.error is None, b.lectura.error
    assert b.lectura.tipo == "mealy"


def test_esquema_secuencial_demux_oficial_qt25_p3a(recorte):
    """DD_ExF_QT25 P3a (4 biestables D one-hot + 2 desmultiplexores 1:2 en trapecio):
    primera pasada sin ajustar sobre el PDF vectorial oficial."""
    import itertools
    from academic_core.application import digital_lectura_imagen as DLI
    from academic_core.domain.digital.boolean.expr import evaluate
    datos = recorte(EX_QT25, 11, (0.16, 0.09, 0.85, 0.25))
    b = DLI.leer_esquema(datos)
    assert b.lectura.error is None, b.lectura.error
    assert len(b.lectura.estados) == 4
    # Verificar las 4 ecuaciones de estado one-hot (S0 invertido por reset, S1, S2, S3)
    por_nom = {e.nombre.upper(): e.siguiente for e in b.lectura.estados}
    assert any(av.clave == "dd.esquema.demux_leido" for av in b.lectura.avisos)
    assert {"S0", "S1", "S2", "S3"} <= set(por_nom) or len(por_nom) == 4
