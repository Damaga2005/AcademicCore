# SPDX-License-Identifier: MIT
"""DL-10: informe del diseño (Markdown, LaTeX, HTML, PDF).

Evidencia independiente: del **texto del informe** se vuelven a leer la tabla de verdad y
las expresiones (``parse_expr``) y se comparan con el **simulador del editor**
(``DigitalDesign.evaluar``) en todas las combinaciones de entrada, no con la tabla que usó el
informe. La expresión mínima tiene que tener a lo sumo los literales de la canónica y, en
funciones de hasta 4 variables, los de la mínima por fuerza bruta (todas las sumas de
implicantes).

Límites: el LaTeX no se compila (no hay ``pdflatex`` en el entorno): se comprueba su
estructura y el escape; el PDF se comprueba por su texto extraído (sin paréntesis ni «×»:
los extractores no los recuperan de la fuente Inter que incrusta Qt; se ven bien al
rasterizar) y por la imagen incrustada.
"""

from __future__ import annotations

import itertools
import random
import re
from html.parser import HTMLParser

import pytest

from academic_core.application.digital_design import DigitalDesign
from academic_core.application.digital_informe import informe
from academic_core.domain.digital.boolean.expr import evaluate, walk
from academic_core.domain.digital.boolean.parse import parse_expr


def _diseno(rng, n_in, n_g, n_out):
    d = DigitalDesign("informe")
    fuentes = [d.add_input() for _ in range(n_in)]
    for _ in range(n_g):
        t = rng.choice(["NOT", "AND", "OR", "XOR", "NAND", "NOR"])
        g = d.add_gate(t)
        n = 1 if t == "NOT" else 2
        if t != "NOT":
            d.set_arity(g, n)
        for p in range(n):
            d.connect(rng.choice(fuentes), g, p)
        fuentes.append(g)
    for k in range(n_out):
        o = d.add_output()
        d.connect(fuentes[-1 - k], o, 0)
    return d


def _seccion(md, titulo):
    return md.split(f"### {titulo}\n", 1)[1].split("\n### ", 1)[0].split("\n## ", 1)[0]


def _tabla_md(texto):
    filas = [ln for ln in texto.splitlines() if ln.startswith("| ")]
    cab = [c.strip().replace("\\", "") for c in filas[0].strip("| ").split(" | ")]
    return cab, [[c.strip() for c in f.strip("| ").split(" | ")] for f in filas[1:]]


def _literales(e):
    return sum(1 for x in walk(e) if type(x).__name__ == "Var")


@pytest.mark.parametrize("semilla", range(15))
def test_markdown_tabla_y_expresiones_frente_al_simulador(semilla):
    rng = random.Random(semilla)
    d = _diseno(rng, rng.randint(1, 4), rng.randint(1, 8), rng.randint(1, 2))
    md = informe(d, "md")
    _, var = _tabla_md(_seccion(md, "Variables"))
    letra_a_id = {v: i for v, i in var}
    cab, filas = _tabla_md(_seccion(md, "Tabla de verdad"))
    letras = cab[1:1 + len(var)]
    salidas = cab[1 + len(var):]
    assert len(filas) == 1 << len(letras)
    exprs = re.findall(r"^- `(\w+) \((canónica|mínima[^)]*)\) = (.*)`$", md, re.MULTILINE)
    assert {(s, k[:6]) for s, k, _ in exprs} == {(s, k) for s in salidas
                                                  for k in ("canóni", "mínima")}
    for fila in filas:
        bits = dict(zip(letras, map(int, fila[1:1 + len(letras)])))
        sim = d.evaluar({letra_a_id[v]: b for v, b in bits.items()})
        for s, v in zip(salidas, fila[1 + len(letras):]):
            assert int(v) == sim[s]
        for s, _k, texto in exprs:
            assert evaluate(parse_expr(texto), bits) == sim[s], (s, texto, bits)
    for s in salidas:
        can = next(parse_expr(t) for x, k, t in exprs if x == s and k.startswith("can"))
        mini = next(parse_expr(t) for x, k, t in exprs if x == s and k.startswith("mín"))
        assert _literales(mini) <= max(_literales(can), 1)


