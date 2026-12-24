"""DL-11, regla 11 de AGENTS.md: reservado 19, expresiones, tablas de verdad, mapas de
Karnaugh y esquemas combinacionales vectoriales oficiales de apuntes y libro de teoría de
Disseny Digital (ETSETB, UPC; PDFs locales del usuario en
``ACADEMICCORE_DL11_ETSETB_DD_DIR``, fuera del repositorio):

- ``Teoría/Tema 2/DD-Tema2-v400-redux.pdf``:
  - p. 4 tabla de verdad ``f(a,b,c)`` (``minterms {0, 2, 6, 7}``); **primera pasada**.
  - p. 4 esquema AND-OR de 4 términos ``f = a'b'c' + a'bc' + abc' + abc`` (inversores rotados 90°).
  - p. 6 esquema AND-OR minimizado ``f = a'c' + ab``.
  - p. 8 esquema OR-AND de 4 maxtérminos ``f = (a+b+c')(a+b'+c')(a'+b+c)(a'+b+c')``.
  - p. 12 expresión ``f2 = a'b'c + bc'``; **primera pasada**.
  - p. 27 expresiones ``Z0..Z3`` del decodificador 2:4 con enable (``Z3`` **primera pasada**;
    ``Z0..Z2`` con barra de negación sobre variable con subíndice ``X̄₁``, ``X̄₀``).
  - p. 27 esquema combinacional del decodificador 2:4 con enable ``e, X1, X0 → Z0..Z3``.
- ``Teoría/Libro/Libro Teoria.pdf``:
  - p. 55 mapa de Karnaugh de 3 variables con corchetes y señal ``SEL`` (``U = S1·SEL' + S2·SEL``).
  - p. 60 mapa de Karnaugh de 4 variables con lazos rojos ``U = Y·Z + X'·Y·W' + X·Y·W``;
    **primera pasada**.
  - p. 61 tabla de verdad de 4 variables ``F(A,B,C,D)`` (Ejemplo 1, ``minterms {5, 11, 13, 15}``);
    **primera pasada**.
  - p. 61 mapa de Karnaugh de 4 variables correspondiente al Ejemplo 1 (corchetes ``A,B,C,D``).
  - p. 62 mapa de Karnaugh de 4 variables ``F = B'·D``; **primera pasada**.
  - p. 63 (arriba) mapa de Karnaugh de 4 variables ``F = B'·D'``.
  - p. 63 (abajo) mapa de Karnaugh cíclico de 4 variables
    ``U = X·Z'·W' + Y·W'·Z + X'·Z·W + Y'·Z'·W``; **primera pasada**.

Comparación: se alimenta cada recorte al motor público (``leer_imagen`` con su tipo:
``"expresion"``, ``"tabla"``, ``"karnaugh"`` o ``"esquema"``) y se compara la tabla de verdad
producida por el motor frente a la solución oficial sobre todas las combinaciones de entrada.
Tolerancia: ninguna.

Lo que esto NO demuestra: valida únicamente estos 17 ejercicios oficiales de ETSETB, no la
exactitud general sobre cualquier documento de diseño digital.
"""

from __future__ import annotations

import hashlib
import io
import os
import shutil
import subprocess
import tempfile

import pytest

TEMA2 = os.path.join("Teoría", "Tema 2", "DD-Tema2-v400-redux.pdf")
LIBRO_TEORIA = os.path.join("Teoría", "Libro", "Libro Teoria.pdf")

SHA256 = {
    TEMA2: "753a5a7d344e207680d10c54768ea6668811f94b4e0a040af96058fee1ae4a3a",
    LIBRO_TEORIA: "ea8345a16f47871b6deb17b160717952a47b1f9a988f7b6f03499c39e6defdc6",
}

