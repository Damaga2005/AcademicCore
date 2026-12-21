"""DL-11, regla 11 de AGENTS.md: reservado 6, casos nuevos; primera pasada sin ajustar y
después **ajustados**.

Se buscaron **después** de ajustar el lector con el reservado 5
(``test_dl11_validacion_oficial_reservado5.py``) y se pasaron por el motor una vez, el
2026-12-12, sin tocarlo después (resultado en ``docs/labs/DIGITAL_DL11_MATRIX.md`` §3.14).
Una universidad que no estaba en ningún reservado; ninguno de estos ejercicios se había mirado
antes.

Fuentes (no se versionan; huellas en ``SHA256``): KTH Royal Institute of Technology, IE1204
Digital Design, cuatro exámenes con su solución publicada por el curso (el enunciado va en
negro y la solución en rojo; en los exámenes de 2025 el mapa del enunciado ya viene relleno en
rojo, que es la respuesta del apartado «dibuja el mapa» y la entrada del apartado «simplifica»):
- 2021-01-12 (``ie1204-2021-01-12-solutions.pdf``): 5) tabla de verdad → POS
  ``(B + C')(A' + B' + C)``; 6) mapa con ``x`` (indiferentes) → POS ``(A + C)(B' + D)(A' + C')``;
  17) esquema de puertas → ``AD + AB``;
- 2021-04-07 (``ie1204-exam-2021-04-07-solutions.pdf``): 5) tabla → POS
  ``(A + B + C')(A' + B + C)(A' + B' + C')``; 6) mapa con ``x`` → SOP ``B'D' + ABD`` y POS
  ``(B + D')(A + B')(B' + D)``; 17) esquema → ``B'D' + BD``;
- 2025-01-09 (``ie1204-exam-2025-01-09-extended-solutions.pdf``): 17) esquema con un MUX →
  ``A'B' + A'C'D' + B'D' + A'CD + ABD``; 17) su mapa → esa SOP (la solución dice que también
  vale con ``BCD`` en lugar de ``A'CD``) y la POS
  ``(A + B' + C + D')(B' + C' + D)(A' + B + D')(A' + B' + D)``; 18) mapa → SOP
  ``B'D' + C'D' + A'BD + AB'`` y POS ``(A + B + D')(B' + C' + D)(A' + B' + D')``; 18) la misma
  función como tabla de verdad → esa SOP;
- 2025-04-25 (``ie1204-exam-2025-04-25-extended-solutions.pdf``): 17) esquema con un MUX →
  ``A'BD + AB'D + AC'D`` (o ``… + BC'D``); 17) su mapa → esa SOP y la POS
  ``(A + B)·D·(A' + B' + C')``; 18) mapa → SOP ``A'C' + CD + BD + AB'D'`` y POS
  ``(A + C' + D)(A' + B + C + D')(A' + B' + D)``; 18) tabla → esa SOP.

Excluido, con motivo: los problemas 4 (transistores CMOS: el motor no lee transistores), 6 y 7
de 2025 (MUX ↔ mapa: piden un circuito MSI), 18 de 2021 (el enunciado es una frase, no una
tabla ni un mapa) y 19 (máquina de estados).

Notación: la lectura, la comparación y el fallo cerrado son los del reservado 4
(``R4._leer``, ``R4._coincide``) y, para las tablas de verdad, los del reservado GT
(``GT._leer``): la SOP o POS oficial tiene que estar entre las mínimas que da el motor con lo
leído; un esquema tiene que dar una expresión equivalente. Necesita los 4 PDF en
``ACADEMICCORE_DL11_RESERVADO6_DIR``, Tesseract, OpenCV y ``pdftoppm``; sin ellos se salta,
salvo que ``ACADEMICCORE_EXIGIR_EXTERNOS`` incluya ``reservado6``. Tolerancia: ninguna.

Resultado de la única pasada sin ajustar: 2 coinciden (las dos tablas de 3 variables), 0
discrepan y 17 fallan cerradas (``SIN_AJUSTAR``). Después, a petición del usuario, el motor se
**ajustó con estos casos** (``ESTADO``: 16 coinciden, 0 discrepan, 3 sin soporte; en una
segunda ronda, el multiplexor 2:1 de Logisim leído como puertas, el arco trasero de la XOR
con el fondo casi recto y el círculo de salida con su texto mal leído: 18 coinciden, 1 sin
soporte): desde entonces cuentan como ajustados (``AJUSTADOS``) y no hay ninguna medida sin
ajustar posterior.

Lo que esto NO demuestra: 19 casos de un solo curso (los mismos tipos de figura en los cuatro
exámenes) no son una muestra representativa; miden solo estos recortes, renderizados a 150 ppp.
"""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import tempfile