def _minima_fuerza_bruta(n, unos):
    """Mínimo de literales de una SOP de la función, probando todos los conjuntos de cubos."""
    if not unos:
        return 0
    cubos = []
    for c in itertools.product("01-", repeat=n):
        cubre = {m for m in range(1 << n) if all(
            x == "-" or int(x) == (m >> (n - 1 - i)) & 1 for i, x in enumerate(c))}
        if cubre <= set(unos):
            cubos.append((sum(x != "-" for x in c), cubre))
    mejor = None
    for k in range(1, len(unos) + 1):
        for comb in itertools.combinations(cubos, k):
            if set().union(*(c for _, c in comb)) == set(unos):
                coste = sum(lit for lit, _ in comb)
                mejor = coste if mejor is None else min(mejor, coste)
        if mejor is not None and k >= mejor:
            break
    return mejor


def test_minima_es_minima_por_fuerza_bruta():
    rng = random.Random("min")
    for _ in range(25):
        d = _diseno(rng, rng.randint(2, 3), rng.randint(2, 6), 1)
        md = informe(d, "md")
        (texto,) = re.findall(r"\(mínima\) = (.*)`", md)
        t = d.tabla_de_verdad()
        unos = t.minterms(t.outputs[0])
        e = parse_expr(texto)
        if texto.strip() in ("0", "1"):
            continue
        assert _literales(e) == _minima_fuerza_bruta(t.n, unos), (texto, unos)


def test_secuencial_drc_y_muchas_variables_se_omiten_con_motivo():
    d = DigitalDesign("seq")
    a, c = d.add_input(), d.add_input()
    f = d.add_gate("DFF")
    d.connect(a, f, 0)
    d.connect(c, f, 1)
    o = d.add_output()
    d.connect(f, o, 0)
    md = informe(d, "md")
    assert "Omitida: el circuito tiene biestables" in md and "| dff1 | DFF | asc | 0 |" in md
    roto = DigitalDesign("roto")
    g = roto.add_gate("AND")
    roto.connect(roto.add_input(), g, 0)
    assert "Omitida: hay errores del DRC" in informe(roto, "md")
    grande = DigitalDesign("grande")
    g = grande.add_gate("AND")
    grande.set_arity(g, 8)
    for p in range(8):
        grande.connect(grande.add_input(), g, p)
    g2 = grande.add_gate("OR")
    grande.connect(g, g2, 0)
    grande.connect(grande.add_input(), g2, 1)
    grande.connect(g2, grande.add_output(), 0)
    assert "Omitida: 9 variables" in informe(grande, "md")


class _Etiquetas(HTMLParser):
    def __init__(self):
        super().__init__()
        self.etiquetas = []

    def handle_starttag(self, tag, attrs):
        self.etiquetas.append(tag)


def test_escape_en_los_tres_formatos():
    d = _diseno(random.Random(1), 2, 3, 1)
    d.name = 'a_b & c% <script>alert(1)</script> $x#'
    h = informe(d, "html")
    p = _Etiquetas()
    p.feed(h)
    assert "script" not in p.etiquetas
    tex = informe(d, "tex")
    assert r"a\_b \& c\% <script>alert(1)</script> \$x\#" in tex
    assert tex.count(r"\begin{") == tex.count(r"\end{")
    md = informe(d, "md")
    assert r"\<script\>" in md and r"a\_b" in md
    with pytest.raises(Exception, match="scripts"):
        informe(d, "html", "<svg><script>x</script></svg>")
    with pytest.raises(Exception, match="formato"):
        informe(d, "rtf")


def test_latex_estructura_y_figura():
    d = _diseno(random.Random(2), 3, 4, 1)
    tex = informe(d, "tex", "esquema.pdf")
    assert tex.startswith("\\documentclass{article}") and tex.rstrip().endswith("\\end{document}")
    assert "\\includegraphics[width=\\linewidth]{esquema.pdf}" in tex
    assert tex.count("\\begin{tabular}") == tex.count("\\end{tabular}") == 2
    # sin caracteres especiales sueltos fuera de las órdenes y de las fórmulas
    cuerpo = re.sub(r"\\\[.*?\\\]", "", tex.split("\\begin{document}")[1])
    assert not re.search(r"(?<!\\)[&%$#_](?![^{]*\})", cuerpo.replace(" & ", " ").replace(
        r"\\ \hline", "").replace(r"\\", ""))


