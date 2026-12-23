"""DL-11 corte 6: puertas de forma distintiva (ANSI) y nombres sueltos, en el **dominio**.

Sin imagen ni OCR: la prueba construye la geometría que daría la visión. El perfil de cada
forma lo calcula la prueba con la **fórmula** de la figura (elipse, cuadrática, recta), en
coma flotante y con su propia rejilla, no con el código de la visión; la clasificación del
dominio (``simbolo_por_perfil``) solo ve los enteros. Los casos de fallo cerrado: forma
rara, salida dudosa, salida negada, nombre ilegible, dos nombres en una red.
"""
from __future__ import annotations

import itertools
import math

import pytest

from academic_core.domain.digital import lectura_esquema as LE
from academic_core.domain.digital.boolean.expr import evaluate

F = LE.FRACCIONES
G = 3


def _perfil(alto_en, fondo_en=lambda f: 0.0, ancho=100, alto=90):
    """Forma de una región: ``alto_en(f)`` (0–1) es la altura rellena en la columna ``f`` del
    ancho, centrada; ``fondo_en(f)`` (0–1) cuánto se mete el fondo a esa altura relativa."""
    perfil, centros = [], []
    for f in F:
        a = max(0.0, min(1.0, alto_en(f / 1000)))
        perfil.append(int(a * 1000))
        centros.append(500 if a > 0 else -1)
    # tramos en la primera columna y fondo a media altura (milésimas del ancho)
    tramos = 2 if fondo_en(0.5) > 0.05 and alto_en(F[0] / 1000) < 0.6 else 1
    return LE.FormaE(ancho, alto, tuple(perfil), tuple(centros), tramos, int(fondo_en(0.5) * 1000))


def _and(mx=0.45):
    def a(f):
        if f <= mx:
            return 1.0
        u = (f - mx) / (1 - mx)
        return math.sqrt(max(0.0, 1 - u * u))
    return _perfil(a)


def _or(profundo=0.15):
    # fondo cuadrático: a la altura relativa y, el fondo está en x = 4·p·y(1−y); la región
    # rellena en la columna f son las filas cuyo fondo queda a la izquierda de f, recortadas
    # por la punta, que se cierra desde el 35 % del ancho
    def fondo_x(y):
        return 4 * profundo * y * (1 - y)

    def a(f):
        n, dentro = 400, 0
        for k in range(n):
            y = (k + 0.5) / n
            dist = abs(y - 0.5)
            mitad = 0.5 * (1 - max(0.0, (f - 0.35) / 0.65) ** 1.6)
            if fondo_x(y) <= f and dist <= mitad:
                dentro += 1
        return dentro / n
    return _perfil(a, lambda y: fondo_x(y))


def _triangulo():
    return _perfil(lambda f: 1 - f)


def test_formas_ideales():
    assert LE.simbolo_por_perfil(_and()) == "&"
    assert LE.simbolo_por_perfil(_and(0.3)) == "&"
    assert LE.simbolo_por_perfil(_and(0.55)) == "&"
    assert LE.simbolo_por_perfil(_or()) == "≥1"
    assert LE.simbolo_por_perfil(_or(), arco=True) == "=1"
    assert LE.simbolo_por_perfil(_triangulo()) == "1"
    # el arco detrás de un fondo recto no hace XOR
    assert LE.simbolo_por_perfil(_and(), arco=True) == "&"


@pytest.mark.parametrize("forma", [
    _perfil(lambda f: 1.0),                                   # rectángulo
    _perfil(lambda f: 1.0 if f < 0.6 else 0.4),               # escalón (cables y un marco)
    _perfil(lambda f: math.sqrt(max(0.0, 1 - (2 * f - 1) ** 2))),   # círculo (una burbuja)
    _perfil(lambda f: _and().perfil[0] / 1000 if f > 0.55 else math.sqrt(max(0.0, 1 - ((0.55 - f) / 0.55) ** 2))),  # AND al revés
    _perfil(lambda f: 1.0 - 0.1 * f),                         # frente casi recto (una «D» falsa)
    _perfil(lambda f: f),                                     # triángulo al revés
])
def test_formas_que_no_son_puertas(forma):
    assert LE.simbolo_por_perfil(forma) is None


