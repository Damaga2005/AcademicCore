"""DL-11, regla 11 de AGENTS.md: tablas de verdad impresas de exámenes con solución oficial.

Fuente: University of Washington, **CSE 369 Introduction to Digital Design**, banco de
exámenes, **Quiz 2**, pregunta 2.B («Complete the circuit diagram below using minimal logic
based on the truth table shown below»), 17 convocatorias de 2016 a 2026 (Wi26 no tiene Quiz 2
en el banco). Los PDF son material del curso (no se versionan): se descargan de
``https://courses.cs.washington.edu/courses/cse369/quiz_bank/quiz2/CSE369-<conv>-Quiz2.pdf``
y la prueba comprueba su SHA-256. Necesita el directorio con los 17 PDF de enunciado en
``ACADEMICCORE_UW_CSE369_Q2_DIR``, Tesseract, OpenCV y ``pdftoppm``; sin ellos se salta, salvo
que ``ACADEMICCORE_EXIGIR_EXTERNOS`` incluya ``uw369q2``: entonces falla.

Qué transcribe la prueba (y nada más):
- dónde está la tabla: el recuadro (en píxeles) de la página 3 (4 en Sp26) del enunciado
  renderizada con ``pdftoppm -r 200``;
- la tabla tal como está impresa (nombres de columna y columnas de salida, filas en orden
  000…111), para comprobar la lectura;
- la respuesta oficial de la solución (``-soln.pdf``: expresiones mínimas de cada salida,
  escritas a mano o tecleadas junto a los mapas; en Sp26 solo hay lazos dibujados en los
  mapas y se transcriben los términos de los lazos), con ``'`` por la raya y ``*`` por el AND,
  con los nombres impresos.

Qué hace el motor (entradas públicas): ``application.digital_lectura_imagen.leer_tabla`` sobre
los bytes PNG del recuadro (lee la tabla; los nombres que no valen como variable, como ``PS``
o ``In1``, los cambia por letras y dice cuáles en ``renombres``) y
``application.digital_lab.karnaugh`` sobre cada salida (``texto_karnaugh``), que da **todas**
las sumas de productos mínimas. La prueba solo traduce los nombres de la respuesta oficial con
los ``renombres`` que da el motor y exige que esté entre esas soluciones (mismos términos).
Tolerancia: ninguna (lógica exacta).

Conjunto **reservado y después ajustado**: se ejecutó una vez antes de tocar nada
(2026-12-12): **0 de 17**, todas fallaban cerradas (los nombres ``PS``, ``In₁``… no valen como
variable y el subíndice se leía «i», «j», «o», «;»). Los dos cambios que siguieron (nombres de
varias letras → letras, con aviso; subíndices leídos aparte) se hicieron **mirando estas
tablas**: lo que coincide ahora no es evidencia independiente.

Lo que esto NO demuestra: otros autores, estilos, fotos o manuscritos; tablas de un solo curso,
todas de 3 entradas y 2–3 salidas, a 200 ppp y recortadas a mano.
"""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import subprocess
import tempfile

import pytest
import test_dl11_validacion_oficial as MIT

from academic_core.domain.digital.boolean import parse_expr

#: convocatoria → SHA-256 del PDF de enunciado ``CSE369-<conv>-Quiz2.pdf``
SHA256 = {
    "Au16": "30147da6de80356ac662a069ede8192374c3edd4570202689d2b09d4cb872b6d",
    "Au20": "f00db2448766429bd0c3daa035e7c988e5317494b82dc32e836cbe75b9a07db0",
    "Sp17": "ec1ea796d86f8857c8dd84fc8579ad64f892014f1fec4b1264611f0551e0c8c6",
    "Sp18": "d16f1a712cbf4f0740d2cbcfa4c78ce35c3b99685a15e0c06b0bd8e0e7f3a3af",
    "Sp19": "4b7a51abc47e907aa599f5971f895ac978fd2145d96a85e14fe969b9b15e097f",
    "Sp20": "badd0c4289b5d19e13df7fdd72024de1438bc15f59a452d21bd48929b8604180",
    "Sp21": "221c94d51f0491a18d7b4919901afdaba96fa5c7dc947b6862ed06eb4ca8e559",
    "Sp22": "39bc42e1828bbc6d05c00fa68012b23ee07ab6e170c8142f43488f8d07b75597",
    "Sp23": "3c253f0209a0545c2fdbc50ef3b30557742e465c6247f721a89c9c26e3a31086",
    "Sp24": "8dce03fa0aa9bddcbfdd3d9e6146d9babe43ad5d5ff37caf926c8083712c72f8",
    "Sp26": "87716759d98d610a409e22b9a4e43516a8c6045805b61448dfbbf33cbb2a89c7",
    "Wi17": "1eb28d7834bad9d9461a91aff00a1ca277df4cb6fda0b9520c9723a8e8151919",
    "Wi18": "9fef7e1daba7e019ec47215dc406aed4cbafc8ecdba3699822dff121b3d79611",
    "Wi20": "9d3b52b9a7a5ef825004744f8e1a533cbc03a010328e2b86966e912847d85c35",
    "Wi22": "8faf33d046780eb060eefd695a029c17e8ac3033632a22084a99bcad09038862",
    "Wi23": "b36d4f6017647e6f23f5557c7a7968c184117b96e5d0706ae1243dc8aca6d3ed",
    "Wi24": "197f04c258e39e4ab34fac139de1483747e5872d66fd63a2774ff1680b989531",
}