import pytest
import test_dl11_validacion_oficial_gt as GT
import test_dl11_validacion_oficial_reservado4 as R4

E21A = "ie1204-2021-01-12-solutions.pdf"
E21B = "ie1204-exam-2021-04-07-solutions.pdf"
E25A = "ie1204-exam-2025-01-09-extended-solutions.pdf"
E25B = "ie1204-exam-2025-04-25-extended-solutions.pdf"
SHA256 = {
    E21A: "6bd489807b88374502665bdfbe9b4661a8b9a7f1c339bc32514725418c7192c0",
    E21B: "24da12070ef8c7fc954911cf34d1d236692a629b701b64258c62add4cef79f2d",
    E25A: "ddbe761e15d80bb024b6ec0dc1645187ef33386abc92c53ad06c65b432a6ebb5",
    E25B: "1bbc5a3fc5b0e32f88d956f8f3156e680af03cfd216f31c1d5d6018c6f1cca27",
}
TABLA_21 = (185, 267, 583, 630)
MAPA_21 = (106, 325, 548, 784)
MAPA_17 = (106, 852, 548, 1311)

#: (id, pdf, página, recuadro a 150 ppp, tipo, forma, respuestas oficiales)
CASOS = [
    ("kth-ie1204-2021-01-12-P5", E21A, 3, TABLA_21, "t", "pos", ["(B + C')*(A' + B' + C)"]),
    ("kth-ie1204-2021-01-12-P6", E21A, 4, MAPA_21, "k", "pos", ["(A + C)*(B' + D)*(A' + C')"]),
    ("kth-ie1204-2021-01-12-P17", E21A, 5, (110, 600, 610, 950), "s", "eq", ["A*D + A*B"]),
    ("kth-ie1204-2021-04-07-P5", E21B, 3, TABLA_21, "t", "pos",
     ["(A + B + C')*(A' + B + C)*(A' + B' + C')"]),
    ("kth-ie1204-2021-04-07-P6-sop", E21B, 4, MAPA_21, "k", "sop", ["B'*D' + A*B*D"]),
    ("kth-ie1204-2021-04-07-P6-pos", E21B, 4, MAPA_21, "k", "pos",
     ["(B + D')*(A + B')*(B' + D)"]),
    ("kth-ie1204-2021-04-07-P17", E21B, 5, (110, 600, 690, 1320), "s", "eq", ["B'*D' + B*D"]),
    ("kth-ie1204-2025-01-09-P17", E25A, 10, (110, 575, 670, 840), "s", "eq",
     ["A'*B' + A'*C'*D' + B'*D' + A'*C*D + A*B*D"]),
    ("kth-ie1204-2025-01-09-P17-sop", E25A, 10, MAPA_17, "k", "sop",
     ["A'*B' + A'*C'*D' + B'*D' + A'*C*D + A*B*D", "A'*B' + A'*C'*D' + B'*D' + B*C*D + A*B*D"]),
    ("kth-ie1204-2025-01-09-P17-pos", E25A, 10, MAPA_17, "k", "pos",
     ["(A + B' + C + D')*(B' + C' + D)*(A' + B + D')*(A' + B' + D)"]),
    ("kth-ie1204-2025-01-09-P18-sop", E25A, 12, (106, 656, 548, 1115), "k", "sop",
     ["B'*D' + C'*D' + A'*B*D + A*B'"]),
    ("kth-ie1204-2025-01-09-P18-pos", E25A, 12, (106, 656, 548, 1115), "k", "pos",
     ["(A + B + D')*(B' + C' + D)*(A' + B' + D')"]),
    ("kth-ie1204-2025-01-09-P18-tabla", E25A, 12, (784, 658, 1047, 1194), "t", "sop",
     ["B'*D' + C'*D' + A'*B*D + A*B'"]),
    ("kth-ie1204-2025-04-25-P17", E25B, 10, (110, 580, 740, 840), "s", "eq",
     ["A'*B*D + A*B'*D + A*C'*D"]),
    ("kth-ie1204-2025-04-25-P17-sop", E25B, 10, MAPA_17, "k", "sop",
     ["A'*B*D + A*B'*D + A*C'*D", "A'*B*D + A*B'*D + B*C'*D"]),
    ("kth-ie1204-2025-04-25-P17-pos", E25B, 10, MAPA_17, "k", "pos", ["(A + B)*D*(A' + B' + C')"]),
    ("kth-ie1204-2025-04-25-P18-sop", E25B, 12, (106, 663, 548, 1122), "k", "sop",
     ["A'*C' + C*D + B*D + A*B'*D'"]),
    ("kth-ie1204-2025-04-25-P18-pos", E25B, 12, (106, 663, 548, 1122), "k", "pos",
     ["(A + C' + D)*(A' + B + C + D')*(A' + B' + D)"]),
    ("kth-ie1204-2025-04-25-P18-tabla", E25B, 12, (790, 673, 1053, 1209), "t", "sop",
     ["A'*C' + C*D + B*D + A*B'*D'"]),
]

