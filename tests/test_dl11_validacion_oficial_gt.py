"""DL-11, regla 11 de AGENTS.md: expresiones, tablas de verdad y mapas de Karnaugh impresos en
exámenes de **Georgia Tech, ECE 2020 Fundamentals of Digital Design**, con su clave oficial.

Fuente: archivo público de exámenes y claves del curso
(``https://www.ece2020.ece.gatech.edu/new/data/<nombre>.pdf``; lista en ``exams.html``): 13
PDF de **enunciado** (Exam One y Final de Fa10, Fa18, Fa21, Sp09, Sp10, Sp12, Sp14, Sp19,
Sp22, Su13 y Su14, de cinco profesores distintos) con huella SHA-256 en ``SHA256``, y las
respuestas oficiales de sus claves (``…-sol``/``…-sl``, del mismo archivo). Necesita
``ACADEMICCORE_GT_ECE2020_DIR``, Tesseract, OpenCV y ``pdftoppm``; sin ellos se salta, salvo
que ``ACADEMICCORE_EXIGIR_EXTERNOS`` incluya ``gt2020``: entonces falla.

Qué transcribe la prueba (y nada más): la página del enunciado (``pdftoppm -r 150``) y el
recuadro, en píxeles, del objeto impreso (expresión, tabla o mapa con sus rótulos); qué pide
la pregunta (``forma``) y la respuesta de la clave oficial, con ``'`` por la raya de negación,
``*`` por el AND y todas las respuestas que da la clave cuando da varias («or»).

Qué hace el motor (entradas públicas): ``application.digital_lectura_imagen.leer_expresion``,
``leer_tabla`` o ``leer_karnaugh`` sobre los bytes PNG del recuadro, y luego
``application.digital_lab``:

- ``forma`` ``"sop"``/``"pos"`` (la pregunta pide la suma de productos o el producto de sumas
  mínimo): ``karnaugh(texto, forma).soluciones`` da **todas** las formas mínimas de lo leído y
  cada respuesta oficial tiene que estar entre ellas (mismos términos, sin importar el orden);
- ``forma`` ``"eq"`` (la clave da otra forma de la misma función: SOP/POS canónico de una
  tabla, la función de una red de interruptores o puertas a partir de su expresión):
  ``comprobar(lo leído, oficial).equivalentes`` tiene que ser verdadero. En las expresiones
  ``eq`` esto valida **la lectura** (que lo leído es la función impresa), no el diseño de la
  red de interruptores que pedía la pregunta.

Tolerancia: ninguna (lógica exacta).

Historia (regla de «una pasada antes de ajustar»): los 42 recortes se ejecutaron una vez, sin
tocar el motor, el 2026-12-12: **0 coincidían** (41 fallaban cerrado y 1 daba una lectura
equivocada marcada «revisar»). Todo lo que se lee después se lee gracias a cambios hechos
mirando estos exámenes (puntos «·» del AND, barras pegadas a la letra, subíndices del nombre,
tablas sin marco, mapas con llaves ``A``/``A'``…): **todos son casos ajustados**
(``AJUSTADOS``), no evidencia independiente del lector.

Lo que esto NO demuestra: otros cursos, fotos, escritura a mano o resoluciones; valida solo
estos 42 recortes, renderizados así.
"""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import tempfile

import pytest
import test_dl11_validacion_oficial as MIT

from academic_core.domain.digital.boolean import parse_expr

SHA256 = {
    "fa10-lw-e1": "948e50adfbc472935f84d0790bad0f3bb58dae8d96b660af1335b72c3cd02ccd",
    "fa10-lw-ef": "3389340c55f747459f0f727a1221ccccac04c07b2cb96854b0979783a9ac91bb",
    "fa18-kj-e1": "4435aedfb2955046eab16d8fec029471eee7c62b7f152e589527c36d774cda79",
    "fa21-kj-e1": "7124f796a674eeb1c43fdc573ddee08b6b967fae90dbbe066d4a2fda2d5c5c35",
    "fa21-kj-ef": "7d4a85787de5b1d22f97fcf9f6506d18f143f4dae9f4de21229a39f47875fc8c",
    "sp09-lw-e1": "f202bd4abf6a5edb75709a4402645f7b21668735724d4248cee38da749f61aa8",
    "sp10-lw-e1": "4074a19cdbbe3eacc6d81eabbd877714bab1253e2e1df6074bca7b0f9a50e37d",
    "sp12-lw-e1": "40578e7529b67c32ac0df37403d35c901b99912afc53b4d054dc8c59ea7d696d",
    "sp14-lw-e1": "29cec348e2e31a607b002fef0ccd6fc5d842403466558d429e45666046dcb7db",
    "sp19-lw-e1": "6a493255a9a3e6f3d887271981ae57a44109646eadb96523343d9d6805fc2c9d",
    "sp22-alc-e1": "3ff6c5d0631095dd41ab07c431929cc5d14a6dab37676894f765cbed91320d76",
    "su13-ho-e1": "d4bed98b3ad107a8ba7f3b99edb28e262c9d228800ecd459d24d7665af6b5975",
    "su14-ho-e1": "829362ce88011a6e2f83ad88b35d5f407bb07767916da5bf1052c720a8becf43",
}

