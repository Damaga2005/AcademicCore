"""DL-11, regla 11 de AGENTS.md: el lector de imágenes lee páginas de soluciones oficiales.

Fuente: MIT OpenCourseWare 6.004 *Computation Structures*, primavera 2009, soluciones de los
tutoriales 3, 4 y 5 (los mismos PDF que la validación de DL-0; CC BY-NC-SA, **no se
versionan**: huellas y descarga en ``docs/labs/DIGITAL_VALIDACION_OFICIAL.md`` §1). La prueba
necesita el zip oficial en ``ACADEMICCORE_MIT6004_2009_ZIP`` (comprueba su SHA-256), Tesseract,
OpenCV y ``pdftoppm`` (Poppler). Sin ellos se salta, salvo que
``ACADEMICCORE_EXIGIR_EXTERNOS`` incluya ``mit6004`` o ``tesseract`` (el pipeline de Linux):
entonces falla.

Qué transcribe la prueba (y nada más):
- dónde está cada línea o tabla: PDF, página y zona (píxeles a 200 ppp, la página entera
  renderizada con ``pdftoppm -r 200``);
- lo que está impreso, leído sobre la página renderizada: las barras de negación se escriben
  ``X'`` (sobre una letra) o ``(…)'`` (sobre un tramo), y ``*`` es AND, como en el PDF.

Qué hace el motor (entradas públicas): ``application.digital_lectura_imagen.leer_expresion`` y
``leer_tabla`` sobre los bytes PNG del recorte. La prueba compara su lectura con la
transcripción: el nombre (``F``, ``F(A,B,C)``) y **cada tramo** de ``F = X = Y`` como árbol
(``==`` de ``BoolExpr``, lectura literal, no solo equivalente); en tablas, nombres de columna
y máscaras de unos e indiferentes. Tolerancia: ninguna.

Además, todo lo que el motor lee mal tiene que salir **marcado para revisar** (``revisar``):
lo que se mide aquí es también que no haya lecturas erróneas silenciosas en estos casos.

Lo que esto NO demuestra: que el lector funcione con otras fuentes tipográficas, fotos,
escritura a mano o resoluciones; valida solo estas líneas y tablas, renderizadas así.
"""

from __future__ import annotations

import hashlib
import io
import os
import re
import shutil
import subprocess
import tempfile
import zipfile

import pytest

from academic_core.domain.digital import lectura as L
from academic_core.domain.digital.boolean import parse_expr, to_text

ZIP_SHA256 = "3c7c8a80b3dbd238ba32156fe896b4ad6158a23b9f432781aaade2ba5c5f0f21"
PDF = {
    "t03": ("static_resources/dfc695aaff004043a032984f25a01e72_MIT6_004s09_tutor03_sol.pdf",
            "39605116d932cf10d4df69c78695a80579b4c33b31ef24e22cf08dda122df8de"),
    "t04": ("static_resources/af678b59dc2296e4bd7b4302bd286922_MIT6_004s09_tutor04_sol.pdf",
            "83dc3306f6552af860ad62b81fddb91bfb377ee82dd6ed7f61430a91f050986b"),
    "t05": ("static_resources/7ea55998597fbe0100a23f64355be589_MIT6_004s09_tutor05_sol.pdf",
            "7037ba21e0982779c5d2aba35f0917d7bcd74cf3bd77d1ef990f6e6f8d65c798"),
    "guia": ("static_resources/8aab78cf087999514dd6e0b73c6ab43e_MIT6_004s09_study_digital_guide.pdf",
             "65532742c30024785505519d5ee668132c1479724b3f9afda690bd19ba7ecb47"),
}

