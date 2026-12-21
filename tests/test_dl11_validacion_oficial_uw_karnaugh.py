"""DL-11, regla 11 de AGENTS.md: mapas de Karnaugh impresos de exámenes con solución oficial.

Fuente: University of Washington, **CSE 369 Introduction to Digital Design**, banco de
exámenes (*quiz bank*), Quiz 1, pregunta 2 («Find the minimum sum-of-products solution for the
K-map shown below»), las mismas 18 convocatorias de 2016 a 2026 que
``test_dl11_validacion_oficial_uw.py`` (los mismos PDF de enunciado, con las mismas huellas
SHA-256; descarga en ``docs/labs/DIGITAL_DL11_MATRIX.md`` §3.4). Necesita
``ACADEMICCORE_UW_CSE369_DIR``, Tesseract, OpenCV y ``pdftoppm``; sin ellos se salta, salvo
que ``ACADEMICCORE_EXIGIR_EXTERNOS`` incluya ``uw369``: entonces falla.

Qué transcribe la prueba (y nada más):
- dónde está el mapa: página del PDF de **enunciado** (2, o 3 en Sp26 y Wi26) renderizada con
  ``pdftoppm -r 200`` y el recuadro (en píxeles) que contiene el mapa con sus rótulos;
- lo que el enunciado dibuja: los rótulos A, B (columnas, con barras arriba y abajo) y C, D
  (filas, con barras a izquierda y derecha) y las 16 celdas (0, 1, X), para comprobar la
  lectura;
- la respuesta oficial de la solución (``-soln.pdf``), con ``'`` por la raya de negación y
  ``*`` por el AND. Cuando la clave da dos respuestas («or»), están las dos.

Qué hace el motor (entradas públicas): ``application.digital_lectura_imagen.leer_karnaugh``
sobre los bytes PNG del recuadro, y ``application.digital_lab.karnaugh`` sobre el texto del
mapa leído (``texto_karnaugh``), que da **todas** las sumas de productos mínimas. La prueba
exige que cada respuesta oficial esté entre ellas (mismos términos, sin importar el orden).
Tolerancia: ninguna (lógica exacta).

Conjunto **reservado**: estos 18 mapas no se miraron al ajustar el lector de mapas; se
ejecutaron una vez, sin tocar nada, el 2026-12-12: 16 coincidían y 2 (Sp26 y Wi26, hechos con
otro programa: rejilla gris y fina, con trozos de línea que no se dibujan) fallaban cerrado
(«no se ve la rejilla del mapa»). Lo que se cambió después para esos dos está **ajustado** a
ellos y no es evidencia independiente (ver ``AJUSTADOS``).

Lo que esto NO demuestra: otros autores, estilos, fotos, escritura a mano o resoluciones;
valida solo estos 18 recortes, renderizados así, de un mismo curso.
"""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import tempfile

import pytest
import test_dl11_validacion_oficial as MIT
import test_dl11_validacion_oficial_uw as UW

from academic_core.domain.digital.boolean import parse_expr