# (caso, PDF, página, recuadro x0, y0, x1, y1 a 150 ppp, tipo e/t/k, forma, respuestas oficiales)
CASOS = [
    ('fa10-e1-OUTX', 'fa10-lw-e1', 3, (165, 465, 495, 540), 'e', 'eq', ["(A'+B')*C+(D+E')*F"]),
    ('fa10-e1-OUTY', 'fa10-lw-e1', 3, (157, 730, 506, 805), 'e', 'eq', ["(M+N'+P)*(Q+R')+S*T'"]),
    ('fa10-e1-P3A', 'fa10-lw-e1', 4, (345, 269, 931, 314), 'e', 'sop', ["A*B + A'*B'*C' + A'*C*D"]),
    ('fa10-e1-P3B', 'fa10-lw-e1', 4, (282, 888, 996, 933), 'e', 'pos', ["(B'+D)*(A'+D)*(C+D)*(A+C'+D')"]),
    ('sp09-e1-OutX', 'sp09-lw-e1', 4, (141, 459, 550, 537), 'e', 'eq', ["(A+B+C'*D'+E')*(F'+G*H)"]),
    ('sp09-e1-OutY', 'sp09-lw-e1', 4, (141, 686, 482, 764), 'e', 'eq', ["((A'+B)*C'+D)*(E+F)"]),
    ('sp09-e1-P4B', 'sp09-lw-e1', 5, (421, 865, 854, 919), 'e', 'sop', ["A*B + B*C' + A'*B'*D"]),
    ('sp10-e1-OutX', 'sp10-lw-e1', 4, (141, 417, 483, 494), 'e', 'eq', ["(A'+B)*(C'+D+E)*(F+G')"]),
    ('sp10-e1-OutY', 'sp10-lw-e1', 4, (141, 644, 501, 721), 'e', 'eq', ["(R'+S')*(M'+N+P')*(L+K'*J)"]),
    ('sp10-e1-P4B', 'sp10-lw-e1', 5, (230, 848, 1046, 893), 'e', 'pos', ["(B+C)*(C+D)*(A+B+D')"]),
    ('sp12-e1-OUTX', 'sp12-lw-e1', 3, (148, 491, 500, 566), 'e', 'eq', ["(A+B')*C'*(D+E')+F*G'"]),
    ('sp12-e1-OUTY', 'sp12-lw-e1', 3, (163, 753, 504, 828), 'e', 'eq', ["G*H'+(K+L*M)*(N'+P')"]),
    ('sp12-e1-P3A', 'sp12-lw-e1', 4, (347, 273, 931, 308), 'e', 'sop', ["A'*D' + C*D + A*B*D"]),
    ('sp12-e1-P3B', 'sp12-lw-e1', 4, (417, 887, 860, 921), 'e', 'pos', ["(C+D)*(B+C'+D')*(A'+B'+D')"]),
    ('sp14-e1-OutA', 'sp14-lw-e1', 4, (213, 276, 523, 324), 'e', 'eq', ["(A+B)*C'+D*(E*F'+G')"]),
    ('sp14-e1-P2C', 'sp14-lw-e1', 4, (462, 1077, 851, 1128), 'e', 'eq', ["(A+B+C)*(A+B'+C')*(A+B'+C)"]),
    ('sp14-e1-P4B', 'sp14-lw-e1', 7, (489, 843, 786, 914), 'e', 'pos', ["B'*(A+C)"]),
    ('sp19-e1-OutA', 'sp19-lw-e1', 4, (205, 280, 600, 335), 'e', 'eq', ["X'*(Y+(Z*W'))+P*(Q'+S)"]),
    ('sp19-e1-P2C', 'sp19-lw-e1', 4, (462, 1087, 852, 1126), 'e', 'eq', ["(A+B+C)*(A'+B+C')*(A'+B'+C)"]),
    ('sp19-e1-P4B', 'sp19-lw-e1', 7, (489, 885, 787, 946), 'e', 'pos', ["A'*(B'+C')"]),
    ('sp22-e1-OutA1', 'sp22-alc-e1', 5, (70, 410, 330, 475), 'e', 'eq', ["A'+B+C+D"]),
    ('sp22-e1-OutA2', 'sp22-alc-e1', 5, (70, 745, 480, 810), 'e', 'eq', ["(A*B')+(C+D'*E)*F+G'"]),
    ('sp22-e1-P2B', 'sp22-alc-e1', 5, (605, 840, 960, 895), 'e', 'eq', ["(A+B+C)*(A+B+C')*(A'+B'+C')"]),
    ('su13-e1-P4', 'su13-ho-e1', 5, (140, 270, 500, 325), 'e', 'sop', ["A*C' + B*C + B*D'"]),
    ('su13-e1-P6', 'su13-ho-e1', 6, (140, 840, 786, 965), 'e', 'pos', ["(A'+C')*(A+C)*(B+C')", "(A'+C')*(A+C)*(A+B)"]),
    ('fa10-e1-P2B', 'fa10-lw-e1', 3, (490, 885, 790, 1155), 't', 'eq', ["A*B'*C' + A*B*C' + A'*B'*C + A*B'*C + A'*B*C"]),
    ('fa18-e1-P5', 'fa18-kj-e1', 6, (75, 210, 385, 1090), 't', 'sop', ["A*B + C*D' + B*D' + A*D'"]),
    ('fa21-e1-P5', 'fa21-kj-e1', 6, (75, 210, 385, 1095), 't', 'sop', ["A'*D + B'*C' + B'*D' + A*B*C", "A'*D + B'*C' + B'*D' + B*C*D"]),
    ('fa21-ef-P1', 'fa21-kj-ef', 8, (75, 230, 385, 1115), 't', 'sop', ["B'*C + B*D + A'*B'", "B'*C + B*D + A'*D"]),
    ('sp09-e1-P3B', 'sp09-lw-e1', 4, (545, 865, 740, 1135), 't', 'sop', ["B'*C + A'*C + A*B*C'"]),
    ('sp10-e1-P3B', 'sp10-lw-e1', 4, (545, 790, 740, 1060), 't', 'eq', ["A'*B'*C' + A*B'*C' + A*B*C' + A'*B*C"]),
    ('sp12-e1-P2B', 'sp12-lw-e1', 3, (490, 908, 790, 1178), 't', 'eq', ["A'*B'*C' + A*B'*C' + A'*B*C' + A'*B'*C"]),
    ('sp14-e1-P2B', 'sp14-lw-e1', 4, (490, 607, 790, 877), 't', 'eq', ["A*B'*C' + A'*B*C' + A'*B'*C + A'*B*C + A*B*C"]),
    ('sp19-e1-P2B', 'sp19-lw-e1', 4, (465, 630, 800, 890), 't', 'eq', ["A'*B'*C' + A'*B*C' + A'*B*C + A*B*C' + A*B*C"]),
    ('su13-e1-P5', 'su13-ho-e1', 6, (140, 260, 320, 530), 't', 'eq', ["(A'+B+C)*(A'+B+C')*(A'+B'+C)*(A'+B'+C')"]),
    ('su14-e1-P5', 'su14-ho-e1', 5, (140, 285, 320, 555), 't', 'eq', ["A'*B'*C' + A'*B*C' + A*B'*C'"]),
    ('sp09-e1-P4A', 'sp09-lw-e1', 5, (165, 295, 600, 735), 'k', 'pos', ["(B'+D)*(B'+C)*(C+D)*(B+C'+D')"]),
    ('sp10-e1-P4A', 'sp10-lw-e1', 5, (150, 290, 600, 745), 'k', 'sop', ["A*C + A'*C'*D' + A*B*D'", "A*C + A'*C'*D' + B*C'*D'"]),
    ('sp14-e1-P4A', 'sp14-lw-e1', 7, (180, 300, 560, 690), 'k', 'sop', ["A'*C' + A*C + A'*B", "A'*C' + A*C + B*C"]),
    ('sp19-e1-P4A', 'sp19-lw-e1', 7, (150, 295, 600, 745), 'k', 'sop', ["A'*D' + A*B' + A*C*D"]),
    ('sp22-e1-P5B', 'sp22-alc-e1', 8, (60, 990, 580, 1440), 'k', 'pos', ["D'*(A'+C')"]),
    ('fa10-ef-P1B', 'fa10-lw-ef', 2, (460, 480, 790, 720), 'k', 'pos', ["(A'+C)*(B+C')"]),
]
#: discrepancias conocidas (``xfail`` estricto); todas tienen que salir marcadas «revisar»
DISCREPAN = {
    "sp10-e1-OutY": "el OCR lee la P como D (la lectura sale marcada «revisar»)",
    "sp19-e1-OutA": "el OCR lee la P como D (la lectura sale marcada «revisar»)",
    "sp22-e1-OutA2": "la estructura leída no es la impresa (la lectura sale marcada «revisar»)",
}
#: el motor no lo lee: falla cerrado, con el motivo
SIN_SOPORTE = {
    "sp12-e1-P3A": "el subrayado toca las letras: se ve un solo símbolo",
    "su13-e1-P6": "el OCR lee un carácter más de los símbolos que hay: no se sitúan las barras",
}
#: resultado de la única pasada sin ajustar (2026-12-12): ninguno coincidía
PRIMERA_PASADA_COINCIDEN = 0
#: todos se leen gracias a cambios hechos mirándolos (no son evidencia independiente)
AJUSTADOS = {c[0] for c in CASOS}