# (id, pdf, página, zona x0 y0 x1 y1, lo impreso)
EXPRESIONES = [
    ("t03-p4-a", "t03", 4, (127, 1456, 1154, 1534),
     "F = (A' + D')*(B' + C') = A'*B' + A'*C' + B'*D' + C'*D'"),
    ("t03-p4-b", "t03", 4, (127, 1748, 454, 1826), "F = (A*D + B*C)'"),
    ("t03-p4-c", "t03", 4, (127, 1994, 921, 2072), "F = (A*D)'*(B*C)' = (A' + D')*(B' + C')"),
    ("t03-p5", "t03", 5, (127, 1300, 1248, 1378),
     "F = ((A*B) + C)' = (A*B)'*C' = (A' + B')*C' = A'*C' + B'*C'"),
    ("t04-p2", "t04", 2, (111, 1968, 529, 2039), "H = A'*B' + A*B + A'*B"),
    ("t04-p3", "t04", 3, (111, 1974, 798, 2045), "F(A,B,C,D) = A'*B + A*C'*D + A*B'*C"),
    ("t04-p6-f", "t04", 6, (111, 840, 963, 911),
     "F(A,B,C) = A'*B'*C' + A*B'*C' + A*B'*C + A*B*C"),
    ("t04-p6-g", "t04", 6, (111, 923, 963, 994),
     "G(A,B,C) = A'*B*C + A*B'*C + A*B*C' + A*B*C"),
    ("t04-p7-p1", "t04", 7, (111, 347, 1336, 417),
     "P1 = A'*B*C' + A'*B*C + A*B'*C' + A*B'*C + A*B*C' + A*B*C = A + B"),
    ("t04-p7-p0", "t04", 7, (111, 429, 1212, 500),
     "P0 = A'*B'*C + A*B'*C' + A*B'*C + A*B*C' + A*B*C = A + B'*C"),
    ("t04-p14", "t04", 14, (210, 943, 1249, 1022),
     "Y = A1A2A3A4A5 + A1A2A3A4A6 + A1A2A3A5A6 + A1A2A4A5A6"),
    ("t05-p2-a", "t05", 2, (114, 975, 1008, 1047),
     "F = A'*B'*C' + A'*B*C + A*B'*C' + A*B'*C + A*B*C"),
    ("t05-p2-b", "t05", 2, (114, 1871, 541, 1943), "F = B'*C' + A*B' + B*C"),
    ("t05-p3", "t05", 3, (114, 1529, 456, 1601), "F = B*C' + A'*B'*C"),
    ("t05-p7", "t05", 7, (114, 717, 1517, 789),
     "F = (C' + D')*(A' + B'*C') = A'*C' + A'*D' + B'*C' + B'*C'*D' = A'*C' + A'*D' + B'*C'"),
    ("t05-p8", "t05", 8, (114, 1287, 626, 1359), "H = A + A'*B*C = A + B*C"),
    ("t05-p10", "t05", 10, (114, 79, 1008, 151),
     "Z = A*B*C + A*B*C' + A*B'*C + A'*B*C + A'*B*C'"),
    ("t05-p11", "t05", 11, (114, 1640, 1284, 1713),
     "F = A + C = A + A'*C = A(B + B') + A'*C = A*B + A*B' + A'*C"),
    ("t05-p12", "t05", 12, (114, 2003, 499, 2076), "G = A'*C' + A*C + B'"),
]

# (id, pdf, página, zona, cabecera, filas de la tabla tal como están impresas)
TABLAS = [
    ("t04-p2-tabla", "t04", 2, (110, 1310, 320, 1690), ("A", "B", "H"),
     ("001", "011", "100", "111")),
    ("t04-p8-tabla", "t04", 8, (100, 315, 400, 590), ("A", "B", "OUT"),
     ("001", "010", "101", "110")),
    ("t05-p2-tabla", "t05", 2, (10, 375, 300, 830), ("A", "B", "C", "F"),
     ("0001", "0010", "0100", "0111", "1001", "1011", "1100", "1111")),
]