def test_punta_descentrada_no_es_puerta():
    f = _and()
    torcida = LE.FormaE(f.ancho, f.alto, f.perfil, f.centros[:-1] + (800,), f.tramos, f.fondo)
    assert LE.simbolo_por_perfil(torcida) is None


def test_perfil_mal_formado_no_es_puerta():
    assert LE.simbolo_por_perfil(LE.FormaE(10, 10, (1000,), (500,), 1, 0)) is None
    assert LE.simbolo_por_perfil(LE.FormaE(10, 0, _and().perfil, _and().centros, 1, 0)) is None


# -- lectura con cuerpos y rótulos -------------------------------------------------------------

FORMA = {"AND": _and(), "OR": _or(), "XOR": _or(), "NOT": _triangulo()}
NEG = {"NAND": "AND", "NOR": "OR", "XNOR": "XOR", "NOT": "NOT"}


class Dibujo:
    def __init__(self):
        self.cuerpos, self.rotulos, self.segmentos, self.anillos, self.puntos = [], [], [], [], []
        self.sal, self.pin = {}, {}

    def entrada(self, nombre, x, y, *, raya=False, conf=95):
        # texto de 14×16 y el cable empieza 6 px a su derecha
        self.rotulos.append(LE.RotuloE(x, y - 8, x + 14, y + 8, nombre, conf, raya))
        self.sal[(nombre, x, y)] = (x + 20, y)
        return (nombre, x, y)

    def salida(self, nombre, x, y, *, raya=False, conf=95):
        self.rotulos.append(LE.RotuloE(x + 6, y - 8, x + 20 + 6 * len(nombre), y + 8, nombre, conf, raya))
        self.pin[(nombre, 0)] = (x, y)

    def puerta(self, nombre, tipo, x, y, n, *, alta=0):
        base = NEG.get(tipo, tipo)
        if tipo == "NOT":
            base = "NOT"
        forma = FORMA[base]
        alto = 20 * (n + 1)
        neg = tipo in NEG
        arco = base == "XOR"
        self.cuerpos.append(LE.CuerpoE(x, y, x + 80, y + alto, forma, arco, alta))
        sale = x + 80
        if neg:
            self.anillos.append((x + 80 + 5, y + alto // 2, 5))
            sale += 10
        self.sal[nombre] = (sale, y + alto // 2)
        for j in range(n):
            self.pin[(nombre, j)] = (x, y + 20 * (j + 1))

    def cable(self, desde, hasta, xm):
        (x0, y0), (x1, y1) = self.sal[desde], self.pin[hasta]
        self.segmentos.append(LE.SegmentoE(x0, y0, xm, y0))
        if y0 != y1:
            self.segmentos.append(LE.SegmentoE(xm, min(y0, y1), xm, max(y0, y1)))
        self.segmentos.append(LE.SegmentoE(xm, y1, x1, y1))

    def leer(self, **kw):
        return LE.leer_esquema([], self.segmentos, self.puntos, self.anillos, G,
                               cuerpos=self.cuerpos, rotulos=self.rotulos, **kw)


def _uno(tipo, n=2, **kw):
    d = Dibujo()
    a = d.entrada("A", 0, 100)
    b = d.entrada("B", 0, 200)
    d.puerta("G", tipo, 300, 60, n, **kw)
    d.cable(a, ("G", 0), 150)
    if n > 1:
        d.cable(b, ("G", 1), 170)
    d.salida("Y", 600, 100)
    d.cable("G", ("Y", 0), 500)
    return d


@pytest.mark.parametrize("tipo", ["AND", "OR", "XOR", "NAND", "NOR", "XNOR", "NOT"])
def test_una_puerta_ansi(tipo):
    n = 1 if tipo == "NOT" else 2
    lec = _uno(tipo, n).leer()
    assert lec.error is None, lec.error
    assert lec.puertas[0].tipo == tipo
    f = {"AND": all, "OR": any, "XOR": lambda v: sum(v) % 2 == 1, "NAND": lambda v: not all(v),
         "NOR": lambda v: not any(v), "XNOR": lambda v: sum(v) % 2 == 0,
         "NOT": lambda v: not v[0]}[tipo]
    e = dict(lec.expresiones)["Y"]
    for bits in itertools.product((0, 1), repeat=2):
        asig = dict(zip("AB", bits))
        if tipo == "NOT":
            assert int(evaluate(e, {"A": asig["A"]})) == int(f([asig["A"]]))
        else:
            assert int(evaluate(e, asig)) == int(f(list(bits)))


def test_nombre_con_argumentos_y_raya_en_la_entrada():
    d = Dibujo()
    a = d.entrada("A", 0, 100, raya=True)
    b = d.entrada("B", 0, 200)
    d.puerta("G", "AND", 300, 60, 2)
    d.cable(a, ("G", 0), 150)
    d.cable(b, ("G", 1), 170)
    d.salida("F(A,B)", 600, 100)
    d.cable("G", ("F(A,B)", 0), 500)
    lec = d.leer()
    assert lec.error is None, lec.error
    assert "G2 = NOT(A)" in lec.texto() and "F = " in lec.texto()
    assert any(m.clave == "dd.esquema.entrada_negada" for m in lec.avisos) and lec.revisar
    e = dict(lec.expresiones)["F"]
    for x, y in itertools.product((0, 1), repeat=2):
        assert int(evaluate(e, {"A": x, "B": y})) == int((not x) and y)


def test_mismo_nombre_de_entrada_en_dos_sitios():
    d = Dibujo()
    a1 = d.entrada("A", 0, 100)
    a2 = d.entrada("A", 0, 200)
    d.puerta("G", "XOR", 300, 60, 2)
    d.cable(a1, ("G", 0), 150)
    d.cable(a2, ("G", 1), 170)
    d.salida("Y", 600, 100)
    d.cable("G", ("Y", 0), 500)
    lec = d.leer()
    assert lec.error is None and lec.entradas == ("A",)
    assert all(int(evaluate(dict(lec.expresiones)["Y"], {"A": v})) == 0 for v in (0, 1))


def test_nombre_junto_a_un_codo_no_es_su_cable():
    # la salida de G dobla justo al lado del nombre «Y» (no acaba en él): no es su cable
    d = _uno("AND")
    x, y = d.sal["G"]
    d.segmentos.append(LE.SegmentoE(x, y + 60, 595, y + 60))       # acaba junto a «Z»…
    d.segmentos.append(LE.SegmentoE(595, y + 20, 595, y + 60))     # …pero en un codo
    d.rotulos.append(LE.RotuloE(606, y + 52, 620, y + 68, "Z", 95, False))
    lec = d.leer()
    assert lec.error is None and [t for t, _o in lec.salidas] == ["Y"]


# -- fallos cerrados ---------------------------------------------------------------------------

def test_forma_rara_falla_cerrado():
    d = _uno("AND")
    c = d.cuerpos[0]
    d.cuerpos[0] = LE.CuerpoE(c.x0, c.y0, c.x1, c.y1, _perfil(lambda f: 1.0), False)
    lec = d.leer()
    assert lec.error is not None and lec.error.clave == "dd.esquema.cuerpo_sin_entender"


def test_salida_dudosa_falla_cerrado():
    # algo alto a la salida sin burbuja reconocida: podría ser NAND leída como AND
    lec = _uno("AND", alta=4 * G).leer()
    assert lec.error is not None and lec.error.clave == "dd.esquema.salida_dudosa"
    assert _uno("AND", alta=G).leer().error is None


def test_salida_con_raya_falla_cerrado():
    d = Dibujo()
    a = d.entrada("A", 0, 100)
    b = d.entrada("B", 0, 200)
    d.puerta("G", "AND", 300, 60, 2)
    d.cable(a, ("G", 0), 150)
    d.cable(b, ("G", 1), 170)
    d.salida("Y", 600, 100, raya=True)
    d.cable("G", ("Y", 0), 500)
    assert d.leer().error.clave == "dd.esquema.salida_negada"


def test_nombre_ilegible_junto_a_un_cable_falla_cerrado():
    d = _uno("AND")
    d.rotulos[0] = LE.RotuloE(0, 92, 14, 108, "4-?", 20, False)
    assert d.leer().error.clave == "dd.esquema.rotulo_sin_entender"


def test_nombre_vacio_se_ignora():
    d = _uno("AND")
    d.rotulos.append(LE.RotuloE(250, 0, 260, 10, "", 0, False))
    assert d.leer().error is None


def test_dos_nombres_en_una_red_falla_cerrado():
    d = _uno("AND")
    # «B» también al principio del cable de «A», por el otro extremo… mismo cable, otro nombre
    d.rotulos.append(LE.RotuloE(0, 92, 14, 108, "C", 95, False))
    lec = d.leer()
    assert lec.error is not None


def test_nombre_dudoso_marca_la_lectura():
    d = _uno("AND")
    d.rotulos[0] = LE.RotuloE(0, 92, 14, 108, "A", 30, False)
    lec = d.leer(umbral=60)
    assert lec.error is None and lec.dudosas and lec.revisar


def test_dos_salidas_con_el_mismo_nombre_fallan():
    d = _uno("AND")
    d.salida("Y", 600, 300)
    d.cable("G", ("Y", 0), 520)
    assert d.leer().error is not None


# -- exportación con símbolos ANSI ------------------------------------------------------------

@pytest.mark.parametrize("semilla", range(8))
def test_svg_ansi_conserva_la_red_y_dibuja_formas(semilla):
    import random
    import xml.etree.ElementTree as ET

    from test_dl10_imagen import _diseno, reconstruir

    from academic_core.ui.digital_svg import esquema_svg
    rng = random.Random(semilla)
    d = _diseno(rng, rng.randint(1, 4), rng.randint(2, 10), rng.randint(1, 2))
    svg = esquema_svg(d, estilo="ansi")
    assert reconstruir(svg) == set(d.wires)
    ns = "{http://www.w3.org/2000/svg}"
    raiz = ET.fromstring(svg)
    puertas = [k for k, v in d.elements.items() if v["type"] not in ("INPUT", "OUTPUT")]
    cuerpos = [p for p in raiz.iter(f"{ns}path") if p.get("class") == "cuerpo"]
    # cada puerta, su cuerpo (XOR y XNOR, más el arco de detrás); una negada (NOT, NAND, NOR) lleva su burbuja
    negadas = sum(d.elements[k]["type"] in ("NOT", "NAND", "NOR", "XNOR") for k in puertas)
    dobles = sum(d.elements[k]["type"] in ("XOR", "XNOR") for k in puertas)
    assert len(cuerpos) == len(puertas) + dobles
    burbujas = [c for c in raiz.iter(f"{ns}circle") if c.get("class") == "negacion"]
    assert len(burbujas) == negadas
    # el estilo IEC no cambia: cajas, sin cuerpos curvos
    assert "class=\"cuerpo\"" not in esquema_svg(d)


def test_estilo_desconocido_falla():
    from academic_core.application.digital_design import DigitalDesign
    from academic_core.ui.digital_svg import esquema_svg
    with pytest.raises(ValueError, match="iec"):
        esquema_svg(DigitalDesign("x"), estilo="din")


def test_and_sin_espalda_llena_no_es_puerta():
    f = _and()
    sin = LE.FormaE(f.ancho, f.alto, (600,) + f.perfil[1:], f.centros, f.tramos, f.fondo)
    assert LE.simbolo_por_perfil(sin) is None


def test_hueco_en_linea_solo_entre_extremos_libres():
    # trazo roto («A -—»): dos tramos en línea con un hueco pequeño, extremos libres → una red
    h1, h2 = LE.SegmentoE(0, 100, 100, 100), LE.SegmentoE(106, 100, 200, 100)
    u = LE._redes([h1, h2], [], 3, 7, 9)
    assert u.raiz(0) == u.raiz(1)
    # el mismo hueco entre dos cables que doblan (dos redes en un canal estrecho): no se unen
    v1, v2 = LE.SegmentoE(100, 50, 100, 100), LE.SegmentoE(106, 100, 106, 150)
    u = LE._redes([h1, h2, v1, v2], [], 3, 7, 9)
    assert u.raiz(0) == u.raiz(2) and u.raiz(1) == u.raiz(3) and u.raiz(0) != u.raiz(1)
    # ni si un extremo acaba en el pin de una caja
    u = LE._redes([h1, h2], [], 3, 7, 9, cajas=[(95, 80, 99, 120)])
    assert u.raiz(0) != u.raiz(1)


def test_exportar_sigue_el_estilo_del_editor(qtbot, tmp_path):
    from test_ux_engineering import _core

    from academic_core.ui.logic_analyzer import LogicAnalyzerPanel
    p = LogicAnalyzerPanel(_core(tmp_path))
    qtbot.addWidget(p)
    p.intercambio.importar(".model m\n.inputs a b\n.outputs y\n.names a b y\n11 1\n.end\n", "blif")
    assert 'class="cuerpo"' not in p.intercambio.exportar("svg")
    p.editor.style.setCurrentIndex(p.editor.style.findData("ansi"))
    assert 'class="cuerpo"' in p.intercambio.exportar("svg")
    assert 'class="cuerpo"' in p.intercambio.exportar("html")
    assert p.intercambio.exportar("png")[:4] == b"\x89PNG"


def _forma_de(perfil, ancho=20, alto=18):
    return LE.FormaE(ancho, alto, tuple(perfil), tuple(500 for _ in perfil), 1, 0)


def test_inversor_pequeno_con_esquinas_rellenas():
    # medido en UW CSE 369 Sp24 (triángulo de 20×18 px a 200 ppp): el trazo rellena las
    # esquinas del fondo y el perfil sube antes de bajar en recta
    sp24 = (888, 1000, 1000, 888, 777, 666, 555, 444, 333, 222, 166)
    assert LE.simbolo_por_perfil(_forma_de(sp24)) == "1"
    # contraejemplos: el pico tarde (la recta empieza a mitad: una AND pequeña o una
    # mancha) y un fondo que no llega arriba no son un inversor
    tarde = (700, 800, 900, 1000, 777, 666, 555, 444, 333, 222, 166)
    assert LE.simbolo_por_perfil(_forma_de(tarde)) != "1"
    bajo = (500, 600, 600, 500, 444, 400, 355, 300, 255, 200, 166)
    assert LE.simbolo_por_perfil(_forma_de(bajo)) != "1"
    hueco = (300,) + tuple(1000 - x for x in F[1:])              # el fondo, casi vacío
    assert LE.simbolo_por_perfil(_forma_de(hueco)) != "1"


def test_recta_desde_una_columna():
    baja = [1000 - x for x in F]
    subida = [600, 900] + baja[2:]
    assert not LE._recta(subida, 10, 900, 100)                 # las dos primeras estorban
    assert LE._recta(subida, 10, 900, 100, 2) is False          # desde la 2: empieza en 800
    assert LE._recta(subida, 10, 750, 100, 2)
    assert LE._recta(baja, 10, 900, 100, 0) == LE._recta(baja, 10, 900, 100)