def _exigido() -> bool:
    return "gt2020" in os.environ.get("ACADEMICCORE_EXIGIR_EXTERNOS", "").split(",")


@pytest.fixture(scope="module")
def pagina():
    """Función ``(PDF, página) → PNG a 150 ppp``."""
    raiz = os.environ.get("ACADEMICCORE_GT_ECE2020_DIR")
    falta = []
    if not raiz or not os.path.isdir(raiz):
        falta.append("ACADEMICCORE_GT_ECE2020_DIR (los 13 PDF de enunciado de GT ECE 2020)")
    if shutil.which("pdftoppm") is None:
        falta.append("pdftoppm (Poppler)")
    from academic_core.infrastructure import vision as V
    falta += V.disponibilidad()["falta"]
    if falta:
        if _exigido():
            pytest.fail("faltan: " + "; ".join(falta))
        pytest.skip("exámenes oficiales GT ECE 2020 NO verificados; faltan: " + "; ".join(falta))
    tmp = tempfile.mkdtemp(prefix="dl11-gt2020-")
    cache: dict = {}

    def leer(nombre: str, pag: int) -> bytes:
        if (nombre, pag) not in cache:
            pdf = os.path.join(raiz, f"{nombre}.pdf")
            with open(pdf, "rb") as fh:
                assert hashlib.sha256(fh.read()).hexdigest() == SHA256[nombre], pdf
            salida = os.path.join(tmp, f"{nombre}-{pag}")
            subprocess.run(["pdftoppm", "-r", "150", "-f", str(pag), "-l", str(pag), "-png",
                            "-singlefile", pdf, salida], capture_output=True, check=True)
            with open(salida + ".png", "rb") as fh:
                cache[(nombre, pag)] = fh.read()
        return cache[(nombre, pag)]
    yield leer
    shutil.rmtree(tmp, ignore_errors=True)