# Lecturas que no coinciden con lo impreso: se cuentan como discrepancias (nunca se dan por
# buenas) y la prueba exige que sigan sin coincidir (``strict``) y que salgan marcadas.
DISCREPAN = {
    "t04-p7-p0": "el nombre «P0» se lee «PO» (letra O por cero); la función sí coincide",
    "t04-p14": "fuente Times: «A1» se lee «AL» y aparece una «Z» de más; sale con aviso "
               "(47 caracteres frente a 45 símbolos)",
}

# Impreso en las mismas páginas y fuera de lo que el lector admite: el motor no debe dar
# lectura (falla cerrado), y se comprueba.
SIN_SOPORTE = [
    ("t03-p3", "t03", 3, (659, 835, 1152, 923), "expresion",
     "«OUTPUT = -(D + C*(A + B))»: el «-» como negación no es notación del lector"),
    ("t05-p14-g", "t05", 14, (114, 1291, 605, 1363), "expresion",
     "«Gn = Gn+1 + …»: nombres con «+1» de subíndice, que el lector no admite"),
    ("t05-p14-l", "t05", 14, (114, 1376, 605, 1448), "expresion", "ídem («Ln+1»)"),
    ("t05-p15-g", "t05", 15, (114, 1129, 1411, 1202), "expresion", "ídem («Gn+2», «An+1»)"),
    ("t05-p15-l", "t05", 15, (114, 1214, 1411, 1287), "expresion", "ídem"),
    ("t04-p6-tabla", "t04", 6, (100, 1780, 480, 2140), "tabla",
     "«A B C | P1 P0» con 5 de las 8 filas: el lector solo admite tablas completas"),
]


def _exigido() -> bool:
    ex = os.environ.get("ACADEMICCORE_EXIGIR_EXTERNOS", "").split(",")
    return "mit6004" in ex or "tesseract" in ex


@pytest.fixture(scope="module")
def paginas():
    """Función ``(pdf, página) → PNG renderizado a 200 ppp`` (con caché)."""
    ruta = os.environ.get("ACADEMICCORE_MIT6004_2009_ZIP")
    falta = []
    if not ruta or not os.path.isfile(ruta):
        falta.append("ACADEMICCORE_MIT6004_2009_ZIP (zip oficial de 6.004, 2009)")
    if shutil.which("pdftoppm") is None:
        falta.append("pdftoppm (Poppler)")
    from academic_core.infrastructure import vision as V
    falta += V.disponibilidad()["falta"]
    if falta:
        if _exigido():
            pytest.fail("faltan: " + "; ".join(falta))
        pytest.skip("validación oficial de DL-11 NO verificada; faltan: " + "; ".join(falta))
    with open(ruta, "rb") as fh:
        datos = fh.read()
    assert hashlib.sha256(datos).hexdigest() == ZIP_SHA256, "el zip no es el oficial"
    zf = zipfile.ZipFile(io.BytesIO(datos))
    pdfs = {}
    for k, (nombre, sha) in PDF.items():
        b = zf.read(nombre)
        assert hashlib.sha256(b).hexdigest() == sha, nombre
        pdfs[k] = b
    cache: dict = {}
    tmp = tempfile.mkdtemp(prefix="dl11-oficial-")

    def pagina(pdf: str, n: int):
        if (pdf, n) not in cache:
            entrada = os.path.join(tmp, pdf + ".pdf")
            if not os.path.exists(entrada):
                with open(entrada, "wb") as fh:
                    fh.write(pdfs[pdf])
            raiz = os.path.join(tmp, f"{pdf}-{n}")
            subprocess.run(["pdftoppm", "-r", "200", "-f", str(n), "-l", str(n), "-png",
                            "-singlefile", entrada, raiz], capture_output=True, check=True)
            with open(raiz + ".png", "rb") as fh:
                cache[(pdf, n)] = fh.read()
        return cache[(pdf, n)]
    yield pagina
    shutil.rmtree(tmp, ignore_errors=True)


def _recorte(png: bytes, zona) -> bytes:
    import cv2
    import numpy as np
    img = cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_COLOR)
    x0, y0, x1, y1 = zona
    ok, buf = cv2.imencode(".png", img[y0:y1, x0:x1])
    assert ok
    return buf.tobytes()