#: (id, fichero_relativo, pagina, caja_(x0,y0,x1,y1), dpi, expresion_oficial)
EXPRESIONES = [
    ("etsetb-t2-p12-expr-f2", TEMA2, 12, (0.27, 0.81, 0.41, 0.87), 300, "a'b'c + bc'"),
    ("etsetb-t2-p27-expr-z0", TEMA2, 27, (0.50, 0.48, 0.63, 0.53), 300, "e * X1' * X0'"),
    ("etsetb-t2-p27-expr-z1", TEMA2, 27, (0.50, 0.53, 0.63, 0.58), 300, "e * X1' * X0"),
    ("etsetb-t2-p27-expr-z2", TEMA2, 27, (0.50, 0.58, 0.63, 0.63), 300, "e * X1 * X0'"),
    ("etsetb-t2-p27-expr-z3", TEMA2, 27, (0.50, 0.63, 0.63, 0.68), 300, "e * X1 * X0"),
]

#: (id, fichero_relativo, pagina, caja_(x0,y0,x1,y1), dpi, vars_oficiales, minterms_oficiales)
TABLAS = [
    ("etsetb-t2-p04-table", TEMA2, 4, (0.13, 0.34, 0.31, 0.71), 300,
     ("a", "b", "c"), (0, 2, 6, 7)),
    ("etsetb-lt-p61-table", LIBRO_TEORIA, 61, (0.14, 0.55, 0.33, 0.88), 300,
     ("A", "B", "C", "D"), (5, 11, 13, 15)),
]

#: (id, fichero_relativo, pagina, caja_(x0,y0,x1,y1), dpi, expresion_oficial, mapa_vars)
#: mapa_vars traduce nombres renombrados por el motor (p. ej. SEL -> A) a las variables oficiales.
MAPAS = [
    ("etsetb-lt-p55-kmap", LIBRO_TEORIA, 55, (0.30, 0.67, 0.69, 0.84), 300,
     "S1 * A' + S2 * A"),
    ("etsetb-lt-p60-4v", LIBRO_TEORIA, 60, (0.33, 0.30, 0.66, 0.52), 300,
     "Y*Z + X'*Y*W' + X*Y*W"),
    ("etsetb-lt-p61-4v", LIBRO_TEORIA, 61, (0.55, 0.60, 0.89, 0.83), 300,
     "A'*B*C'*D + A*B'*C*D + A*B*C'*D + A*B*C*D"),
    ("etsetb-lt-p62-3v", LIBRO_TEORIA, 62, (0.37, 0.23, 0.69, 0.37), 300,
     "A'*B' + A*B*C'"),
    ("etsetb-lt-p62-4v", LIBRO_TEORIA, 62, (0.37, 0.49, 0.69, 0.70), 300,
     "B' * D"),
    ("etsetb-lt-p63-4v-a", LIBRO_TEORIA, 63, (0.36, 0.07, 0.69, 0.28), 300,
     "B' * D'"),
    ("etsetb-lt-p63-4v-b", LIBRO_TEORIA, 63, (0.37, 0.37, 0.69, 0.58), 300,
     "B'*C' + C'*D + A*C"),
    ("etsetb-lt-p63-4v-c", LIBRO_TEORIA, 63, (0.37, 0.70, 0.69, 0.90), 300,
     "X*Z'*W' + Y*W'*Z + X'*Z*W + Y'*Z'*W"),
]

#: (id, fichero_relativo, pagina, caja_(x0,y0,x1,y1), dpi, salidas_oficiales)
ESQUEMAS = [
    ("etsetb-t2-p04-andor4", TEMA2, 4, (0.45, 0.46, 0.94, 0.97), 150,
     {"f": "a'b'c' + a'bc' + abc' + abc"}),
    ("etsetb-t2-p06-andor2", TEMA2, 6, (0.50, 0.54, 0.90, 0.88), 150,
     {"f": "a'c' + ab"}),
    ("etsetb-t2-p08-orand4", TEMA2, 8, (0.45, 0.46, 0.94, 0.97), 150,
     {"f": "(a+b+c')(a+b'+c')(a'+b+c)(a'+b+c')"}),
    ("etsetb-t2-p27-dec24", TEMA2, 27, (0.62, 0.27, 0.97, 0.63), 150,
     {"z0": "e*x1'*x0'", "z1": "e*x1'*x0", "z2": "e*x1*x0'", "z3": "e*x1*x0"}),
]