_E3 = ("PS", "In1", "In0")
# (convocatoria, página, recuadro a 200 ppp, entradas impresas,
#  {salida impresa: (columna 000…111, respuesta oficial)})
TABLAS = [
    ("Au16", 3, (280, 983, 800, 1453), ("PS1", "PS0", "In"), {
        "NS1": ("000110XX", "PS1*In' + PS0*In"),
        "NS0": ("100000XX", "PS1'*PS0'*In'"),
        "Out": ("000110XX", "PS1*In' + PS0*In")}),
    ("Au20", 3, (280, 948, 800, 1418), _E3, {
        "NS": ("101XX011", "In1 + In0'"), "Out": ("110XX011", "PS'*In1' + PS*In1")}),
    ("Sp17", 3, (280, 983, 800, 1453), _E3, {
        "NS": ("10X100X1", "In1 + In0'*PS'"), "Out": ("11X110X0", "PS' + In0'")}),
    ("Sp18", 3, (280, 983, 800, 1453), _E3, {
        "NS": ("0X011X01", "In0 + PS*In1'"), "Out": ("0X100X00", "PS'*In1*In0'")}),
    ("Sp19", 3, (280, 983, 800, 1453), _E3, {
        "NS": ("X111X010", "PS' + In0'"), "Out": ("X000X001", "PS*In1*In0")}),
    ("Sp20", 3, (280, 903, 800, 1373), _E3, {
        "NS": ("0X0111X0", "PS*In1' + PS'*In0"), "Out": ("X001X000", "PS'*In1*In0")}),
    ("Sp21", 3, (280, 864, 800, 1334), _E3, {
        "NS": ("011X011X", "In1 + In0"), "Out": ("100X100X", "In1'*In0'")}),
    ("Sp22", 3, (280, 1001, 800, 1471), _E3, {
        "NS": ("10100101", "PS'*In0' + PS*In0"), "Out": ("X010X0X0", "In0'")}),
    ("Sp23", 3, (280, 926, 800, 1396), _E3, {
        "NS": ("0X001X10", "PS*In0'"), "Out": ("1X000X01", "PS'*In1' + PS*In0")}),
    ("Sp24", 3, (280, 873, 800, 1343), _E3, {
        "NS": ("10X0X110", "In0' + PS*In1'"), "Out": ("01X0X000", "PS'*In1'*In0")}),
    ("Sp26", 4, (280, 871, 800, 1341), _E3, {
        "NS": ("11110011", "PS' + In1"), "Out": ("01011010", "PS'*In0 + PS*In0'")}),
    ("Wi17", 3, (280, 983, 800, 1453), _E3, {
        "NS": ("010X011X", "In0 + PS*In1"), "Out": ("110X110X", "In1'")}),
    ("Wi18", 3, (280, 983, 800, 1453), _E3, {
        "NS": ("X010X010", "In0'"), "Out": ("X001X111", "PS + In1*In0")}),
    ("Wi20", 3, (280, 947, 800, 1417), _E3, {
        "NS": ("010X101X", "PS*In0' + PS'*In0"), "Out": ("010X111X", "PS + In0")}),
    ("Wi22", 3, (280, 948, 800, 1418), _E3, {
        "NS": ("101XX011", "In1 + In0'"), "Out": ("110XX011", "PS'*In1' + PS*In1")}),
    ("Wi23", 3, (280, 943, 800, 1413), _E3, {
        "NS": ("01001XX1", "PS + In1'*In0"), "Out": ("0X0101XX", "In0")}),
    ("Wi24", 3, (280, 857, 800, 1327), _E3, {
        "NS": ("X111X010", "PS' + In0'"), "Out": ("X00XX101", "PS*In0")}),
]
#: discrepancias conocidas (``xfail`` estricto)
DISCREPAN: dict[str, str] = {}
#: el motor no la lee: falla cerrado, con el motivo
SIN_SOPORTE: dict[str, str] = {}
#: única pasada antes de ajustar nada (2026-12-12): las 17 fallaban cerradas
PRIMERA_PASADA_COINCIDEN = 0

_NOMBRE = re.compile(r"[A-Za-z][A-Za-z0-9]*")


def _exigido() -> bool:
    return "uw369q2" in os.environ.get("ACADEMICCORE_EXIGIR_EXTERNOS", "").split(",")