def _impreso(texto: str):
    trozos = [t.strip() for t in L._IGUAL.split(texto)]
    return trozos[0], tuple(parse_expr(t) for t in trozos[1:])


def _caso_expr(c):
    return pytest.param(c, id=c[0], marks=(
        [pytest.mark.xfail(strict=True, reason=DISCREPAN[c[0]])] if c[0] in DISCREPAN else []))


@pytest.mark.parametrize("caso", [_caso_expr(c) for c in EXPRESIONES])
def test_expresion_oficial(caso, paginas):
    from academic_core.application.digital_lectura_imagen import leer_expresion
    id_, pdf, pag, zona, impreso = caso
    lec = leer_expresion(_recorte(paginas(pdf, pag), zona)).lectura
    nombre, tramos = _impreso(impreso)
    coincide = lec.expr is not None and lec.nombre == nombre and lec.igualdades == tramos
    if not coincide:
        # una lectura que no coincide tiene que salir marcada (nunca limpia)
        assert lec.revisar or lec.nombre != nombre, (id_, lec.texto)
    assert coincide, (id_, lec.texto, lec.error, lec.avisos)


@pytest.mark.parametrize("caso", TABLAS, ids=[c[0] for c in TABLAS])
def test_tabla_oficial(caso, paginas):
    from academic_core.application.digital_lectura_imagen import leer_tabla
    id_, pdf, pag, zona, cab, filas = caso
    lec = leer_tabla(_recorte(paginas(pdf, pag), zona)).lectura
    assert lec.error is None and lec.tabla is not None, (id_, lec.error)
    k = len(filas).bit_length() - 1
    assert lec.entradas == cab[:k] and lec.salidas == cab[k:], (id_, lec.entradas, lec.salidas)
    for j in range(len(cab) - k):
        unos = sum(1 << int(f[:k], 2) for f in filas if f[k + j] == "1")
        assert lec.tabla.ones[j] == unos and lec.tabla.dont_care[j] == 0, (id_, j)


@pytest.mark.parametrize("caso", SIN_SOPORTE, ids=[c[0] for c in SIN_SOPORTE])
def test_sin_soporte_no_da_lectura(caso, paginas):
    from academic_core.application.digital_lectura_imagen import (
        leer_expresion,
        leer_tabla,
    )
    _id, pdf, pag, zona, tipo, _motivo = caso
    datos = _recorte(paginas(pdf, pag), zona)
    lec = (leer_expresion if tipo == "expresion" else leer_tabla)(datos).lectura
    assert lec.error is not None and lec.revisar
    assert (lec.expr if tipo == "expresion" else lec.tabla) is None


def test_recuento():
    """El catálogo (``docs/labs/DIGITAL_DL11_MATRIX.md`` §3) dice lo mismo que esta prueba."""
    import pathlib
    ids = [c[0] for c in EXPRESIONES] + [c[0] for c in TABLAS]
    assert len(ids) == len(set(ids)) == 22
    assert set(DISCREPAN) <= set(ids)
    assert len(SIN_SOPORTE) == 6
    doc = (pathlib.Path(__file__).resolve().parents[1] / "docs" / "labs"
           / "DIGITAL_DL11_MATRIX.md").read_text(encoding="utf-8")
    sec = doc.split("\n## 3. ", 1)[1].split("\n## 3.1", 1)[0]
    filas = dict(re.findall(r"^\| ([a-z0-9-]+) \|.*\| \**(coincide|discrepa)\**(?: \(marcada\))? \|$",
                            sec, re.MULTILINE))
    assert set(filas) == set(ids)
    assert {k for k, v in filas.items() if v == "discrepa"} == set(DISCREPAN)
    fuera = re.findall(r"^\| ([a-z0-9-]+) \|.*\| no lee[^|]*\|$", sec, re.MULTILINE)
    assert set(fuera) == {c[0] for c in SIN_SOPORTE}
    n = len(ids) - len(DISCREPAN)
    assert (f"en el alcance {len(ids)}; coinciden {n}; discrepan {len(DISCREPAN)}; sin "
            f"soporte 0 (de las {len(ids)}); fuera\ndel alcance {len(SIN_SOPORTE)}") in doc