# (convocatoria, página, recuadro x0, y0, x1, y1 a 200 ppp, celdas por filas, respuestas oficiales)
MAPAS = [
    ("Au16", 2, (100, 1470, 1100, 2130), ["000X", "11X1", "1X10", "X000"],
     ["C'*D + A'*D + B*D"]),
    ("Au20", 2, (100, 1407, 1100, 2067), ["X001", "0X00", "10X1", "101X"],
     ["B'*D' + B'*C + A*C"]),
    ("Sp17", 2, (100, 1471, 1100, 2131), ["0001", "1X0X", "X001", "001X"],
     ["A*B' + B'*D + A*C*D'"]),
    ("Sp18", 2, (100, 1469, 1100, 2129), ["X000", "011X", "101X", "X001"],
     ["A*D + B'*C + B*C'*D"]),
    ("Sp19", 2, (100, 1460, 1100, 2120), ["X001", "010X", "0X10", "11X1"],
     ["B'*D' + B*C + A'*B*D"]),
    ("Sp20", 2, (100, 1445, 1100, 2105), ["X000", "010X", "0X10", "11X1"],
     ["C*D' + B*C + A'*B*D"]),
    ("Sp21", 2, (100, 1458, 1100, 2118), ["0001", "1X00", "11X1", "0X0X"],
     ["C*D + A'*D + A*B'*D'"]),
    ("Sp22", 2, (100, 1386, 1100, 2046), ["110X", "XXX0", "0100", "1001"],
     ["A'*C' + B'*D' + A'*B*D"]),
    ("Sp23", 2, (100, 1388, 1100, 2048), ["X111", "X001", "01X0", "00X0"],
     ["C'*D' + B'*C' + B*C*D"]),
    ("Sp24", 2, (100, 1381, 1100, 2041), ["0X11", "000X", "10X0", "X110"],
     ["B*D' + A'*B'*C + A*C'*D'", "B*D' + A'*B'*C + A*B'*C'"]),
    ("Sp26", 3, (100, 330, 1700, 1410), ["1000", "1000", "1000", "X11X"],
     ["A'*B' + C*D'"]),
    ("Wi17", 2, (100, 1437, 1100, 2097), ["X001", "10X0", "1X01", "100X"],
     ["A'*B' + B'*C + B'*D'"]),
    ("Wi18", 2, (100, 1460, 1100, 2120), ["01XX", "111X", "0001", "0X10"],
     ["C'*D + B*D' + A*B'*D"]),
    ("Wi20", 2, (100, 1421, 1100, 2081), ["X000", "111X", "X101", "000X"],
     ["C'*D + A'*D + B'*D"]),
    ("Wi22", 2, (100, 1402, 1100, 2062), ["X001", "0X00", "10X1", "101X"],
     ["B'*D' + B'*C + A*C"]),
    ("Wi23", 2, (100, 1466, 1100, 2126), ["100X", "X1X0", "01X1", "1011"],
     ["B*D + A*C + B'*D'"]),
    ("Wi24", 2, (100, 1393, 1100, 2053), ["111X", "000X", "1X10", "1X00"],
     ["C'*D' + A'*C + B*C*D"]),
    ("Wi26", 3, (100, 330, 1700, 1410), ["0010", "0X10", "1011", "1001"],
     ["B'*C + A*C*D + A*B*C'"]),
]
#: discrepancias conocidas (``xfail`` estricto)
DISCREPAN: dict[str, str] = {}
#: el motor no lo lee: falla cerrado, con el motivo
SIN_SOPORTE: dict[str, str] = {}
#: resultado de la única pasada sin ajustar (2026-12-12) de los que cambiaron después
SIN_AJUSTAR = {
    "Sp26": "fallaba cerrado: «no se ve la rejilla del mapa» (rejilla gris y fina)",
    "Wi26": "fallaba cerrado: «no se ve la rejilla del mapa» (faltan trozos de líneas)",
}
#: convocatorias que se leen gracias a cambios hechos mirándolas (no son evidencia independiente)
AJUSTADOS = set(SIN_AJUSTAR)


def _exigido() -> bool:
    return "uw369" in os.environ.get("ACADEMICCORE_EXIGIR_EXTERNOS", "").split(",")


@pytest.fixture(scope="module")
def pagina():
    """Función ``(convocatoria, página) → PNG a 200 ppp``."""
    raiz = os.environ.get("ACADEMICCORE_UW_CSE369_DIR")
    falta = []
    if not raiz or not os.path.isdir(raiz):
        falta.append("ACADEMICCORE_UW_CSE369_DIR (los 18 PDF de enunciado de UW CSE 369)")
    if shutil.which("pdftoppm") is None:
        falta.append("pdftoppm (Poppler)")
    from academic_core.infrastructure import vision as V
    falta += V.disponibilidad()["falta"]
    if falta:
        if _exigido():
            pytest.fail("faltan: " + "; ".join(falta))
        pytest.skip("mapas oficiales UW CSE 369 NO verificados; faltan: " + "; ".join(falta))
    tmp = tempfile.mkdtemp(prefix="dl11-uw369k-")
    cache: dict = {}

    def leer(conv: str, pag: int) -> bytes:
        if (conv, pag) not in cache:
            pdf = os.path.join(raiz, f"CSE369-{conv}-Quiz1.pdf")
            with open(pdf, "rb") as fh:
                assert hashlib.sha256(fh.read()).hexdigest() == UW.SHA256[conv], pdf
            salida = os.path.join(tmp, f"{conv}-{pag}")
            subprocess.run(["pdftoppm", "-r", "200", "-f", str(pag), "-l", str(pag), "-png",
                            "-singlefile", pdf, salida], capture_output=True, check=True)
            with open(salida + ".png", "rb") as fh:
                cache[(conv, pag)] = fh.read()
        return cache[(conv, pag)]
    yield leer
    shutil.rmtree(tmp, ignore_errors=True)