#: primera (y única) pasada sin ajustar, 2026-12-12; lo que dijo el motor, en el comentario
SIN_AJUSTAR = {
    "kth-ie1204-2021-01-12-P5": "coincide",  # Y(A,B,C) = Σm(0,2,3,4,7)
    "kth-ie1204-2021-01-12-P6": "sin_soporte",  # rótulos del mapa: «2 letras … hay 0»
    "kth-ie1204-2021-01-12-P17": "sin_soporte", # el nombre «x1» está dos veces
    "kth-ie1204-2021-04-07-P5": "coincide",  # Y(A,B,C) = Σm(0,2,3,5,6)
    "kth-ie1204-2021-04-07-P6-sop": "sin_soporte",  # rótulos del mapa: «2 letras … hay 0»
    "kth-ie1204-2021-04-07-P6-pos": "sin_soporte",  # rótulos del mapa: «2 letras … hay 0»
    "kth-ie1204-2021-04-07-P17": "sin_soporte", # rectángulo de (13, 290): ni puerta ni nombre
    "kth-ie1204-2025-01-09-P17": "sin_soporte", # el nombre «x1» está dos veces
    "kth-ie1204-2025-01-09-P17-sop": "sin_soporte",  # rótulos del mapa: «2 letras … hay 0»
    "kth-ie1204-2025-01-09-P17-pos": "sin_soporte",  # rótulos del mapa: «2 letras … hay 0»
    "kth-ie1204-2025-01-09-P18-sop": "sin_soporte",  # rótulos del mapa: «2 letras … hay 0»
    "kth-ie1204-2025-01-09-P18-pos": "sin_soporte",  # rótulos del mapa: «2 letras … hay 0»
    "kth-ie1204-2025-01-09-P18-tabla": "sin_soporte", # fila 1, columna i: celda vacía
    "kth-ie1204-2025-04-25-P17": "sin_soporte", # el nombre «x1» está dos veces
    "kth-ie1204-2025-04-25-P17-sop": "sin_soporte",  # rótulos del mapa: «2 letras … hay 0»
    "kth-ie1204-2025-04-25-P17-pos": "sin_soporte",  # rótulos del mapa: «2 letras … hay 0»
    "kth-ie1204-2025-04-25-P18-sop": "sin_soporte",  # rótulos del mapa: «2 letras … hay 0»
    "kth-ie1204-2025-04-25-P18-pos": "sin_soporte",  # rótulos del mapa: «2 letras … hay 0»
    "kth-ie1204-2025-04-25-P18-tabla": "sin_soporte",  # «la cabecera … dos columnas»
}
PRIMERA_PASADA_COINCIDEN = 2
#: estado actual, **después de ajustar el motor con estos casos** (2026-12-12): cabecera de
#: mapa con el nombre en cada celda, raya gris cortada en la cabecera de una tabla, «¥» por
#: «Y», pin de Logisim con el nombre encima (entrada en marco y salida en círculo) y bloque
#: «MUX» que falla cerrado con su motivo. Además, el recuadro de 2021-01-12 P17 se corrigió
#: después de la primera pasada (cortaba la cuarta puerta AND: error de la transcripción)
ESTADO = {k: "coincide" for k in SIN_AJUSTAR}
ESTADO.update({
    # puertas de Logisim de 4 y 5 entradas con la barra de extensión (el lado de entrada
    # alargado más allá del cuerpo): «la entrada 2 de G14 no está conectada…»
    "kth-ie1204-2021-04-07-P17": "sin_soporte",
})
# 2025-01-09 P17 y 2025-04-25 P17 (multiplexor 2:1): segunda ronda de ajuste, ya coinciden
#: casos usados para ajustar: ya no son evidencia independiente
AJUSTADOS = frozenset(ESTADO)
DISCREPAN = frozenset(k for k, v in ESTADO.items() if v.startswith("discrepa"))