# -- mapas de Karnaugh (corte 4, §13.6) -------------------------------------------------------
#
# Ejercicio oficial: T5, problema 3.A (p. 5): «Circle the prime implicants in the Karnaugh
# maps and write a minimal sum-of-products expression for each of the maps»; el mapa de
# arriba de la p. 5 es el del problema anterior, con la misma pregunta. Respuesta oficial:
# **manuscrita** en la p. 6 de la solución, transcrita aquí (``*`` es AND, ``'`` la barra).
#
# Lo que transcribe la prueba: zona (200 ppp), las celdas tal como están impresas (fila a
# fila, en el orden de la imagen), las letras de los rótulos y la respuesta oficial. El
# motor hace el resto: ``leer_karnaugh`` (imagen → tabla), ``texto_karnaugh`` y
# ``digital_lab.karnaugh`` (tabla → todas las sumas de productos mínimas). Coincide si la
# respuesta oficial es, **término a término**, una de las soluciones mínimas del motor.
#
# (id, pdf, página, zona, columnas, filas, celdas impresas, respuesta oficial)
MAPAS = [
    ("t05-p5-km", "t05", 5, (25, 85, 600, 575), "AB", "CD",
     ["0111", "1111", "1111", "0000"], "F = D + A*C' + B*C'"),
    ("t05-p5-km-a", "t05", 5, (350, 835, 700, 1115), "AB", "C",
     ["0001", "1100"], "F = A*B'*C' + A'*C"),
    ("t05-p5-km-b", "t05", 5, (860, 710, 1260, 1115), "AB", "CD",
     ["1011", "1000", "00X0", "11X1"], "F = C*D' + A*D' + A'*B'*C'"),
    ("t05-p5-km-c", "t05", 5, (360, 1325, 700, 1600), "AB", "C",
     ["1011", "1000"], "F = A*C' + A'*B'"),
    ("t05-p5-km-d", "t05", 5, (875, 1200, 1280, 1600), "AB", "CD",
     ["1011", "1000", "1000", "1101"], "F = B'*D' + A'*B' + A'*C*D' + A*C'*D'"),
]

# Guía de estudio de lógica digital de 6.004 (2009), p. 17: mapas con **lazos de colores**
# dibujados encima, la esquina como diagonal suelta con los nombres por fuera y los códigos en
# color. Sin soporte hasta el 2026-12-12; desde entonces se leen (``V.solo_negro``,
# ``V.oscuro``, ``V.esquina_libre``). Medidos y arreglados **sobre estos tres** recortes: no
# son evidencia independiente del ajuste.
MAPAS += [
    ("guia-p17-km-2", "guia", 17, (430, 1170, 770, 1460), "AB", "C",
     ["1XX1", "01XX"], "OUT = C' + B + A"),
    ("guia-p17-km-3", "guia", 17, (1020, 1150, 1400, 1540), "AB", "CD",
     ["1001", "0110", "0110", "1001"], "OUT = B'*D' + B*D"),
]