@pytest.fixture(scope="module")
def pagina():
    """Función ``(convocatoria, página) → PNG a 200 ppp``."""
    raiz = os.environ.get("ACADEMICCORE_UW_CSE369_Q2_DIR")
    falta = []
    if not raiz or not os.path.isdir(raiz):
        falta.append("ACADEMICCORE_UW_CSE369_Q2_DIR (los 17 PDF de enunciado del Quiz 2)")
    if shutil.which("pdftoppm") is None:
        falta.append("pdftoppm (Poppler)")
    from academic_core.infrastructure import vision as V
    falta += V.disponibilidad()["falta"]
    if falta:
        if _exigido():
            pytest.fail("faltan: " + "; ".join(falta))
        pytest.skip("tablas oficiales UW CSE 369 NO verificadas; faltan: " + "; ".join(falta))
    tmp = tempfile.mkdtemp(prefix="dl11-uw369t-")
    cache: dict = {}

    def leer(conv: str, pag: int) -> bytes:
        if (conv, pag) not in cache:
            pdf = os.path.join(raiz, f"CSE369-{conv}-Quiz2.pdf")
            with open(pdf, "rb") as fh:
                assert hashlib.sha256(fh.read()).hexdigest() == SHA256[conv], pdf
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


@pytest.mark.parametrize("caso", [pytest.param(c, id=c[0]) for c in TABLAS
                                  if c[0] in SIN_SOPORTE])
def test_sin_soporte_falla_cerrado(caso, pagina):
    from academic_core.application.digital_lectura_imagen import leer_tabla
    conv, pag, zona, _ent, _sal = caso
    lec = leer_tabla(MIT._recorte(pagina(conv, pag), zona)).lectura
    assert lec.tabla is None and lec.error is not None


@pytest.mark.parametrize("caso", [pytest.param(c, id=c[0], marks=_marcas(c)) for c in TABLAS
                                  if c[0] not in SIN_SOPORTE])
def test_tabla_oficial_uw(caso, pagina):
    from academic_core.application import digital_lab
    from academic_core.application.digital_lectura_imagen import (
        leer_tabla,
        texto_karnaugh,
    )
    conv, pag, zona, entradas, salidas = caso
    lec = leer_tabla(MIT._recorte(pagina(conv, pag), zona)).lectura
    assert lec.tabla is not None, lec.error
    letra = dict(lec.renombres)
    nombre = {v: k for k, v in letra.items()}
    # lo leído, igual que lo impreso (nombres y columnas)
    assert tuple(nombre.get(x, x) for x in lec.entradas) == entradas, lec.entradas
    assert tuple(nombre.get(x, x) for x in lec.salidas) == tuple(salidas), lec.salidas
    assert lec.revisar                 # nombres cambiados: siempre sale para revisar
    t = lec.tabla
    for impresa, (columna, oficial) in salidas.items():
        s = letra.get(impresa, impresa)
        leida = "".join({None: "X", 0: "0", 1: "1"}[t.value(i, s)] for i in range(8))
        assert leida == columna, (impresa, leida)
        # el motor resuelve: todas las sumas de productos mínimas de esa salida
        soluciones = {MIT._terminos(parse_expr(x))
                      for x in digital_lab.karnaugh(texto_karnaugh(t, s)).soluciones}
        traducida = _NOMBRE.sub(lambda m: letra.get(m.group(0), m.group(0)), oficial)
        assert MIT._terminos(parse_expr(traducida)) in soluciones, (impresa, oficial, soluciones)


def test_las_respuestas_oficiales_cuadran_con_la_tabla_impresa():
    """Sin imagen ni motor: comprueba la **transcripción** (cada respuesta oficial vale 1 donde
    la tabla impresa dice 1 y 0 donde dice 0). No resuelve nada."""
    import itertools

    from academic_core.domain.digital.boolean.expr import evaluate
    for conv, _pag, _zona, entradas, salidas in TABLAS:
        letras = dict(zip(entradas, "PQR"))
        for impresa, (columna, oficial) in salidas.items():
            e = parse_expr(_NOMBRE.sub(lambda m, d=letras: d[m.group(0)], oficial))
            for i, bits in enumerate(itertools.product((0, 1), repeat=3)):
                v = int(evaluate(e, dict(zip("PQR", bits))))
                assert columna[i] == "X" or int(columna[i]) == v, (conv, impresa, bits)


def test_recuento_uw_tablas():
    n = len(TABLAS)
    sin, mal = len(SIN_SOPORTE), len(DISCREPAN)
    print(f"tablas UW Quiz 2 en el alcance {n}; coinciden {n - sin - mal}; discrepan {mal}; "
          f"sin soporte {sin}; primera pasada sin ajustar: coincidían {PRIMERA_PASADA_COINCIDEN}")
    assert set(DISCREPAN) | set(SIN_SOPORTE) <= {c[0] for c in TABLAS}