def _exigido() -> bool:
    return "reservado6" in os.environ.get("ACADEMICCORE_EXIGIR_EXTERNOS", "").split(",")


@pytest.fixture(scope="module")
def pagina():
    raiz = os.environ.get("ACADEMICCORE_DL11_RESERVADO6_DIR")
    falta = []
    if not raiz or not os.path.isdir(raiz):
        falta.append("ACADEMICCORE_DL11_RESERVADO6_DIR (los 4 PDF del reservado 6)")
    if shutil.which("pdftoppm") is None:
        falta.append("pdftoppm (Poppler)")
    from academic_core.infrastructure import vision as V
    falta += V.disponibilidad()["falta"]
    if falta:
        if _exigido():
            pytest.fail("faltan: " + "; ".join(falta))
        pytest.skip("reservado 6 NO verificado; faltan: " + "; ".join(falta))
    tmp = tempfile.mkdtemp(prefix="dl11-res6-")
    cache: dict = {}

    def leer(pdf: str, pag: int) -> bytes:
        if (pdf, pag) not in cache:
            ruta = os.path.join(raiz, pdf)
            with open(ruta, "rb") as fh:
                assert hashlib.sha256(fh.read()).hexdigest() == SHA256[pdf], ruta
            salida = os.path.join(tmp, f"{pdf}-{pag}")
            subprocess.run(["pdftoppm", "-r", "150", "-f", str(pag), "-l", str(pag), "-png",
                            "-singlefile", ruta, salida], capture_output=True, check=True)
            with open(salida + ".png", "rb") as fh:
                cache[(pdf, pag)] = fh.read()
        return cache[(pdf, pag)]
    yield leer
    shutil.rmtree(tmp, ignore_errors=True)


def _leer(caso, pagina):
    """Lo que lee el motor; las tablas de verdad, como en el reservado GT."""
    if caso[4] == "t":
        return GT._leer(caso, pagina)
    return R4._leer(caso, pagina)


def _marcas(c):
    if c[0] in DISCREPAN:
        return [pytest.mark.xfail(strict=True, reason="discrepa")]
    return []


@pytest.mark.parametrize("caso", [pytest.param(c, id=c[0]) for c in CASOS
                                  if ESTADO.get(c[0]) == "sin_soporte"])
def test_sin_soporte_falla_cerrado(caso, pagina):
    texto, lec = _leer(caso, pagina)
    assert texto is None and lec.error is not None


@pytest.mark.parametrize("caso", [pytest.param(c, id=c[0], marks=_marcas(c)) for c in CASOS
                                  if ESTADO.get(c[0]) != "sin_soporte"])
def test_caso_reservado6(caso, pagina):
    texto, lec = _leer(caso, pagina)
    assert texto is not None, lec.error
    assert R4._coincide(texto, caso[5], caso[6]), (texto, caso[6])


def _silenciosa(c):
    if ESTADO[c[0]] == "discrepa_silenciosa":
        # defecto medido: una lectura equivocada que sale **sin marcar**; queda a la vista
        return [pytest.mark.xfail(strict=True, reason="error silencioso medido (única pasada)")]
    return []


@pytest.mark.parametrize("caso", [pytest.param(c, id=c[0], marks=_silenciosa(c)) for c in CASOS
                                  if c[0] in DISCREPAN])
def test_las_discrepancias_no_son_silenciosas(caso, pagina):
    texto, lec = _leer(caso, pagina)
    assert texto is not None and lec.revisar, (texto, lec.revisar)