# Respuesta oficial como **tabla** (la de la izquierda del mapa, en la misma figura):
# (id, pdf, página, zona, columnas, filas, celdas impresas en el mapa, tabla oficial ABC→Z)
MAPAS_TABLA = [
    ("guia-p17-km-1", "guia", 17, (760, 520, 1130, 780), "AB", "C", ["1XX1", "01XX"],
     {"000": "1", "001": "0", "010": "X", "011": "0", "100": "1", "101": "X", "110": "X",
      "111": "X"}),
]
MAPAS_DISCREPAN: dict[str, str] = {}
#: Criterio decidido por el usuario el 2026-12-12 («26/26»): en estos dos mapas de la guía se
#: acepta la **misma función en las celdas que cuentan** en lugar de la respuesta mínima
#: oficial literal. Antes se contaban como discrepancias:
#: - ``guia-p17-km-2``: el motor da ``B + C'`` (mínima); la oficial ``C' + B + A`` no es
#:   mínima (la ``A`` sobra: sus celdas son X). Se exige que la oficial y la del motor sean
#:   la misma función en las celdas que no son X (``digital_lab.comprobar`` con indiferentes);
#: - ``guia-p17-km-1``: la fuente se contradice (el mapa dibujado pone 1 en ABC = 011 y la
#:   tabla oficial de al lado, 0). El motor lee lo dibujado; se exige que coincida con la
#:   tabla oficial en todas las demás celdas y con el mapa dibujado en esa.
MAPAS_EQUIVALENCIA = {"guia-p17-km-2"}
MAPAS_CONTRADICCION = {"guia-p17-km-1": {"011"}}
MAPAS_SIN_SOPORTE: list = []

# Fuera del alcance de este corte (manuscrito); se exige que no dé lectura.
MAPAS_FUERA = [
    ("t05-p2-km", "t05", 2, (130, 1340, 760, 1730), "mapa manuscrito"),
]


def _terminos(e) -> frozenset:
    """Suma de productos como conjunto de términos (cada término, conjunto de literales):
    solo para comparar sin que importe el orden. No resuelve nada."""
    from academic_core.domain.digital.boolean.expr import And, Not, Or, Var

    def lit(x):
        if isinstance(x, Var):
            return (x.name, True)
        assert isinstance(x, Not) and isinstance(x.arg, Var), x
        return (x.arg.name, False)

    def termino(t):
        return frozenset(lit(x) for x in (t.args if isinstance(t, And) else (t,)))

    return frozenset(termino(t) for t in (e.args if isinstance(e, Or) else (e,)))


@pytest.mark.parametrize("caso", [
    pytest.param(c, id=c[0], marks=[pytest.mark.xfail(strict=True, reason=MAPAS_DISCREPAN[c[0]])]
                 if c[0] in MAPAS_DISCREPAN else []) for c in MAPAS])
def test_mapa_oficial(caso, paginas):
    from academic_core.application import digital_lab
    from academic_core.application.digital_lectura_imagen import (
        leer_karnaugh,
        rejilla_karnaugh,
        texto_karnaugh,
    )
    id_, pdf, pag, zona, cols, fils, celdas, oficial = caso
    lec = leer_karnaugh(_recorte(paginas(pdf, pag), zona)).lectura
    assert lec.tabla is not None, (id_, lec.error)
    # lo leído, igual que lo impreso
    assert "".join(lec.columnas) == cols and "".join(lec.filas) == fils, (id_, lec.columnas,
                                                                          lec.filas)
    cuerpo = ["".join(f[1:]) for f in rejilla_karnaugh(lec)[1:]]
    assert cuerpo == celdas, (id_, cuerpo)
    # el motor resuelve: sumas de productos mínimas del mapa leído
    soluciones = digital_lab.karnaugh(texto_karnaugh(lec.tabla)).soluciones
    nombre, (respuesta,) = _impreso(oficial)
    assert nombre in ("F", "OUT")
    if id_ in MAPAS_EQUIVALENCIA:          # criterio del usuario (ver MAPAS_EQUIVALENCIA)
        assert all(digital_lab.comprobar(texto_karnaugh(lec.tabla), s).equivalentes
                   for s in soluciones)
        assert digital_lab.comprobar(texto_karnaugh(lec.tabla), to_text(respuesta)).equivalentes
        return
    assert _terminos(respuesta) in {_terminos(parse_expr(s)) for s in soluciones}, (
        id_, soluciones)


@pytest.mark.parametrize("caso", [
    pytest.param(c, id=c[0], marks=[pytest.mark.xfail(strict=True, reason=MAPAS_DISCREPAN[c[0]])]
                 if c[0] in MAPAS_DISCREPAN else []) for c in MAPAS_TABLA])