def _terminos(e, forma: str) -> frozenset:
    """Suma de productos (o producto de sumas) como conjunto de términos, cada uno conjunto de
    literales: solo para comparar sin que importe el orden. No resuelve nada."""
    from academic_core.domain.digital.boolean.expr import And, Not, Or, Var
    fuera, dentro = (Or, And) if forma == "sop" else (And, Or)

    def lit(x):
        if isinstance(x, Var):
            return (x.name, True)
        assert isinstance(x, Not) and isinstance(x.arg, Var), x
        return (x.arg.name, False)
    terminos = e.args if isinstance(e, fuera) else (e,)
    return frozenset(frozenset(lit(x) for x in (t.args if isinstance(t, dentro) else (t,)))
                     for t in terminos)


def _leer(caso, pagina):
    """Lo que lee el motor: ``(texto para digital_lab o None, lectura)``."""
    from academic_core.application import digital_lectura_imagen as LI
    from academic_core.domain.digital.boolean import to_text
    _id, pdf, pag, zona, tipo, _forma, _ofs = caso
    png = MIT._recorte(pagina(pdf, pag), zona)
    if tipo == "e":
        lec = LI.leer_expresion(png).lectura
        return (None if lec.expr is None else to_text(lec.expr)), lec
    lec = (LI.leer_tabla(png) if tipo == "t" else LI.leer_karnaugh(png)).lectura
    if lec.tabla is None:
        return None, lec
    return (LI.texto_karnaugh(lec.tabla, 0) if tipo == "t" else LI.texto_karnaugh(lec.tabla)), lec