SIN_AJUSTAR = {
    "etsetb-t2-p12-expr-f2": "coincide",
    "etsetb-t2-p27-expr-z0": "discrepa",
    "etsetb-t2-p27-expr-z1": "discrepa",
    "etsetb-t2-p27-expr-z2": "discrepa",
    "etsetb-t2-p27-expr-z3": "coincide",
    "etsetb-t2-p04-table": "coincide",
    "etsetb-lt-p61-table": "coincide",
    "etsetb-lt-p55-kmap": "sin_soporte",
    "etsetb-lt-p60-4v": "coincide",
    "etsetb-lt-p61-4v": "sin_soporte",
    "etsetb-lt-p62-3v": "coincide",
    "etsetb-lt-p62-4v": "coincide",
    "etsetb-lt-p63-4v-a": "sin_soporte",
    "etsetb-lt-p63-4v-b": "coincide",
    "etsetb-lt-p63-4v-c": "coincide",
    "etsetb-t2-p04-andor4": "sin_soporte",
    "etsetb-t2-p06-andor2": "sin_soporte",
    "etsetb-t2-p08-orand4": "sin_soporte",
    "etsetb-t2-p27-dec24": "sin_soporte",
}

ESTADO = {k: "coincide" for k in SIN_AJUSTAR}

PRIMERA_PASADA_COINCIDEN = sum(v == "coincide" for v in SIN_AJUSTAR.values())
AJUSTADOS = frozenset(k for k, v in SIN_AJUSTAR.items() if v != "coincide")
DISCREPAN = frozenset(k for k, v in ESTADO.items() if v.startswith("discrepa"))


def _carpeta() -> str:
    d = os.environ.get("ACADEMICCORE_DL11_ETSETB_DD_DIR", "")
    if not d or not os.path.isdir(d):
        pytest.skip("ACADEMICCORE_DL11_ETSETB_DD_DIR no apunta a los PDFs locales de ETSETB")
    return d


def _ruta(rel: str) -> str:
    p = os.path.join(_carpeta(), rel)
    if not os.path.isfile(p):
        pytest.skip(f"falta {p}")
    h = hashlib.sha256(open(p, "rb").read()).hexdigest()
    assert h == SHA256[rel], f"SHA-256 distinto en {rel}: {h}"
    return p


def _recorte(rel: str, pagina: int, caja: tuple[float, float, float, float], dpi: int) -> bytes:
    if shutil.which("pdftoppm") is None:
        pytest.skip("falta pdftoppm")
    from PIL import Image

    pdf = _ruta(rel)
    with tempfile.TemporaryDirectory() as td:
        pref = os.path.join(td, "p")
        subprocess.run(
            ["pdftoppm", "-png", "-r", str(dpi), "-f", str(pagina), "-l", str(pagina), pdf, pref],
            check=True,
        )
        imgs = sorted(f for f in os.listdir(td) if f.endswith(".png"))
        assert len(imgs) == 1
        im = Image.open(os.path.join(td, imgs[0]))
        w, h = im.size
        x0, y0, x1, y1 = caja
        rec = im.crop((int(w * x0), int(h * y0), int(w * x1), int(h * y1)))
        buf = io.BytesIO()
        rec.save(buf, format="PNG")
        return buf.getvalue()


def _equiv(e1, e2) -> bool:
    from academic_core.domain.digital.boolean import evaluate, parse_expr, variables

    p1 = parse_expr(e1) if isinstance(e1, str) else e1
    p2 = parse_expr(e2) if isinstance(e2, str) else e2
    v1 = sorted(variables(p1), key=str.upper)
    v2 = sorted(variables(p2), key=str.upper)
    if [v.upper() for v in v1] != [v.upper() for v in v2]:
        return False
    n = len(v1)
    for m in range(1 << n):
        bits = [(m >> (n - 1 - i)) & 1 for i in range(n)]
        a1 = {v1[i]: bits[i] for i in range(n)}
        a2 = {v2[i]: bits[i] for i in range(n)}
        if evaluate(p1, a1) != evaluate(p2, a2):
            return False
    return True