def _marcas(c):
    if c[0] in DISCREPAN:
        return [pytest.mark.xfail(strict=True, reason=DISCREPAN[c[0]])]
    return []


@pytest.mark.parametrize("caso", [pytest.param(c, id=c[0]) for c in MAPAS
                                  if c[0] in SIN_SOPORTE])
def test_sin_soporte_falla_cerrado(caso, pagina):
    from academic_core.application.digital_lectura_imagen import leer_karnaugh
    conv, pag, zona, _celdas, _oficial = caso
    lec = leer_karnaugh(MIT._recorte(pagina(conv, pag), zona)).lectura
    assert lec.tabla is None and lec.error is not None


@pytest.mark.parametrize("caso", [pytest.param(c, id=c[0], marks=_marcas(c)) for c in MAPAS
                                  if c[0] not in SIN_SOPORTE])
def test_mapa_oficial_uw(caso, pagina):
    from academic_core.application import digital_lab
    from academic_core.application.digital_lectura_imagen import (
        leer_karnaugh,
        rejilla_karnaugh,
        texto_karnaugh,
    )
    conv, pag, zona, celdas, oficiales = caso
    lec = leer_karnaugh(MIT._recorte(pagina(conv, pag), zona)).lectura
    assert lec.tabla is not None, lec.error
    # lo leído, igual que lo impreso
    assert tuple(lec.columnas) == ("A", "B") and tuple(lec.filas) == ("C", "D"), (
        lec.columnas, lec.filas)
    cuerpo = ["".join(f[1:]) for f in rejilla_karnaugh(lec)[1:]]
    assert cuerpo == celdas, cuerpo
    # el motor resuelve: todas las sumas de productos mínimas del mapa leído
    soluciones = {MIT._terminos(parse_expr(s))
                  for s in digital_lab.karnaugh(texto_karnaugh(lec.tabla)).soluciones}
    for oficial in oficiales:
        assert MIT._terminos(parse_expr(oficial)) in soluciones, (oficial, soluciones)


def test_las_respuestas_oficiales_son_validas():
    """Sin imagen: cada respuesta oficial es una suma de productos de A, B, C y D y las
    alternativas de una misma clave tienen el mismo número de términos (comprobación de la
    transcripción, no del motor)."""
    for conv, _pag, _zona, _celdas, oficiales in MAPAS:
        tams = set()
        for oficial in oficiales:
            t = MIT._terminos(parse_expr(oficial))
            assert {v for termino in t for v, _ in termino} <= set("ABCD"), conv
            tams.add(len(t))
        assert len(tams) == 1, conv


def test_recuento_uw_karnaugh():
    n = len(MAPAS)
    sin = len(SIN_SOPORTE)
    mal = len(DISCREPAN)
    bien = n - sin - mal
    sin_ajuste = n - len(AJUSTADOS)
    texto = (f"mapas UW en el alcance {n}; coinciden {bien}; discrepan {mal}; "
             f"sin soporte {sin}; sin ajustar (antes de mirarlos) coincidían {sin_ajuste}")
    print(texto)
    assert set(DISCREPAN) | set(SIN_SOPORTE) <= {c[0] for c in MAPAS}
    assert AJUSTADOS <= {c[0] for c in MAPAS}