def _coincide(texto: str, forma: str, oficiales) -> bool:
    from academic_core.application import digital_lab
    if forma == "eq":
        return all(digital_lab.comprobar(texto, o).equivalentes for o in oficiales)
    soluciones = {_terminos(parse_expr(s), forma)
                  for s in digital_lab.karnaugh(texto, forma).soluciones}
    return all(_terminos(parse_expr(o), forma) in soluciones for o in oficiales)


def _marcas(c):
    if c[0] in DISCREPAN:
        return [pytest.mark.xfail(strict=True, reason=DISCREPAN[c[0]])]
    return []


@pytest.mark.parametrize("caso", [pytest.param(c, id=c[0]) for c in CASOS
                                  if c[0] in SIN_SOPORTE])
def test_sin_soporte_falla_cerrado(caso, pagina):
    texto, lec = _leer(caso, pagina)
    assert texto is None and lec.error is not None


@pytest.mark.parametrize("caso", [pytest.param(c, id=c[0], marks=_marcas(c)) for c in CASOS
                                  if c[0] not in SIN_SOPORTE])
def test_caso_oficial_gt(caso, pagina):
    texto, lec = _leer(caso, pagina)
    assert texto is not None, lec.error
    assert _coincide(texto, caso[5], caso[6]), (texto, caso[6])


@pytest.mark.parametrize("caso", [pytest.param(c, id=c[0]) for c in CASOS
                                  if c[0] in DISCREPAN])
def test_las_discrepancias_no_son_silenciosas(caso, pagina):
    """Lo que se lee mal sale marcado «revisar» (no hay lectura equivocada silenciosa)."""
    texto, lec = _leer(caso, pagina)
    assert texto is not None and lec.revisar, (texto, lec.revisar)


def test_las_respuestas_oficiales_son_validas():
    """Sin imagen: cada respuesta oficial se analiza, las de forma ``sop``/``pos`` están en esa
    forma y las alternativas de una misma clave tienen el mismo número de términos
    (comprobación de la transcripción, no del motor)."""
    from academic_core.application import digital_lab
    vistos = set()
    for id_, pdf, _pag, zona, tipo, forma, oficiales in CASOS:
        assert id_ not in vistos and pdf in SHA256 and tipo in "etk", id_
        assert forma in ("sop", "pos", "eq") and oficiales, id_
        assert zona[0] < zona[2] and zona[1] < zona[3], id_
        vistos.add(id_)
        tams = set()
        for oficial in oficiales:
            e = parse_expr(oficial)
            if forma != "eq":
                tams.add(len(_terminos(e, forma)))
        assert len(tams) <= 1, id_
        for a in oficiales[1:]:   # dos respuestas de una clave: la misma función o no
            assert forma != "eq" or digital_lab.comprobar(oficiales[0], a).equivalentes, id_


def test_recuento_gt():
    n = len(CASOS)
    sin = len(SIN_SOPORTE)
    mal = len(DISCREPAN)
    bien = n - sin - mal
    por_tipo = {t: sum(1 for c in CASOS if c[4] == t and c[0] not in DISCREPAN
                       and c[0] not in SIN_SOPORTE) for t in "etk"}
    total = {t: sum(1 for c in CASOS if c[4] == t) for t in "etk"}
    texto = (f"casos GT ECE 2020 en el alcance {n}; coinciden {bien} (expresiones "
             f"{por_tipo['e']}/{total['e']}, tablas {por_tipo['t']}/{total['t']}, mapas "
             f"{por_tipo['k']}/{total['k']}); discrepan {mal}; sin soporte {sin}; "
             f"ajustados {len(AJUSTADOS)}; sin ajustar coincidían {PRIMERA_PASADA_COINCIDEN}")
    print(texto)
    assert set(DISCREPAN) | set(SIN_SOPORTE) <= {c[0] for c in CASOS}
    assert not set(DISCREPAN) & set(SIN_SOPORTE)
    assert AJUSTADOS == {c[0] for c in CASOS}
    assert (n, bien, mal, sin) == (42, 37, 3, 2)
    assert {c[1] for c in CASOS} == set(SHA256)