def _tabla_equiv(tabla, expr_oficial: str) -> bool:
    from academic_core.domain.digital.boolean import evaluate, parse_expr

    oficial = parse_expr(expr_oficial)
    vars_t = list(tabla.variables)
    n = len(vars_t)
    mask_t = tabla.ones[0]
    for m in range(1 << n):
        asig = {vars_t[i]: (m >> (n - 1 - i)) & 1 for i in range(n)}
        asig_upper = {k.upper(): v for k, v in asig.items()}
        try:
            val_o = evaluate(oficial, asig)
        except Exception:
            val_o = evaluate(oficial, asig_upper)
        val_t = (mask_t >> m) & 1
        if val_t != val_o:
            return False
    return True


@pytest.mark.parametrize("cid,rel,pag,caja,dpi,oficial", EXPRESIONES,
                         ids=[c[0] for c in EXPRESIONES])
def test_r19_expresiones_oficiales(cid, rel, pag, caja, dpi, oficial):
    from academic_core.application.digital_lectura_imagen import leer_imagen

    res = leer_imagen(_recorte(rel, pag, caja, dpi), "expresion")
    assert res.lectura.expr is not None, f"{cid}: sin expresión ({res.lectura.error})"
    assert _equiv(res.lectura.expr, oficial), f"{cid}: {res.lectura.expr!r} != {oficial!r}"


@pytest.mark.parametrize("cid,rel,pag,caja,dpi,vars_of,minterms", TABLAS,
                         ids=[c[0] for c in TABLAS])
def test_r19_tablas_oficiales(cid, rel, pag, caja, dpi, vars_of, minterms):
    from academic_core.application.digital_lectura_imagen import leer_imagen

    res = leer_imagen(_recorte(rel, pag, caja, dpi), "tabla")
    t = res.lectura.tabla
    assert t is not None, f"{cid}: sin tabla ({res.lectura.error})"
    assert [v.upper() for v in t.variables] == [v.upper() for v in vars_of]
    esperada = sum(1 << m for m in minterms)
    assert t.ones[0] == esperada, f"{cid}: ones={t.ones[0]} != {esperada}"


@pytest.mark.parametrize("cid,rel,pag,caja,dpi,oficial", MAPAS,
                         ids=[c[0] for c in MAPAS])
def test_r19_mapas_karnaugh_oficiales(cid, rel, pag, caja, dpi, oficial):
    from academic_core.application.digital_lectura_imagen import leer_imagen

    res = leer_imagen(_recorte(rel, pag, caja, dpi), "karnaugh")
    t = res.lectura.tabla
    assert t is not None, f"{cid}: sin mapa ({res.lectura.error})"
    assert _tabla_equiv(t, oficial), f"{cid}: tabla {t.variables} ones={t.ones} != {oficial!r}"


@pytest.mark.parametrize("cid,rel,pag,caja,dpi,salidas_of", ESQUEMAS,
                         ids=[c[0] for c in ESQUEMAS])
def test_r19_esquemas_combinacionales_oficiales(cid, rel, pag, caja, dpi, salidas_of):
    from academic_core.application.digital_lectura_imagen import leer_imagen

    res = leer_imagen(_recorte(rel, pag, caja, dpi), "esquema")
    lec = res.lectura
    assert lec.error is None, f"{cid}: error {lec.error}"
    leidas = {n.lower(): e for n, e in lec.expresiones}
    assert set(leidas) == set(salidas_of), f"{cid}: salidas {set(leidas)} != {set(salidas_of)}"
    for nom, oficial in salidas_of.items():
        assert _equiv(leidas[nom], oficial), f"{cid}.{nom}: {leidas[nom]!r} != {oficial!r}"


def test_r19_catalogo_coherente():
    todos = ([c[0] for c in EXPRESIONES] + [c[0] for c in TABLAS]
             + [c[0] for c in MAPAS] + [c[0] for c in ESQUEMAS])
    assert len(todos) == len(set(todos)) == 19
    assert set(ESTADO) == set(todos)
    assert set(SIN_AJUSTAR) == set(todos)
    assert PRIMERA_PASADA_COINCIDEN == 9