def test_pdf_tiene_texto_y_figura(qapp):
    pypdf = pytest.importorskip("pypdf")
    import io

    from academic_core.ui.digital_informe_pdf import informe_pdf
    d = _diseno(random.Random(4), 3, 5, 1)
    pdf = informe_pdf(d)
    r = pypdf.PdfReader(io.BytesIO(pdf))
    texto = " ".join(p.extract_text() for p in r.pages)
    texto = re.sub(r"\s+", " ", texto)
    md = informe(d, "md")
    (minima,) = re.findall(r"\(mínima\) = (.*)`", md)
    assert minima.replace(" ", "") in texto.replace(" ", "")
    assert "Tabla de verdad" in texto
    assert sum(len(p.images) for p in r.pages) == 1


def test_latex_compila_con_pdflatex(tmp_path, qapp):
    """Compila el informe LaTeX con su figura (``esquema.pdf``). Si no hay ``pdflatex`` se
    salta con el motivo (no verificado), salvo que ``ACADEMICCORE_EXIGIR_EXTERNOS`` incluya
    ``pdflatex`` (pipeline de Linux): entonces es un fallo."""
    import os
    import shutil
    import subprocess

    from academic_core.ui.digital_imagen import esquema_pdf
    exe = shutil.which("pdflatex")
    if exe is None:
        if "pdflatex" in os.environ.get("ACADEMICCORE_EXIGIR_EXTERNOS", "").split(","):
            pytest.fail("pdflatex es obligatorio en este entorno y no está instalado")
        pytest.skip("pdflatex no está instalado: compilación del LaTeX NO verificada")
    disenos = [_diseno(random.Random(k), 3, 5, 2) for k in range(4)]
    disenos[0].name = 'a_b & c% <script> $x# ~^\\ {}'
    seq = DigitalDesign("seq")                 # biestables: tabla omitida con motivo
    a, c = seq.add_input(), seq.add_input()
    f = seq.add_gate("JKFF")
    seq.connect(a, f, 0)
    seq.connect(a, f, 1)
    seq.connect(c, f, 2)
    seq.connect(f, seq.add_output(), 0)
    roto = DigitalDesign("roto")               # DRC con errores
    g = roto.add_gate("AND")
    roto.connect(roto.add_input(), g, 0)
    grande = DigitalDesign("grande")           # 9 variables
    g = grande.add_gate("AND")
    grande.set_arity(g, 8)
    for p_ in range(8):
        grande.connect(grande.add_input(), g, p_)
    g2 = grande.add_gate("OR")
    grande.connect(g, g2, 0)
    grande.connect(grande.add_input(), g2, 1)
    grande.connect(g2, grande.add_output(), 0)
    for k, d in enumerate([*disenos, seq, roto, grande]):
        sub = tmp_path / f"i{k}"
        sub.mkdir()
        figura = None
        if d is not roto:
            (sub / "esquema.pdf").write_bytes(esquema_pdf(d))
            figura = "esquema.pdf"
        (sub / "informe.tex").write_text(informe(d, "tex", figura), encoding="utf-8")
        p = subprocess.run([exe, "-interaction=nonstopmode", "-halt-on-error",
                            "-no-shell-escape", "informe.tex"], cwd=sub, capture_output=True,
                           timeout=120, check=False)
        salida = p.stdout.decode("utf-8", errors="replace")   # el registro no es UTF-8
        assert p.returncode == 0, (d.name, salida[-3000:])
        assert (sub / "informe.pdf").read_bytes().startswith(b"%PDF-")
        log = (sub / "informe.log").read_bytes().decode("utf-8", errors="replace")
        assert "Missing character" not in log and "Undefined control" not in log, d.name
        pypdf = pytest.importorskip("pypdf")
        texto = " ".join(pg.extract_text() for pg in pypdf.PdfReader(sub / "informe.pdf").pages)
        texto = re.sub(r"\s+", "", texto)
        md = informe(d, "md")
        for minima in re.findall(r"\(mínima\) = (.*)`", md):   # misma expresión, en el PDF
            assert minima.replace(" ", "").replace("'", "") in texto.replace("′", "").replace(
                "'", "").replace("’", ""), (d.name, minima)
        if d in disenos:
            assert "canónica" in texto and "Tabla de verdad".replace(" ", "") in texto