def test_respuestas_oficiales_coherentes():
    """Sin imagen: cada respuesta transcrita es la función del enunciado (comprobación de la
    transcripción, no del motor). Mapas con filas AB y columnas CD en orden Gray; esquemas, con
    la expresión que deduce la propia solución."""
    from academic_core.application import digital_lab
    enunciado = {
        "kth-ie1204-2021-01-12-P5": "F(A,B,C) = Σm(0, 2, 3, 4, 7)",
        "kth-ie1204-2021-01-12-P6": "F(A,B,C,D) = Σm(2, 7, 13, 8) + d(3, 9)",
        "kth-ie1204-2021-01-12-P17": "A*B*C' + A*C'*D + A*B*C + A*C*D",
        "kth-ie1204-2021-04-07-P5": "F(A,B,C) = Σm(0, 2, 3, 5, 6)",
        "kth-ie1204-2021-04-07-P6-sop": "F(A,B,C,D) = Σm(0, 2, 13, 15, 8, 10) + d(1, 3, 5)",
        "kth-ie1204-2021-04-07-P6-pos": "F(A,B,C,D) = Σm(0, 2, 13, 15, 8, 10) + d(1, 3, 5)",
        "kth-ie1204-2021-04-07-P17": "F(A,B,C,D) = Σm(0, 2, 5, 7, 13, 15, 8, 10)",
        "kth-ie1204-2025-01-09-P17": "B'*(A*D)' + B*((A + C) ⊕ D)'",
        "kth-ie1204-2025-01-09-P17-sop": "F(A,B,C,D) = Σm(0, 1, 3, 2, 4, 7, 13, 15, 8, 10)",
        "kth-ie1204-2025-01-09-P17-pos": "F(A,B,C,D) = Σm(0, 1, 3, 2, 4, 7, 13, 15, 8, 10)",
        "kth-ie1204-2025-01-09-P18-sop": "F(A,B,C,D) = Σm(0, 2, 4, 5, 7, 12, 8, 9, 11, 10)",
        "kth-ie1204-2025-01-09-P18-pos": "F(A,B,C,D) = Σm(0, 2, 4, 5, 7, 12, 8, 9, 11, 10)",
        "kth-ie1204-2025-01-09-P18-tabla": "F(A,B,C,D) = Σm(0, 2, 4, 5, 7, 8, 9, 10, 11, 12)",
        "kth-ie1204-2025-04-25-P17": "D*(C'*(A + B) + C*(A ⊕ B))",
        "kth-ie1204-2025-04-25-P17-sop": "F(A,B,C,D) = Σm(5, 7, 13, 9, 11)",
        "kth-ie1204-2025-04-25-P17-pos": "F(A,B,C,D) = Σm(5, 7, 13, 9, 11)",
        "kth-ie1204-2025-04-25-P18-sop": "F(A,B,C,D) = Σm(0, 1, 3, 4, 5, 7, 13, 15, 8, 11, 10)",
        "kth-ie1204-2025-04-25-P18-pos": "F(A,B,C,D) = Σm(0, 1, 3, 4, 5, 7, 13, 15, 8, 11, 10)",
        "kth-ie1204-2025-04-25-P18-tabla": "F(A,B,C,D) = Σm(0, 1, 3, 4, 5, 7, 8, 10, 11, 13, 15)",
    }
    assert set(enunciado) == {c[0] for c in CASOS}
    from academic_core.domain.digital.boolean import evaluate, parse_expr
    for c in CASOS:
        esp = enunciado[c[0]]
        for o in c[6]:
            if "d(" not in esp:
                assert digital_lab.comprobar(esp, o).equivalentes, (c[0], o)
                continue
            # con indiferentes: lo oficial vale 1 en los 1 y 0 en los 0
            unos = {int(x) for x in esp.split("Σm(")[1].split(")")[0].split(",")}
            inds = {int(x) for x in esp.split("d(")[1].split(")")[0].split(",")}
            e = parse_expr(o)
            for m in range(16):
                v = evaluate(e, {k: (m >> (3 - i)) & 1 for i, k in enumerate("ABCD")})
                if m not in inds:
                    assert v == (m in unos), (c[0], o, m)
    assert {c[1] for c in CASOS} <= set(SHA256)


def test_recuento_reservado6():
    n = len(CASOS)
    assert set(ESTADO) == {c[0] for c in CASOS}
    bien = sum(v == "coincide" for v in ESTADO.values())
    mal = sum(v.startswith("discrepa") for v in ESTADO.values())
    callada = sum(v == "discrepa_silenciosa" for v in ESTADO.values())
    sin = sum(v == "sin_soporte" for v in ESTADO.values())
    print(f"reservado 6: en el alcance {n}; coinciden {bien}; discrepan {mal} ({callada} sin "
          f"marcar); sin soporte {sin}")
    assert (n, bien, mal, callada, sin) == (19, 18, 0, 0, 1)
    assert set(SIN_AJUSTAR) == set(ESTADO) == AJUSTADOS
    primera = list(SIN_AJUSTAR.values())
    assert (primera.count("coincide"), sum(v.startswith("discrepa") for v in primera),
            primera.count("sin_soporte")) == (2, 0, 17)
    assert PRIMERA_PASADA_COINCIDEN == primera.count("coincide")