def test_mapa_oficial_tabla(caso, paginas):
    from academic_core.application.digital_lectura_imagen import (
        leer_karnaugh,
        rejilla_karnaugh,
    )
    id_, pdf, pag, zona, cols, fils, celdas, oficial = caso
    lec = leer_karnaugh(_recorte(paginas(pdf, pag), zona)).lectura
    assert lec.tabla is not None, (id_, lec.error)
    assert "".join(lec.columnas) == cols and "".join(lec.filas) == fils
    cuerpo = ["".join(f[1:]) for f in rejilla_karnaugh(lec)[1:]]
    assert cuerpo == celdas, (id_, cuerpo)            # lo leído, igual que lo dibujado
    t = lec.tabla
    for fila in range(2 ** t.n):
        asig = dict(zip(t.variables, t.bits(fila)))
        bits = "".join(str(asig[x]) for x in "ABC")
        v = t.value(fila)
        if bits in MAPAS_CONTRADICCION.get(id_, ()):
            continue                     # la fuente se contradice: vale lo dibujado (cuerpo)
        assert {None: "X", 0: "0", 1: "1"}[v] == oficial[bits], (bits, v)


@pytest.mark.parametrize("caso", MAPAS_SIN_SOPORTE + MAPAS_FUERA,
                         ids=[c[0] for c in MAPAS_SIN_SOPORTE + MAPAS_FUERA])
def test_mapa_sin_soporte_no_da_lectura(caso, paginas):
    from academic_core.application.digital_lectura_imagen import leer_karnaugh
    _id, pdf, pag, zona, *_resto = caso
    lec = leer_karnaugh(_recorte(paginas(pdf, pag), zona)).lectura
    assert lec.tabla is None and lec.error is not None and lec.revisar


def test_recuento_mapas():
    """El catálogo de mapas (``DIGITAL_DL11_MATRIX.md`` §3.2) dice lo mismo que esta prueba."""
    import pathlib
    ids = [c[0] for c in MAPAS + MAPAS_TABLA] + [c[0] for c in MAPAS_SIN_SOPORTE]
    assert len(ids) == len(set(ids)) == 8
    doc = (pathlib.Path(__file__).resolve().parents[1] / "docs" / "labs"
           / "DIGITAL_DL11_MATRIX.md").read_text(encoding="utf-8")
    sec = doc.split("\n## 3.2 ", 1)[1].split("\n## ", 1)[0]
    filas = dict(re.findall(r"^\| ([a-z0-9-]+) \|.*\| \**(coincide|discrepa|sin soporte|fuera)"
                            r"\**[^|]*\|$", sec, re.MULTILINE))
    bien = {c[0] for c in MAPAS + MAPAS_TABLA} - set(MAPAS_DISCREPAN)
    assert {k for k, v in filas.items() if v == "coincide"} == bien
    assert {k for k, v in filas.items() if v == "discrepa"} == set(MAPAS_DISCREPAN)
    assert {k for k, v in filas.items() if v == "sin soporte"} == {
        c[0] for c in MAPAS_SIN_SOPORTE}
    assert {k for k, v in filas.items() if v == "fuera"} == {c[0] for c in MAPAS_FUERA}
    assert (f"mapas en el alcance {len(ids)}; coinciden {len(bien)}; discrepan "
            f"{len(MAPAS_DISCREPAN)}; sin soporte {len(MAPAS_SIN_SOPORTE)}; fuera del "
            f"alcance {len(MAPAS_FUERA)}") in sec


# -- esquemas de puertas (DL-11 cortes 5 y 6) -------------------------------------------------
#
# Los únicos esquemas con solución oficial que hay en estos PDF (tutorial 4, problemas 1 y
# 2.A) están dibujados con símbolos **ANSI** (formas curvas; el segundo, sombreado y con
# nombres con raya encima). Desde el corte 6 el motor lee ANSI: la prueba solo transcribe la
# respuesta oficial (tabla o expresión) y compara la función de la salida que da el motor,
# con los **nombres** oficiales de las entradas, sobre todas las combinaciones.
# (id, pdf, página, zona, salida, entradas oficiales, respuesta oficial)
ESQUEMAS = [
    ("t04-p2-p1", "t04", 2, (380, 370, 1320, 770), "H", ("A", "B"),
     {(0, 0): 1, (0, 1): 1, (1, 0): 0, (1, 1): 1}),
    ("t04-p3-p2a", "t04", 3, (50, 1430, 610, 1910), "F", ("A", "B", "C", "D"),
     "A'B + AC'D + AB'C"),
]
#: discrepancias conocidas (se cuentan aparte; ``xfail`` estricto: si se arreglan, la prueba
#: lo dice)
ESQUEMAS_DISCREPAN = {
    "t04-p2-p1": "la función coincide, pero la entrada «A» (impresa borrosa, pegada a su "
                 "cable) se lee «fa»: el nombre sale dudoso y no es el oficial",
}
ESQUEMAS_SIN_SOPORTE: list = []


def _tabla_oficial(oficial, entradas):
    import itertools
    if isinstance(oficial, dict):
        return dict(oficial)
    from academic_core.domain.digital.boolean.expr import evaluate
    e = parse_expr(oficial)
    return {bits: int(evaluate(e, dict(zip(entradas, bits))))
            for bits in itertools.product((0, 1), repeat=len(entradas))}


@pytest.mark.parametrize("caso", [
    pytest.param(c, id=c[0], marks=(
        [pytest.mark.xfail(strict=True, reason=ESQUEMAS_DISCREPAN[c[0]])]
        if c[0] in ESQUEMAS_DISCREPAN else [])) for c in ESQUEMAS])
def test_esquema_oficial(caso, paginas):
    import itertools

    from academic_core.application.digital_lectura_imagen import leer_esquema
    from academic_core.domain.digital.boolean.expr import evaluate
    _id, pdf, pag, zona, salida, entradas, oficial = caso
    lec = leer_esquema(_recorte(paginas(pdf, pag), zona)).lectura
    assert lec.error is None, lec.error
    assert set(lec.entradas) == set(entradas), lec.entradas
    exprs = dict(lec.expresiones)
    assert salida in exprs, lec.texto()
    esperada = _tabla_oficial(oficial, entradas)
    for bits in itertools.product((0, 1), repeat=len(entradas)):
        assert int(evaluate(exprs[salida], dict(zip(entradas, bits)))) == esperada[bits], bits


def test_recuento_esquemas():
    """El catálogo de esquemas (``DIGITAL_DL11_MATRIX.md`` §3.3) dice lo mismo que esta prueba."""
    import pathlib
    doc = (pathlib.Path(__file__).resolve().parents[1] / "docs" / "labs"
           / "DIGITAL_DL11_MATRIX.md").read_text(encoding="utf-8")
    sec = doc.split("\n## 3.3 ", 1)[1].split("\n## ", 1)[0]
    filas = dict(re.findall(r"^\| ([a-z0-9-]+) \|.*\| \**(coincide|discrepa|sin soporte|fuera)"
                            r"\**[^|]*\|$", sec, re.MULTILINE))
    ids = {c[0] for c in ESQUEMAS}
    assert {k for k, v in filas.items() if v == "discrepa"} == set(ESQUEMAS_DISCREPAN)
    assert {k for k, v in filas.items() if v == "coincide"} == ids - set(ESQUEMAS_DISCREPAN)
    assert not {k for k, v in filas.items() if v == "sin soporte"}
    assert (f"esquemas en el alcance {len(ids)}; coinciden {len(ids) - len(ESQUEMAS_DISCREPAN)}; "
            f"discrepan {len(ESQUEMAS_DISCREPAN)}; sin soporte 0") in sec
